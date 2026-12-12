"""Native desktop panel window host for macOS (AppKit + WKWebView) and Windows (WebView2)."""

from __future__ import annotations

import argparse
import io
import json
import logging
import os
import shutil
import ssl
import subprocess
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Optional
import webbrowser

logger = logging.getLogger("mobile_deck.native_panel")


def build_panel_launch_command(url: str, *, title: str = "Mobile Stream Deck Studio") -> list[str]:
    """Return the argv list to launch the native panel in an isolated GUI process."""
    if getattr(sys, "frozen", False):
        return [sys.executable, "--native-panel", url, "--panel-title", title]
    return [sys.executable, "-m", "mobile_deck.native_panel", "--url", url, "--title", title]


def spawn_native_panel(
    url: str,
    *,
    title: str = "Mobile Stream Deck Studio",
    existing_proc: Optional[subprocess.Popen[bytes]] = None,
) -> Optional[subprocess.Popen[bytes]]:
    """Launch or focus the native desktop panel process."""
    if existing_proc is not None and existing_proc.poll() is None:
        if sys.platform == "darwin":
            try:
                import AppKit  # type: ignore[import-not-found]

                running = AppKit.NSRunningApplication.runningApplicationWithProcessIdentifier_(
                    existing_proc.pid
                )
                if running is not None:
                    running.unhide()
                    running.activateWithOptions_(3)
                    return existing_proc
            except Exception:
                pass
        # Windows/Linux: terminate stale app window if redirecting to a different view/URL, or reuse
        try:
            existing_proc.terminate()
        except Exception:
            pass

    cmd = build_panel_launch_command(url, title=title)
    try:
        return subprocess.Popen(cmd, close_fds=True)
    except Exception as exc:
        logger.warning("Failed to spawn native panel process (%s); falling back to browser", exc)
        webbrowser.open(url)
        return None


def focus_or_spawn_panel_app(
    url: str,
    *,
    title: str = "Mobile Stream Deck Studio",
    existing_proc: Optional[subprocess.Popen[bytes]] = None,
) -> Optional[subprocess.Popen[bytes]]:
    """Convenience wrapper used by tray menu and CLI."""
    return spawn_native_panel(url, title=title, existing_proc=existing_proc)


def _tray_png_bytes() -> bytes:
    from .tray import create_tray_image

    buf = io.BytesIO()
    create_tray_image().save(buf, format="PNG")
    return buf.getvalue()


def _origin_base_and_view(url: str) -> tuple[str, str, str]:
    """Return (origin_scheme, 'http(s)://host:port', initial_view) from a companion URL."""
    parsed = urllib.parse.urlsplit(url)
    origin_scheme = parsed.scheme or "http"
    base_url = urllib.parse.urlunsplit((origin_scheme, parsed.netloc, "", "", ""))
    qs = urllib.parse.parse_qs(parsed.query)
    view = (qs.get("view") or [""])[0]
    return origin_scheme, base_url, view


def _proxy_loopback_request(
    request_url: str,
    *,
    origin_scheme: str = "http",
    base_url: str = "",
    method: str = "GET",
    headers: Optional[dict[str, str]] = None,
    body: Optional[bytes] = None,
) -> tuple[int, dict[str, str], bytes]:
    """Forward a relative or loopback request to the companion's HTTP server."""
    if request_url.startswith("/") and base_url:
        target_url = base_url.rstrip("/") + request_url
    else:
        parsed = urllib.parse.urlsplit(request_url)
        scheme = parsed.scheme if parsed.scheme in {"http", "https"} else origin_scheme
        netloc = parsed.netloc or urllib.parse.urlsplit(base_url).netloc
        target_url = urllib.parse.urlunsplit((scheme, netloc, parsed.path or "/", parsed.query, ""))

    req_headers: dict[str, str] = {}
    for k, v in (headers or {}).items():
        if k.lower() in {"content-type", "accept"}:
            req_headers[k] = v

    req = urllib.request.Request(
        target_url,
        data=body if method not in {"GET", "HEAD"} else None,
        headers=req_headers,
        method=method,
    )
    ctx = ssl._create_unverified_context() if target_url.startswith("https://") else None
    try:
        with urllib.request.urlopen(req, timeout=30, context=ctx) as resp:
            status = int(getattr(resp, "status", 200))
            out_headers = {"Content-Type": resp.headers.get("Content-Type", "text/html; charset=utf-8")}
            if "Content-Disposition" in resp.headers:
                out_headers["Content-Disposition"] = resp.headers["Content-Disposition"]
            return status, out_headers, resp.read()
    except urllib.error.HTTPError as err:
        return (
            int(err.code),
            {"Content-Type": err.headers.get("Content-Type", "text/plain; charset=utf-8")},
            err.read(),
        )


def _inject_native_fetch_shim(html_text: str, *, initial_view: str = "") -> str:
    """Inject a WKScriptMessageHandler fetch shim so loadHTMLString talks cleanly to companion APIs."""
    shim = (
        "<script>(function(){"
        f"window.__NATIVE_INITIAL_VIEW={json.dumps(initial_view)};"
        "var pending=new Map(),seq=0;"
        "window.__nativeFetchDone=function(res){"
        "var p=pending.get(res.id);if(!p)return;pending.delete(res.id);"
        "if(res.error){p.reject(new Error(res.error));return;}"
        "var h=typeof Headers!=='undefined'?new Headers(res.headers||{}):(res.headers||{});"
        "p.resolve(new Response(res.body||'',{status:res.status||200,headers:h}));"
        "};"
        "var origFetch=window.fetch?window.fetch.bind(window):null;"
        "window.fetch=function(input,init){"
        "var u=typeof input==='string'?input:(input&&input.url)||'';"
        "if(!u.startsWith('/')&&!u.startsWith('http://127.0.0.1')&&!u.startsWith('https://127.0.0.1')){"
        "return origFetch?origFetch(input,init):Promise.reject(new Error('Fetch blocked'));}"
        "var id=++seq,opts=init||{},hdrs={};"
        "if(opts.headers){if(typeof Headers!=='undefined'&&opts.headers instanceof Headers)"
        "{opts.headers.forEach(function(v,k){hdrs[k]=v;});}else{Object.assign(hdrs,opts.headers);}}"
        "var body=typeof opts.body==='string'?opts.body:'';"
        "return new Promise(function(resolve,reject){"
        "pending.set(id,{resolve:resolve,reject:reject});"
        "window.webkit.messageHandlers.nativeFetch.postMessage({"
        "id:id,url:u,method:String(opts.method||'GET').toUpperCase(),headers:hdrs,body:body"
        "});});};"
        "})();</script>"
    )
    if "<head>" in html_text:
        return html_text.replace("<head>", "<head>\n" + shim, 1)
    return shim + html_text


def _load_initial_panel_html(url: str, *, origin_scheme: str, base_url: str, initial_view: str) -> str:
    """Load Studio HTML with loopback retry (or bundled WEB_CONFIG_HTML fallback) and inject bridge."""
    import time

    for attempt in range(10):
        try:
            status, _, body = _proxy_loopback_request(
                url, origin_scheme=origin_scheme, base_url=base_url, method="GET"
            )
            if status == 200 and body:
                raw_html = body.decode("utf-8", errors="replace")
                return _inject_native_fetch_shim(raw_html, initial_view=initial_view)
        except Exception as exc:
            logger.debug("Initial HTML fetch attempt %d failed (%s)", attempt + 1, exc)
        time.sleep(0.2)

    from .web_ui import WEB_CONFIG_HTML

    return _inject_native_fetch_shim(WEB_CONFIG_HTML, initial_view=initial_view)


def _run_macos_native_panel(url: str, title: str, *, _start_loop: bool = True) -> None:
    """Host the Studio panel inside a real macOS Cocoa NSWindow + WKWebView."""
    import AppKit  # type: ignore[import-not-found]
    import Foundation  # type: ignore[import-not-found]
    import objc  # type: ignore[import-not-found]

    wk_ns: dict[str, object] = {}
    objc.loadBundle(
        "WebKit",
        wk_ns,
        bundle_path="/System/Library/Frameworks/WebKit.framework",
        scan_classes=False,
    )
    WKWebView = objc.lookUpClass("WKWebView")
    WKWebViewConfiguration = objc.lookUpClass("WKWebViewConfiguration")
    WKUserContentController = objc.lookUpClass("WKUserContentController")
    WKUIDelegate = objc.protocolNamed("WKUIDelegate")

    # Register block signatures for WKUIDelegate completion handlers because
    # dynamically loaded WebKit without pyobjc-framework-WebKit lacks BridgeSupport metadata.
    for _sel, _block_args in (
        (
            b"webView:runJavaScriptAlertPanelWithMessage:initiatedByFrame:completionHandler:",
            {0: {"type": b"^v"}},
        ),
        (
            b"webView:runJavaScriptConfirmPanelWithMessage:initiatedByFrame:completionHandler:",
            {0: {"type": b"^v"}, 1: {"type": b"Z"}},
        ),
        (
            b"webView:runOpenPanelWithParameters:initiatedByFrame:completionHandler:",
            {0: {"type": b"^v"}, 1: {"type": b"@"}},
        ),
    ):
        objc.registerMetaDataForSelector(
            b"NSObject",
            _sel,
            {"arguments": {5: {"callable": {"retval": {"type": b"v"}, "arguments": _block_args}}}},
        )
    objc.registerMetaDataForSelector(
        b"NSObject",
        b"webView:runJavaScriptTextInputPanelWithPrompt:defaultText:initiatedByFrame:completionHandler:",
        {
            "arguments": {
                6: {
                    "callable": {
                        "retval": {"type": b"v"},
                        "arguments": {0: {"type": b"^v"}, 1: {"type": b"@"}},
                    }
                }
            }
        },
    )

    origin_scheme, base_url, initial_view = _origin_base_and_view(url)
    initial_html = _load_initial_panel_html(
        url, origin_scheme=origin_scheme, base_url=base_url, initial_view=initial_view
    )

    class PanelDelegate(
        AppKit.NSObject,
        protocols=[WKUIDelegate],
    ):
        window = objc.ivar()
        webview = objc.ivar()

        @objc.typedSelector(b"B@:@")
        def applicationShouldTerminateAfterLastWindowClosed_(self, _app):
            return True

        @objc.typedSelector(b"v@:@")
        def windowWillClose_(self, _notif):
            AppKit.NSApp.terminate_(None)

        @objc.typedSelector(b"v@:@")
        def deliverFetchResult_(self, json_str):
            try:
                if self.webview is not None:
                    js = f"window.__nativeFetchDone && window.__nativeFetchDone({str(json_str)});"
                    self.webview.evaluateJavaScript_completionHandler_(js, None)
            except Exception as exc:
                logger.warning("deliverFetchResult error: %s", exc)

        @objc.typedSelector(b"v@:@@")
        def userContentController_didReceiveScriptMessage_(self, _ctrl, message):
            try:
                msg_name = str(message.name())
                body = message.body()

                if msg_name == "nativeFetch":
                    if not isinstance(body, (dict, Foundation.NSDictionary)):
                        return
                    req_id = int(body.get("id") or 0)
                    req_url = str(body.get("url") or "/api/config")
                    method = str(body.get("method") or "GET").upper()
                    raw_hdrs = body.get("headers")
                    hdrs = (
                        {str(k): str(v) for k, v in raw_hdrs.items()}
                        if isinstance(raw_hdrs, (dict, Foundation.NSDictionary))
                        else {}
                    )
                    req_body_str = str(body.get("body") or "")
                    body_bytes = req_body_str.encode("utf-8") if req_body_str else None

                    def _worker() -> None:
                        try:
                            status, out_hdrs, data_bytes = _proxy_loopback_request(
                                req_url,
                                origin_scheme=origin_scheme,
                                base_url=base_url,
                                method=method,
                                headers=hdrs,
                                body=body_bytes,
                            )
                            res_payload = json.dumps(
                                {
                                    "id": req_id,
                                    "status": status,
                                    "headers": out_hdrs,
                                    "body": data_bytes.decode("utf-8", errors="replace"),
                                }
                            )
                        except Exception as exc:
                            res_payload = json.dumps({"id": req_id, "error": str(exc)})
                        res_payload = res_payload.replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
                        self.performSelectorOnMainThread_withObject_waitUntilDone_(
                            "deliverFetchResult:", res_payload, False
                        )

                    threading.Thread(target=_worker, daemon=True).start()
                    return

                if msg_name == "nativeSaveFile":
                    filename = "mobile-deck-config.json"
                    content = ""
                    if isinstance(body, (dict, Foundation.NSDictionary)):
                        filename = str(body.get("filename") or filename)
                        content = str(body.get("content") or "")
                    else:
                        content = str(body or "")

                    save_panel = AppKit.NSSavePanel.savePanel()
                    save_panel.setNameFieldStringValue_(filename)
                    save_panel.setCanCreateDirectories_(True)
                    if save_panel.runModal() == AppKit.NSModalResponseOK:
                        target_url = save_panel.URL()
                        if target_url is not None:
                            Path(str(target_url.path())).write_text(content, encoding="utf-8")
            except Exception as exc:
                logger.warning("native script message error: %s", exc)

        @objc.typedSelector(b"v@:@@@@?")
        def webView_runJavaScriptAlertPanelWithMessage_initiatedByFrame_completionHandler_(
            self, _wv, message, _frame, completion_handler
        ):
            try:
                alert = AppKit.NSAlert.alloc().init()
                alert.setMessageText_(title)
                alert.setInformativeText_(str(message or ""))
                alert.addButtonWithTitle_("OK")
                alert.runModal()
            finally:
                completion_handler()

        @objc.typedSelector(b"v@:@@@@?")
        def webView_runJavaScriptConfirmPanelWithMessage_initiatedByFrame_completionHandler_(
            self, _wv, message, _frame, completion_handler
        ):
            ok = False
            try:
                alert = AppKit.NSAlert.alloc().init()
                alert.setMessageText_(title)
                alert.setInformativeText_(str(message or ""))
                alert.addButtonWithTitle_("OK")
                alert.addButtonWithTitle_("Cancel")
                ok = alert.runModal() == AppKit.NSAlertFirstButtonReturn
            finally:
                completion_handler(ok)

        @objc.typedSelector(b"v@:@@@@@?")
        def webView_runJavaScriptTextInputPanelWithPrompt_defaultText_initiatedByFrame_completionHandler_(
            self, _wv, prompt_text, default_text, _frame, completion_handler
        ):
            result = None
            try:
                alert = AppKit.NSAlert.alloc().init()
                alert.setMessageText_(str(prompt_text or title))
                field = AppKit.NSTextField.alloc().initWithFrame_(
                    Foundation.NSMakeRect(0, 0, 280, 24)
                )
                field.setStringValue_(str(default_text or ""))
                alert.setAccessoryView_(field)
                alert.addButtonWithTitle_("OK")
                alert.addButtonWithTitle_("Cancel")
                alert.window().setInitialFirstResponder_(field)
                if alert.runModal() == AppKit.NSAlertFirstButtonReturn:
                    result = str(field.stringValue())
            finally:
                completion_handler(result)

        @objc.typedSelector(b"v@:@@@@?")
        def webView_runOpenPanelWithParameters_initiatedByFrame_completionHandler_(
            self, _wv, parameters, _frame, completion_handler
        ):
            selected_urls = None
            try:
                panel = AppKit.NSOpenPanel.openPanel()
                allows_multi = bool(parameters.allowsMultipleSelection())
                allows_dirs = bool(parameters.allowsDirectories())
                panel.setAllowsMultipleSelection_(allows_multi)
                panel.setCanChooseDirectories_(allows_dirs)
                panel.setCanChooseFiles_(True)
                if panel.runModal() == AppKit.NSModalResponseOK:
                    selected_urls = panel.URLs()
            finally:
                completion_handler(selected_urls)

    app = AppKit.NSApplication.sharedApplication()
    app.setActivationPolicy_(AppKit.NSApplicationActivationPolicyRegular)

    try:
        png_bytes = _tray_png_bytes()
        ns_data = Foundation.NSData.dataWithBytes_length_(png_bytes, len(png_bytes))
        dock_img = AppKit.NSImage.alloc().initWithData_(ns_data)
        if dock_img is not None:
            app.setApplicationIconImage_(dock_img)
    except Exception:
        pass

    delegate = PanelDelegate.alloc().init()
    app.setDelegate_(delegate)

    # Native macOS menu bar so Cmd+C, Cmd+V, Cmd+X, Cmd+A, Cmd+Z, Cmd+W, Cmd+Q work seamlessly
    main_menu = AppKit.NSMenu.alloc().init()
    app_menu_item = AppKit.NSMenuItem.alloc().init()
    main_menu.addItem_(app_menu_item)
    app_menu = AppKit.NSMenu.alloc().init()
    app_menu.addItemWithTitle_action_keyEquivalent_("Hide " + title, "hide:", "h")
    app_menu.addItem_(AppKit.NSMenuItem.separatorItem())
    app_menu.addItemWithTitle_action_keyEquivalent_("Quit " + title, "terminate:", "q")
    app_menu_item.setSubmenu_(app_menu)

    edit_menu_item = AppKit.NSMenuItem.alloc().init()
    main_menu.addItem_(edit_menu_item)
    edit_menu = AppKit.NSMenu.alloc().initWithTitle_("Edit")
    for label, action, key in (
        ("Undo", "undo:", "z"),
        ("Cut", "cut:", "x"),
        ("Copy", "copy:", "c"),
        ("Paste", "paste:", "v"),
        ("Select All", "selectAll:", "a"),
    ):
        edit_menu.addItemWithTitle_action_keyEquivalent_(label, action, key)
    edit_menu_item.setSubmenu_(edit_menu)

    win_menu_item = AppKit.NSMenuItem.alloc().init()
    main_menu.addItem_(win_menu_item)
    win_menu = AppKit.NSMenu.alloc().initWithTitle_("Window")
    win_menu.addItemWithTitle_action_keyEquivalent_("Minimize", "performMiniaturize:", "m")
    win_menu.addItemWithTitle_action_keyEquivalent_("Close", "performClose:", "w")
    win_menu_item.setSubmenu_(win_menu)
    app.setMainMenu_(main_menu)

    rect = Foundation.NSMakeRect(120, 120, 1300, 820)
    style = (
        AppKit.NSWindowStyleMaskTitled
        | AppKit.NSWindowStyleMaskClosable
        | AppKit.NSWindowStyleMaskMiniaturizable
        | AppKit.NSWindowStyleMaskResizable
    )
    win = AppKit.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
        rect, style, AppKit.NSBackingStoreBuffered, False
    )
    win.setTitle_(title)
    win.setMinSize_(Foundation.NSMakeSize(960, 620))
    win.center()
    dark_app = AppKit.NSAppearance.appearanceNamed_(AppKit.NSAppearanceNameDarkAqua)
    if dark_app is not None:
        win.setAppearance_(dark_app)
    win.setBackgroundColor_(
        AppKit.NSColor.colorWithRed_green_blue_alpha_(0.043, 0.051, 0.067, 1.0)
    )
    win.setDelegate_(delegate)
    delegate.window = win

    ucc = WKUserContentController.alloc().init()
    ucc.addScriptMessageHandler_name_(delegate, "nativeSaveFile")
    ucc.addScriptMessageHandler_name_(delegate, "nativeFetch")
    cfg = WKWebViewConfiguration.alloc().init()
    cfg.setUserContentController_(ucc)

    webview = WKWebView.alloc().initWithFrame_configuration_(win.contentView().bounds(), cfg)
    webview.setAutoresizingMask_(AppKit.NSViewWidthSizable | AppKit.NSViewHeightSizable)
    webview.setUIDelegate_(delegate)
    delegate.webview = webview
    win.setContentView_(webview)

    webview.loadHTMLString_baseURL_(initial_html, None)

    win.makeKeyAndOrderFront_(None)
    app.activateIgnoringOtherApps_(True)
    if _start_loop:
        app.run()


def _find_windows_app_host_exe() -> Optional[str]:
    """Locate Microsoft Edge or Google Chrome on Windows for standalone --app window mode."""
    candidates = [
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))
        / "Microsoft"
        / "Edge"
        / "Application"
        / "msedge.exe",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
        / "Microsoft"
        / "Edge"
        / "Application"
        / "msedge.exe",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
        / "Google"
        / "Chrome"
        / "Application"
        / "chrome.exe",
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))
        / "Google"
        / "Chrome"
        / "Application"
        / "chrome.exe",
    ]
    for c in candidates:
        if c.exists():
            return str(c)
    for binary in ("msedge.exe", "chrome.exe"):
        found = shutil.which(binary)
        if found:
            return found
    return None


def _run_windows_native_panel(url: str, title: str) -> None:
    """Host the Studio panel in a native Windows WebView2 window (or standalone Edge app window)."""
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(  # type: ignore[attr-defined]
            "MobileDeck.Companion.Panel"
        )
    except Exception:
        pass

    try:
        import webview  # type: ignore[import-not-found]

        window = webview.create_window(
            title,
            url,
            width=1300,
            height=820,
            min_size=(960, 620),
            background_color="#0b0d11",
        )

        def _apply_win11_dark_titlebar() -> None:
            try:
                import ctypes

                hwnd = ctypes.windll.user32.GetActiveWindow()  # type: ignore[attr-defined]
                if hwnd:
                    dark = ctypes.c_int(1)
                    ctypes.windll.dwmapi.DwmSetWindowAttribute(  # type: ignore[attr-defined]
                        hwnd, 20, ctypes.byref(dark), ctypes.sizeof(dark)
                    )
            except Exception:
                pass

        webview.start(_apply_win11_dark_titlebar, gui="edgechromium")
        _ = window
        return
    except Exception:
        pass

    host_exe = _find_windows_app_host_exe()
    if host_exe:
        proc = subprocess.Popen(
            [
                host_exe,
                f"--app={url}",
                "--window-size=1300,820",
                "--disable-features=msEdgeSidebarV2",
            ]
        )
        proc.wait()
        return

    webbrowser.open(url)


def _run_linux_native_panel(url: str, title: str) -> None:
    try:
        import webview  # type: ignore[import-not-found]

        webview.create_window(title, url, width=1300, height=820, min_size=(960, 620))
        webview.start()
        return
    except Exception:
        pass

    for browser in ("google-chrome", "chromium", "chromium-browser"):
        exe = shutil.which(browser)
        if exe:
            subprocess.Popen([exe, f"--app={url}", "--window-size=1300,820"]).wait()
            return
    webbrowser.open(url)


def run_native_panel(url: str, *, title: str = "Mobile Stream Deck Studio") -> None:
    """Blocking entry point for running the native OS desktop panel window."""
    if sys.platform == "darwin":
        _run_macos_native_panel(url, title)
    elif sys.platform.startswith("win"):
        _run_windows_native_panel(url, title)
    else:
        _run_linux_native_panel(url, title)


def main(argv: Optional[list[str]] = None) -> None:
    parser = argparse.ArgumentParser(description="Mobile Stream Deck Native Panel")
    parser.add_argument("--url", required=True, help="Local companion URL to display")
    parser.add_argument("--title", default="Mobile Stream Deck Studio", help="Window title")
    args = parser.parse_args(argv)
    run_native_panel(args.url, title=args.title)


if __name__ == "__main__":
    main()

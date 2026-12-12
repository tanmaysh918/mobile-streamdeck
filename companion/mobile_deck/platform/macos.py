"""macOS platform adapter using Accessibility / pynput / osascript / native CLI tools."""

from __future__ import annotations

import ctypes
import ctypes.util
import logging
import os
import plistlib
import re
import subprocess
from pathlib import Path
from typing import Optional

from ._pynput_keys import press_media_key_via_pynput, send_hotkey_via_pynput, type_text_via_pynput
from .base import PlatformAdapter, PlatformError, PlatformName

logger = logging.getLogger("mobile_deck.platform.macos")


def _is_macos_accessibility_trusted() -> bool:
    """Check whether this process has macOS Accessibility (AX) permission."""
    try:
        lib_path = ctypes.util.find_library("ApplicationServices")
        if not lib_path:
            return True
        app_services = ctypes.cdll.LoadLibrary(lib_path)
        app_services.AXIsProcessTrusted.restype = ctypes.c_bool
        return bool(app_services.AXIsProcessTrusted())
    except Exception:
        return True


def _run_osascript(script: str) -> str:
    proc = subprocess.run(
        ["osascript", "-e", script],
        capture_output=True,
        text=True,
        timeout=2.5,
    )
    if proc.returncode != 0:
        err = proc.stderr.strip() or proc.stdout.strip() or "osascript failed"
        raise PlatformError(err)
    return proc.stdout.strip()


class MacOSAdapter(PlatformAdapter):
    """macOS automation backend."""

    name: PlatformName = "macos"

    def __init__(self) -> None:
        self._last_input_vol = 80
        self._shortcuts_cache: tuple[float, set[str]] = (0.0, set())

    def _require_accessibility(self) -> None:
        if not _is_macos_accessibility_trusted():
            raise PlatformError(
                "macOS Accessibility permission is required. "
                "Enable your terminal/Python app under System Settings > Privacy & Security > Accessibility."
            )

    def send_hotkey(self, keys: list[str]) -> None:
        self._require_accessibility()
        send_hotkey_via_pynput(keys)

    def get_running_app_ids(self) -> Optional[set[str]]:
        """Return currently running GUI app bundle IDs (and names) via AppKit NSWorkspace."""
        try:
            import AppKit  # type: ignore[import-not-found]

            ids: set[str] = set()
            for app in AppKit.NSWorkspace.sharedWorkspace().runningApplications():
                try:
                    # Only include regular GUI dock apps + LSUIPresentation agents with bundle IDs
                    if int(app.activationPolicy()) > 1:
                        continue
                except Exception:
                    pass
                bid = str(app.bundleIdentifier() or "").strip()
                loc_name = str(app.localizedName() or "").strip()
                if bid:
                    ids.add(bid.lower())
                if loc_name:
                    ids.add(loc_name.lower())
            return ids
        except Exception:
            return None

    def list_apps(self) -> list[dict[str, object]]:
        running_ids: set[str] = set()
        apps_by_id: dict[str, dict[str, object]] = {}

        # 1. Running foreground-capable GUI processes (fast native NSWorkspace first, System Events fallback)
        used_native = False
        try:
            import AppKit  # type: ignore[import-not-found]

            used_native = True
            for app in AppKit.NSWorkspace.sharedWorkspace().runningApplications():
                try:
                    if int(app.activationPolicy()) != 0:
                        continue
                except Exception:
                    pass
                bid = str(app.bundleIdentifier() or "").strip()
                proc_name = str(app.localizedName() or "").strip() or bid
                if bid:
                    running_ids.add(bid)
                    apps_by_id[bid] = {
                        "appId": bid,
                        "name": proc_name,
                        "running": True,
                    }
        except Exception:
            used_native = False

        if not used_native:
            try:
                out = _run_osascript(
                    'tell application "System Events" to get {bundle identifier, name} '
                    'of (every process whose background only is false)'
                )
                # osascript returns comma-separated list: "id1, id2, ..., name1, name2, ..."
                parts = [p.strip() for p in out.split(",")] if out else []
                half = len(parts) // 2
                if half > 0 and len(parts) == half * 2:
                    ids, names = parts[:half], parts[half:]
                    for bundle_id, proc_name in zip(ids, names):
                        if bundle_id and bundle_id != "missing value":
                            running_ids.add(bundle_id)
                            apps_by_id[bundle_id] = {
                                "appId": bundle_id,
                                "name": proc_name,
                                "running": True,
                            }
            except PlatformError:
                pass

        # 2. Installed .app bundles (including subfolders like Setapp / Chrome Apps & Cryptexes Safari)
        app_dirs = [
            Path("/Applications"),
            Path("/Applications/Utilities"),
            Path("/System/Applications"),
            Path("/System/Applications/Utilities"),
            Path("/System/Volumes/Preboot/Cryptexes/App/System/Applications"),
            Path.home() / "Applications",
        ]
        app_entries: list[Path] = []
        for root in app_dirs:
            try:
                if not root.exists():
                    continue
                for p in root.iterdir():
                    if p.suffix == ".app":
                        app_entries.append(p)
                    elif p.is_dir():
                        try:
                            for sub in p.iterdir():
                                if sub.suffix == ".app":
                                    app_entries.append(sub)
                        except OSError:
                            continue
            except OSError:
                continue
        finder_app = Path("/System/Library/CoreServices/Finder.app")
        try:
            if finder_app.exists():
                app_entries.append(finder_app)
        except OSError:
            pass

        for entry in app_entries:
            if entry.suffix != ".app":
                continue
            plist_path = entry / "Contents" / "Info.plist"
            if not plist_path.exists():
                continue
            try:
                with plist_path.open("rb") as fh:
                    info = plistlib.load(fh)
                bundle_id = info.get("CFBundleIdentifier")
                display_name = (
                    info.get("CFBundleDisplayName")
                    or info.get("CFBundleName")
                    or entry.stem
                )
                if not bundle_id:
                    continue
                is_running = bundle_id in running_ids
                existing = apps_by_id.get(bundle_id)
                if existing is None:
                    apps_by_id[bundle_id] = {
                        "appId": str(bundle_id),
                        "name": str(display_name),
                        "running": is_running,
                    }
                else:
                    existing["running"] = bool(existing["running"] or is_running)
            except Exception:
                continue

        return sorted(
            apps_by_id.values(),
            key=lambda item: (not bool(item["running"]), str(item["name"]).lower()),
        )

    def _find_running_apps_native(self, app_id: str, name: Optional[str]) -> list[object]:
        """Return matching NSRunningApplication objects (GUI apps first), or empty if unavailable."""
        try:
            import AppKit  # type: ignore[import-not-found]
        except Exception:
            return []

        want_id = app_id.strip().lower()
        want_name = (name or "").strip().lower()
        matches: list[tuple[int, object]] = []
        for app in AppKit.NSWorkspace.sharedWorkspace().runningApplications():
            bid = str(app.bundleIdentifier() or "").strip().lower()
            loc_name = str(app.localizedName() or "").strip().lower()
            if bid == want_id or (want_name and loc_name == want_name) or loc_name == want_id:
                try:
                    policy = int(app.activationPolicy())
                except Exception:
                    policy = 2
                matches.append((policy, app))
        matches.sort(key=lambda item: item[0])
        return [item[1] for item in matches]

    def _restore_windows_ax(self, pid: int) -> tuple[int, int, int, bool]:
        """Un-minimize windows of `pid` via native AXUIElement. Returns (total, restored, visible_std, saw_min)."""
        try:
            import ApplicationServices  # type: ignore[import-not-found]
        except Exception:
            return (0, 0, 0, False)

        ax_app = ApplicationServices.AXUIElementCreateApplication(pid)
        err, wins = ApplicationServices.AXUIElementCopyAttributeValue(
            ax_app, ApplicationServices.kAXWindowsAttribute, None
        )
        if err != 0 or not wins:
            return (0, 0, 0, False)

        total = 0
        restored = 0
        visible_std = 0
        saw_min = False
        first_win = None
        for w in wins:
            total += 1
            if first_win is None:
                first_win = w
            m_err, is_min = ApplicationServices.AXUIElementCopyAttributeValue(
                w, ApplicationServices.kAXMinimizedAttribute, None
            )
            if m_err == 0 and bool(is_min):
                saw_min = True
                set_err = ApplicationServices.AXUIElementSetAttributeValue(
                    w, ApplicationServices.kAXMinimizedAttribute, False
                )
                ApplicationServices.AXUIElementSetAttributeValue(
                    w, ApplicationServices.kAXMainAttribute, True
                )
                ApplicationServices.AXUIElementPerformAction(
                    w, ApplicationServices.kAXRaiseAction
                )
                if set_err == 0:
                    restored += 1
                    visible_std += 1
            else:
                s_err, subrole = ApplicationServices.AXUIElementCopyAttributeValue(
                    w, ApplicationServices.kAXSubroleAttribute, None
                )
                if s_err != 0 or str(subrole) in {"AXStandardWindow", "AXDialog"}:
                    visible_std += 1

        if first_win is not None and restored == 0:
            ApplicationServices.AXUIElementPerformAction(
                first_win, ApplicationServices.kAXRaiseAction
            )
        ApplicationServices.AXUIElementSetAttributeValue(
            ax_app, ApplicationServices.kAXFrontmostAttribute, True
        )
        return (total, restored, visible_std, saw_min)

    def switch_or_launch_app(self, app_id: str, name: Optional[str] = None) -> None:
        esc_id = app_id.replace("\\", "\\\\").replace('"', '\\"')
        esc_name = (name or "").replace("\\", "\\\\").replace('"', '\\"')

        running_matches = self._find_running_apps_native(app_id, name)
        if running_matches:
            total_wins = 0
            total_restored = 0
            total_visible = 0
            saw_minimized = False
            for app in running_matches:
                try:
                    if hasattr(app, "isHidden") and app.isHidden():
                        app.unhide()
                except Exception:
                    pass
                try:
                    pid = int(app.processIdentifier())
                    t, r, v, sm = self._restore_windows_ax(pid)
                    total_wins += t
                    total_restored += r
                    total_visible += v
                    saw_minimized = saw_minimized or sm
                except Exception:
                    pass
                try:
                    # 1 | 2 == NSApplicationActivateAllWindows | NSApplicationActivateIgnoringOtherApps
                    app.activateWithOptions_(3)
                except Exception:
                    pass

            logger.info(
                "switch_or_launch_app(%s): native running=%d total=%d restored=%d visible=%d saw_min=%s",
                app_id,
                len(running_matches),
                total_wins,
                total_restored,
                total_visible,
                saw_minimized,
            )

            # If AX couldn't un-minimize (e.g. missing AX or app keeps minimized window out of AXWindows),
            # try fast `open -a` directly for non-bundle-ID names like "calendar", or AppleScript reopen for bundle IDs.
            if total_restored == 0 and (total_visible == 0 or saw_minimized):
                if "." not in app_id:
                    proc_a = subprocess.run(
                        ["open", "-a", name or app_id],
                        capture_output=True,
                        text=True,
                        timeout=3,
                    )
                    if proc_a.returncode == 0:
                        return
                target_ref = (
                    f'application id "{esc_id}"'
                    if "." in app_id
                    else f'application "{esc_name or esc_id}"'
                )
                try:
                    _run_osascript(
                        f"tell {target_ref}\n"
                        "  try\n"
                        "    repeat with w in windows\n"
                        "      try\n"
                        "        if miniaturized of w is true then set miniaturized of w to false\n"
                        "      end try\n"
                        "    end repeat\n"
                        "  end try\n"
                        "  try\n"
                        "    reopen\n"
                        "  end try\n"
                        "  activate\n"
                        "end tell"
                    )
                except Exception:
                    pass

            proc = subprocess.run(["open", "-b", app_id], capture_output=True, text=True, timeout=4)
            if proc.returncode == 0 or total_restored > 0 or total_visible > 0:
                return

        # Fallback path when PyObjC native matching isn't present or app is not running yet
        proc_match = (
            f'(every process whose bundle identifier is "{esc_id}" or name is "{esc_name}" or name is "{esc_id}")'
            if esc_name
            else f'(every process whose bundle identifier is "{esc_id}" or name is "{esc_id}")'
        )
        restore_script = (
            'tell application "System Events"\n'
            f"  set matches to {proc_match}\n"
            '  if (count of matches) = 0 then return "not_running"\n'
            "  set p to item 1 of matches\n"
            "  try\n"
            "    set visible of p to true\n"
            "  end try\n"
            "  set unminCount to 0\n"
            "  try\n"
            "    repeat with w in (every window of p)\n"
            "      try\n"
            '        if value of attribute "AXMinimized" of w is true then\n'
            '          set value of attribute "AXMinimized" of w to false\n'
            "          set unminCount to unminCount + 1\n"
            "        end if\n"
            "      end try\n"
            "    end repeat\n"
            "  end try\n"
            "  try\n"
            "    set frontmost of p to true\n"
            "  end try\n"
            '  return "running|" & (unminCount as text)\n'
            "end tell"
        )
        try:
            proc_state = _run_osascript(restore_script)
        except Exception:
            proc_state = "not_running"

        if proc_state.startswith("running|"):
            unmin_count = int(proc_state.split("|")[1]) if proc_state.split("|")[1].isdigit() else 0
            target_ref = f'application id "{esc_id}"' if "." in app_id else f'application "{esc_name or esc_id}"'
            reopen_line = "  try\n    reopen\n  end try\n" if unmin_count == 0 else ""
            try:
                _run_osascript(f"tell {target_ref}\n{reopen_line}  activate\nend tell")
                return
            except Exception:
                pass

        # Launch fresh (or fallback activate via `open`)
        proc = subprocess.run(["open", "-b", app_id], capture_output=True, text=True, timeout=8)
        if proc.returncode == 0:
            return
        if name:
            proc2 = subprocess.run(["open", "-a", name], capture_output=True, text=True, timeout=8)
            if proc2.returncode == 0:
                return
        proc3 = subprocess.run(["open", "-a", app_id], capture_output=True, text=True, timeout=8)
        if proc3.returncode == 0:
            return
        err = proc.stderr.strip() or proc3.stderr.strip() or f"Could not switch/launch {app_id!r}"
        raise PlatformError(err)

    def media_control(
        self,
        command: str,
        *,
        step: int = 6,
        level: Optional[int] = None,
    ) -> None:
        if command in {"play_pause", "next", "previous"}:
            self._require_accessibility()
            press_media_key_via_pynput(command)
            return

        if command == "volume_up":
            _run_osascript(
                f"set cur to output volume of (get volume settings)\n"
                f"set nxt to cur + {max(1, step)}\n"
                f"if nxt > 100 then set nxt to 100\n"
                f"set volume output volume nxt"
            )
            return

        if command == "volume_down":
            _run_osascript(
                f"set cur to output volume of (get volume settings)\n"
                f"set nxt to cur - {max(1, step)}\n"
                f"if nxt < 0 then set nxt to 0\n"
                f"set volume output volume nxt"
            )
            return

        if command == "volume_mute":
            _run_osascript(
                "set mutedNow to output muted of (get volume settings)\n"
                "set volume output muted (not mutedNow)"
            )
            return

        if command == "set_volume":
            if level is None:
                raise PlatformError("set_volume requires a 'level' between 0 and 100")
            clamped = max(0, min(100, int(level)))
            _run_osascript(f"set volume output volume {clamped}")
            return

        raise PlatformError(f"Unsupported media command: {command!r}")

    def type_text(self, text: str, *, paste: bool = False) -> None:
        self._require_accessibility()
        if paste:
            subprocess.run(["pbcopy"], input=text, text=True, check=True, timeout=5)
            send_hotkey_via_pynput(["cmd", "v"])
            return
        type_text_via_pynput(text)

    def open_target(
        self,
        target: str,
        *,
        browser: Optional[str] = None,
        reuse_tab: bool = True,
    ) -> None:
        raw = target.strip()
        is_web_url = raw.startswith(("http://", "https://"))
        expanded = os.path.expanduser(raw) if not is_web_url else raw
        if not is_web_url and not os.path.exists(expanded) and not raw.startswith(("/", "~", "./")) and "." in raw:
            expanded = f"https://{raw}"
            is_web_url = True

        if is_web_url:
            if reuse_tab and self._focus_existing_browser_tab(expanded, browser=browser):
                return
            if browser:
                proc = subprocess.run(
                    ["open", "-b", browser, expanded],
                    capture_output=True,
                    text=True,
                    timeout=8,
                )
                if proc.returncode == 0:
                    return
                raise PlatformError(proc.stderr.strip() or f"Failed to open {target!r} in {browser}")

        proc = subprocess.run(["open", expanded], capture_output=True, text=True, timeout=8)
        if proc.returncode != 0:
            raise PlatformError(proc.stderr.strip() or f"Failed to open {target!r}")

    def _focus_existing_browser_tab(
        self,
        url: str,
        *,
        browser: Optional[str] = None,
    ) -> bool:
        from urllib.parse import urlparse

        parsed = urlparse(url)
        host = (parsed.hostname or "").lower().removeprefix("www.")
        if not host:
            return False
        path = parsed.path.rstrip("/")
        needle = f"{host}{path}" if path else host

        chromium_ids = [
            "com.google.Chrome",
            "com.brave.Browser",
            "com.microsoft.edgemac",
            "com.vivaldi.Vivaldi",
            "com.operasoftware.Opera",
            "org.chromium.Chromium",
            "company.thebrowser.dia",
            "ai.perplexity.comet",
        ]
        safari_ids = ["com.apple.Safari"]
        arc_ids = ["company.thebrowser.Browser"]

        try:
            running_out = _run_osascript(
                'tell application "System Events" to get bundle identifier of every process'
            )
            running_set = {item.strip() for item in running_out.split(",") if item.strip()}
        except Exception:
            running_set = set()

        candidates = [browser] if browser else (safari_ids + chromium_ids + arc_ids)
        esc = lambda s: s.replace("\\", "\\\\").replace('"', '\\"')
        needle_esc = esc(needle)

        for bid in candidates:
            if not bid or (running_set and bid not in running_set):
                continue
            bid_esc = esc(bid)
            if bid in safari_ids:
                script = (
                    f'tell application id "{bid_esc}"\n'
                    f'  repeat with w in windows\n'
                    f'    repeat with t in tabs of w\n'
                    f'      try\n'
                    f'        if (URL of t as text) contains "{needle_esc}" then\n'
                    f'          set current tab of w to t\n'
                    f'          set index of w to 1\n'
                    f'          activate\n'
                    f'          return "FOUND"\n'
                    f'        end if\n'
                    f'      end try\n'
                    f'    end repeat\n'
                    f'  end repeat\n'
                    f'end tell\n'
                    f'return "NONE"'
                )
            elif bid in arc_ids:
                script = (
                    f'tell application id "{bid_esc}"\n'
                    f'  repeat with w in windows\n'
                    f'    repeat with t in tabs of w\n'
                    f'      try\n'
                    f'        if (URL of t as text) contains "{needle_esc}" then\n'
                    f'          tell t to select\n'
                    f'          activate\n'
                    f'          return "FOUND"\n'
                    f'        end if\n'
                    f'      end try\n'
                    f'    end repeat\n'
                    f'  end repeat\n'
                    f'end tell\n'
                    f'return "NONE"'
                )
            elif bid in chromium_ids:
                script = (
                    f'tell application id "{bid_esc}"\n'
                    f'  repeat with w in windows\n'
                    f'    set tabIdx to 1\n'
                    f'    repeat with t in tabs of w\n'
                    f'      try\n'
                    f'        if (URL of t as text) contains "{needle_esc}" then\n'
                    f'          set active tab index of w to tabIdx\n'
                    f'          set index of w to 1\n'
                    f'          activate\n'
                    f'          return "FOUND"\n'
                    f'        end if\n'
                    f'      end try\n'
                    f'      set tabIdx to tabIdx + 1\n'
                    f'    end repeat\n'
                    f'  end repeat\n'
                    f'end tell\n'
                    f'return "NONE"'
                )
            else:
                continue

            try:
                if _run_osascript(script).strip() == "FOUND":
                    return True
            except Exception:
                continue

        return False

    def system_action(self, command: str) -> None:
        if command == "lock_screen":
            self._require_accessibility()
            _run_osascript(
                'tell application "System Events" to keystroke "q" using {command down, control down}'
            )
            return

        if command == "sleep":
            proc = subprocess.run(["pmset", "sleepnow"], capture_output=True, text=True, timeout=5)
            if proc.returncode != 0:
                raise PlatformError(proc.stderr.strip() or "pmset sleepnow failed")
            return

        if command == "screenshot":
            desktop = Path.home() / "Desktop"
            proc = subprocess.run(
                ["screencapture", "-i", "-c"],
                capture_output=True,
                text=True,
                timeout=30,
            )
            if proc.returncode != 0 and desktop.exists():
                raise PlatformError(proc.stderr.strip() or "screencapture cancelled or failed")
            return

        if command == "show_desktop":
            self._require_accessibility()
            _run_osascript('tell application "System Events" to key code 103')
            return

        if command == "toggle_mic":
            out = _run_osascript("input volume of (get volume settings)")
            try:
                cur = int(out)
            except ValueError:
                cur = 0
            if cur > 0:
                self._last_input_vol = cur
                _run_osascript("set volume input volume 0")
            else:
                _run_osascript(f"set volume input volume {max(25, self._last_input_vol)}")
            return

        if command == "toggle_wifi":
            device = self._find_wifi_device()
            status_proc = subprocess.run(
                ["networksetup", "-getairportpower", device],
                capture_output=True,
                text=True,
                timeout=5,
            )
            is_on = "On" in status_proc.stdout
            next_state = "off" if is_on else "on"
            toggle_proc = subprocess.run(
                ["networksetup", "-setairportpower", device, next_state],
                capture_output=True,
                text=True,
                timeout=8,
            )
            if toggle_proc.returncode != 0:
                raise PlatformError(toggle_proc.stderr.strip() or "Failed to toggle Wi-Fi")
            return

        raise PlatformError(f"Unsupported system command: {command!r}")

    def _find_wifi_device(self) -> str:
        proc = subprocess.run(
            ["networksetup", "-listallhardwareports"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        match = re.search(
            r"Hardware Port:\s*Wi-Fi\s*\nDevice:\s*(\S+)",
            proc.stdout,
            flags=re.IGNORECASE,
        )
        return match.group(1) if match else "en0"

    def get_state(self, source: str) -> Optional[bool]:
        if source == "mic_mute":
            try:
                out = _run_osascript("input volume of (get volume settings)")
                return int(out) == 0
            except Exception:
                return None

        if source == "speaker_mute":
            try:
                out = _run_osascript("output muted of (get volume settings)")
                return out.strip().lower() == "true"
            except Exception:
                return None

        if source == "dark_mode":
            try:
                out = _run_osascript(
                    'tell application "System Events" to tell appearance preferences to get dark mode'
                )
                return out.strip().lower() == "true"
            except Exception:
                return None

        if source == "dnd":
            return self._read_macos_dnd_active()

        return None

    def set_state(self, source: str, active: bool) -> bool:
        if source == "mic_mute":
            if active:
                cur = _run_osascript("input volume of (get volume settings)")
                if cur.isdigit() and int(cur) > 0:
                    self._last_input_vol = int(cur)
                _run_osascript("set volume input volume 0")
            else:
                _run_osascript(f"set volume input volume {max(25, self._last_input_vol)}")
            return True

        if source == "speaker_mute":
            flag = "true" if active else "false"
            _run_osascript(f"set volume output muted {flag}")
            return True

        if source == "dark_mode":
            self._require_accessibility()
            flag = "true" if active else "false"
            _run_osascript(
                f'tell application "System Events" to tell appearance preferences to set dark mode to {flag}'
            )
            return True

        if source == "dnd":
            return self._set_macos_dnd_active(active)

        return False

    def _read_macos_dnd_active(self) -> Optional[bool]:
        import json

        assertions = Path.home() / "Library" / "DoNotDisturb" / "DB" / "Assertions.json"
        if not assertions.exists():
            return None
        try:
            payload = json.loads(assertions.read_text(encoding="utf-8"))
            records = payload.get("data", [{}])[0].get("storeAssertionRecords", [])
            return len(records) > 0
        except Exception:
            return None

    def _set_macos_dnd_active(self, active: bool) -> bool:
        # Try Apple Shortcuts if the user has a Focus shortcut installed
        shortcut_candidates = (
            ["Turn On Do Not Disturb", "Toggle Do Not Disturb", "Do Not Disturb"]
            if active
            else ["Turn Off Do Not Disturb", "Toggle Do Not Disturb", "Do Not Disturb"]
        )
        try:
            now = time.monotonic()
            cached_ts, available = self._shortcuts_cache
            if now - cached_ts > 60.0 or not available:
                listed = subprocess.run(["shortcuts", "list"], capture_output=True, text=True, timeout=3)
                if listed.returncode == 0:
                    available = {line.strip() for line in listed.stdout.splitlines() if line.strip()}
                    self._shortcuts_cache = (now, available)
            if available:
                for candidate in shortcut_candidates:
                    if candidate in available:
                        proc = subprocess.run(
                            ["shortcuts", "run", candidate],
                            capture_output=True,
                            text=True,
                            timeout=4,
                        )
                        if proc.returncode == 0:
                            return True
        except Exception:
            pass
        return False

    def get_foreground_app(self) -> Optional[dict[str, str]]:
        try:
            import AppKit  # type: ignore[import-not-found]

            app = AppKit.NSWorkspace.sharedWorkspace().frontmostApplication()
            if app is not None:
                bid = str(app.bundleIdentifier() or "").strip()
                pname = str(app.localizedName() or "").strip()
                if bid or pname:
                    return {"appId": bid or pname, "title": pname or bid}
        except Exception:
            pass

        script = (
            'tell application "System Events"\n'
            '  set fp to first application process whose frontmost is true\n'
            '  set bid to bundle identifier of fp\n'
            '  set pname to name of fp\n'
            '  set wtitle to ""\n'
            '  try\n'
            '    set wtitle to name of front window of fp\n'
            '  end try\n'
            '  return (bid as text) & "|||" & pname & "|||" & (wtitle as text)\n'
            'end tell'
        )
        try:
            out = _run_osascript(script)
            parts = out.split("|||", 2)
            if len(parts) == 3:
                app_id = parts[0].strip()
                proc_name = parts[1].strip()
                win_title = parts[2].strip() or proc_name
                if app_id and app_id != "missing value":
                    return {"appId": app_id, "title": win_title}
                if proc_name:
                    return {"appId": proc_name, "title": win_title}
        except Exception:
            pass
        return None

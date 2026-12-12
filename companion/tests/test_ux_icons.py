"""Unit tests for native app icon extraction and appIcons protocol enrichment."""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from mobile_deck import icons
from mobile_deck.config import ConfigStore
from mobile_deck.platform.base import PlatformAdapter
from mobile_deck.security import ActionAuditLogger
from mobile_deck.server import create_app, create_runtime
from mobile_deck.templates import create_starter_config


class IconTestPlatform(PlatformAdapter):
    name = "macos"

    def __init__(self) -> None:
        self.send_hotkey = MagicMock()  # type: ignore[method-assign]
        self.list_apps = MagicMock(  # type: ignore[method-assign]
            return_value=[{"appId": "com.apple.finder", "name": "Finder", "running": True}]
        )
        self.switch_or_launch_app = MagicMock()  # type: ignore[method-assign]
        self.media_control = MagicMock()  # type: ignore[method-assign]
        self.type_text = MagicMock()  # type: ignore[method-assign]
        self.open_target = MagicMock()  # type: ignore[method-assign]
        self.system_action = MagicMock()  # type: ignore[method-assign]

    def send_hotkey(self, keys: list[str]) -> None:  # noqa: F811
        return None

    def list_apps(self) -> list[dict[str, object]]:  # noqa: F811
        return []

    def switch_or_launch_app(self, app_id: str, name: str | None = None) -> None:  # noqa: F811
        return None

    def media_control(self, command: str, *, step: int = 6, level: int | None = None) -> None:  # noqa: F811
        return None

    def type_text(self, text: str, *, paste: bool = False) -> None:  # noqa: F811
        return None

    def open_target(self, target: str) -> None:  # noqa: F811
        return None

    def system_action(self, command: str) -> None:  # noqa: F811
        return None


def test_finder_icon_extracted_on_macos(tmp_path: Path, monkeypatch) -> None:
    if sys.platform != "darwin":
        return
    monkeypatch.setenv("MOBILE_DECK_DATA_DIR", str(tmp_path))
    icons._MEMORY_ICON_CACHE.clear()

    uri = icons.get_app_icon_data_uri("com.apple.finder", "Finder")
    assert uri is not None
    assert uri.startswith("data:image/png;base64,")


def test_ws_config_and_list_apps_include_app_icons(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("MOBILE_DECK_DATA_DIR", str(tmp_path))
    icons._MEMORY_ICON_CACHE.clear()

    store = ConfigStore(path=tmp_path / "config.json", initial_config=create_starter_config())
    platform = IconTestPlatform()
    audit = ActionAuditLogger(log_path=tmp_path / "audit.log")
    runtime = create_runtime(store=store, platform=platform, audit=audit)
    app = create_app(
        runtime,
        enable_mdns=False,
        enable_state_sync=False,
        enable_foreground_watch=False,
    )
    client = TestClient(app)
    token = store.config.security.pairingToken

    with client.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "auth", "token": token, "deviceId": "phone-icons"})
        assert ws.receive_json()["type"] == "auth_ok"

        ws.send_json({"type": "get_config", "id": "c1"})
        cfg_msg = ws.receive_json()
        assert cfg_msg["type"] == "config"
        if sys.platform == "darwin":
            assert "com.apple.finder" in cfg_msg["appIcons"]
            assert cfg_msg["appIcons"]["com.apple.finder"].startswith("data:image/png;base64,")

        ws.send_json({"type": "list_apps", "id": "a1"})
        apps_msg = ws.receive_json()
        while apps_msg["type"] != "apps":
            apps_msg = ws.receive_json()
        if sys.platform == "darwin":
            assert apps_msg["apps"][0]["iconDataUri"].startswith("data:image/png;base64,")


def test_favicon_domain_guard_and_endpoint_caching(tmp_path: Path, monkeypatch) -> None:
    import io
    from PIL import Image

    assert icons.extract_domain_from_url("https://github.com/user/repo") == "github.com"
    assert icons.extract_domain_from_url("/Users/test/file.txt") is None
    assert icons.extract_domain_from_url("http://127.0.0.1:8080/secret") is None
    assert icons.get_favicon_data_uri("http://192.168.1.1", cache_dir=tmp_path) is None

    buf = io.BytesIO()
    Image.new("RGBA", (32, 32), (10, 132, 255, 255)).save(buf, format="PNG")
    png_bytes = buf.getvalue()

    class _FakeResp:
        status = 200
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self, _n: int) -> bytes:
            return png_bytes

    icons._MEMORY_FAVICON_CACHE.clear()
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **kw: _FakeResp())

    store = ConfigStore(path=tmp_path / "config.json")
    runtime = create_runtime(
        store=store,
        platform=IconTestPlatform(),
        audit=ActionAuditLogger(log_path=tmp_path / "audit.log"),
    )
    app = create_app(runtime, enable_mdns=False, enable_state_sync=False, enable_foreground_watch=False)
    client = TestClient(app)

    resp = client.get("/api/favicon", params={"url": "https://github.com"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["ok"] is True
    assert body["domain"] == "github.com"
    assert body["iconDataUri"].startswith("data:image/png;base64,")


def test_open_target_reuses_open_tab_and_respects_browser(monkeypatch, tmp_path: Path) -> None:
    import asyncio
    from mobile_deck.actions import ActionContext, default_registry
    from mobile_deck.config import ActionSpec
    from mobile_deck.platform.macos import MacOSAdapter

    adapter = MacOSAdapter()
    calls: list[list[str]] = []

    def fake_run(cmd, **_kw):
        calls.append(list(cmd))
        res = MagicMock()
        res.returncode = 0
        res.stderr = ""
        return res

    monkeypatch.setattr("mobile_deck.platform.macos.subprocess.run", fake_run)

    # 1. When an existing tab is found, focus it without launching a duplicate open command
    monkeypatch.setattr(adapter, "_focus_existing_browser_tab", lambda url, browser=None: True)
    adapter.open_target("https://github.com", browser="com.google.Chrome", reuse_tab=True)
    assert calls == []

    # 2. When no existing tab is open, open explicitly in the chosen browser
    monkeypatch.setattr(adapter, "_focus_existing_browser_tab", lambda url, browser=None: False)
    adapter.open_target("https://github.com", browser="com.google.Chrome", reuse_tab=True)
    assert calls == [["open", "-b", "com.google.Chrome", "https://github.com"]]

    # 3. OpenTargetAction forwards browser & reuseTab to platform
    mock_platform = MagicMock()
    store = ConfigStore(path=tmp_path / "config.json")
    ctx = ActionContext(platform=mock_platform, store=store, device_id="dev-1", button_id="b-url")
    outcome = asyncio.run(
        default_registry.dispatch(
            ActionSpec(
                type="open_target",
                params={"target": "https://github.com", "browser": "com.apple.Safari", "reuseTab": True},
            ),
            ctx,
        )
    )
    assert outcome.ok is True
    mock_platform.open_target.assert_called_once_with(
        "https://github.com", browser="com.apple.Safari", reuse_tab=True
    )


def test_ws_running_apps_sync_and_open_state(tmp_path: Path) -> None:
    import asyncio
    from fastapi.testclient import TestClient
    from mobile_deck.config import ConfigStore
    from mobile_deck.security import ActionAuditLogger
    from mobile_deck.server import create_app, create_runtime, sync_toggle_states_once
    from mobile_deck.templates import create_starter_config

    running_set = {"com.apple.finder"}
    cfg = create_starter_config()
    store = ConfigStore(path=tmp_path / "config.json", initial_config=cfg)
    platform = MagicMock()
    platform.name = "macos"
    platform.get_running_app_ids.side_effect = lambda: set(running_set)
    platform.get_state.return_value = False
    platform.get_foreground_app.return_value = None
    platform.switch_or_launch_app.return_value = None

    runtime = create_runtime(
        store=store,
        platform=platform,
        audit=ActionAuditLogger(log_path=tmp_path / "audit.log"),
    )
    app = create_app(
        runtime,
        enable_mdns=False,
        enable_state_sync=False,
        enable_foreground_watch=False,
    )
    client = TestClient(app)
    token = store.config.security.pairingToken

    with client.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "auth", "token": token, "deviceId": "phone-run"})
        assert ws.receive_json()["type"] == "auth_ok"

        ws.send_json({"type": "get_config", "id": "c1"})
        cfg_msg = ws.receive_json()
        assert cfg_msg["type"] == "config"
        assert "com.apple.finder" in cfg_msg["runningAppIds"]
        for _ in range(7):
            ws.receive_json()

        # Launching Chrome pushes immediate running=True state_update
        running_set.add("com.google.chrome")
        ws.send_json({"type": "run_action", "id": "r1", "buttonId": "btn-app-chrome", "trigger": "tap"})
        res = ws.receive_json()
        assert res["type"] == "action_result" and res["ok"] is True
        st = ws.receive_json()
        assert st["type"] == "state_update" and st["buttonId"] == "btn-app-chrome"
        assert st["state"]["running"] is True

        # Quitting Chrome pushes running=False on next poll
        running_set.discard("com.google.chrome")
        asyncio.run(sync_toggle_states_once(runtime))
        pushed = ws.receive_json()
        assert pushed["type"] == "state_update" and pushed["buttonId"] == "btn-app-chrome"
        assert pushed["state"]["running"] is False


def test_windows_list_apps_merges_installed_and_running(monkeypatch, tmp_path: Path) -> None:
    """WindowsAdapter.list_apps returns installed shortcuts/StartApps plus running flags."""
    import json as _json
    import subprocess as _sp
    from types import SimpleNamespace
    from mobile_deck.platform import windows as win_mod

    monkeypatch.setattr(win_mod, "_INSTALLED_APPS_CACHE", {"ts": 0.0, "items": []})
    monkeypatch.setenv("ProgramData", str(tmp_path / "ProgramData"))
    monkeypatch.setenv("APPDATA", str(tmp_path / "AppData"))

    apps_dir = tmp_path / "Apps"
    apps_dir.mkdir(parents=True)
    chrome_exe = apps_dir / "chrome.exe"
    spotify_exe = apps_dir / "Spotify.exe"
    chrome_exe.write_bytes(b"MZ")
    spotify_exe.write_bytes(b"MZ")

    start_dir = tmp_path / "ProgramData" / "Microsoft" / "Windows" / "Start Menu" / "Programs"
    start_dir.mkdir(parents=True)
    (start_dir / "Google Chrome.lnk").write_bytes(b"lnk")
    (start_dir / "Spotify.lnk").write_bytes(b"lnk")

    def fake_resolve(lnk: Path):
        if "Chrome" in lnk.name:
            return (str(chrome_exe), f"{chrome_exe},0")
        return (str(spotify_exe), f"{spotify_exe},0")

    monkeypatch.setattr(win_mod, "resolve_windows_shortcut", fake_resolve)
    monkeypatch.setattr(
        _sp,
        "run",
        lambda *a, **kw: SimpleNamespace(
            returncode=0,
            stdout=_json.dumps([{"Name": "Calculator", "AppID": "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App"}]),
            stderr="",
        ),
    )

    adapter = win_mod.WindowsAdapter()
    monkeypatch.setattr(
        adapter,
        "_running_gui_windows",
        lambda: {
            str(chrome_exe).lower(): {
                "appId": str(chrome_exe),
                "name": "Google Chrome",
                "running": True,
            }
        },
    )

    apps = adapter.list_apps()
    by_id = {str(item["appId"]).lower(): item for item in apps}

    assert str(chrome_exe).lower() in by_id
    assert by_id[str(chrome_exe).lower()]["running"] is True
    assert str(spotify_exe).lower() in by_id
    assert by_id[str(spotify_exe).lower()]["running"] is False
    assert "microsoft.windowscalculator_8wekyb3d8bbwe!app" in by_id
    assert by_id["microsoft.windowscalculator_8wekyb3d8bbwe!app"]["running"] is False

    running_ids = adapter.get_running_app_ids()
    assert running_ids is not None
    assert str(chrome_exe).lower() in running_ids
    assert "chrome" in running_ids
    assert str(spotify_exe).lower() not in running_ids


def test_windows_extract_icon_from_lnk_ico_and_cache(monkeypatch, tmp_path: Path) -> None:
    """Windows icon extraction resolves .lnk -> .ico/.png, returns PNG data URI, and caches it."""
    from PIL import Image
    from mobile_deck import icons as icons_mod
    from mobile_deck.platform import windows as win_mod

    monkeypatch.setattr(icons_mod.sys, "platform", "win32")
    cache_dir = tmp_path / "cache"
    icons_mod._MEMORY_ICON_CACHE.clear()

    ico_file = tmp_path / "demo.ico"
    img = Image.new("RGBA", (64, 64), (34, 197, 94, 255))
    img.save(ico_file, format="ICO", sizes=[(64, 64)])

    lnk_file = tmp_path / "DemoApp.lnk"
    lnk_file.write_bytes(b"lnk")

    monkeypatch.setattr(
        win_mod,
        "resolve_windows_shortcut",
        lambda p: (r"C:\Apps\Demo\demo.exe", f"{ico_file},0"),
    )

    uri = icons_mod.get_app_icon_data_uri(str(lnk_file), "DemoApp", cache_dir=cache_dir)
    assert uri is not None
    assert uri.startswith("data:image/png;base64,")
    assert f"{cache_dir}:{str(lnk_file).lower()}" in icons_mod._MEMORY_ICON_CACHE

    # Cached URI returned cleanly without re-extracting
    monkeypatch.setattr(win_mod, "resolve_windows_shortcut", lambda p: (None, None))
    cached = icons_mod.get_app_icon_data_uri(str(lnk_file), "DemoApp", cache_dir=cache_dir)
    assert cached == uri


def test_windows_extract_uwp_icon_from_manifest(monkeypatch, tmp_path: Path) -> None:
    """UWP AppID icon extraction reads AppxManifest.xml and selects highest-res scale asset."""
    import subprocess as _sp
    from types import SimpleNamespace
    from PIL import Image
    from mobile_deck import icons as icons_mod

    monkeypatch.setattr(icons_mod.sys, "platform", "win32")
    cache_dir = tmp_path / "cache"
    icons_mod._MEMORY_ICON_CACHE.clear()

    uwp_dir = tmp_path / "WindowsApps" / "CalcPkg"
    assets_dir = uwp_dir / "Assets"
    assets_dir.mkdir(parents=True)

    (uwp_dir / "AppxManifest.xml").write_text(
        """<?xml version="1.0" encoding="utf-8"?>
<Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10"
         xmlns:uap="http://schemas.microsoft.com/appx/manifest/uap/windows10">
  <Applications>
    <Application Id="App">
      <uap:VisualElements DisplayName="Calculator"
        Square150x150Logo="Assets\\CalcLogo.png" />
    </Application>
  </Applications>
</Package>""",
        encoding="utf-8",
    )
    Image.new("RGBA", (64, 64), (59, 130, 246, 255)).save(assets_dir / "CalcLogo.scale-100.png")
    Image.new("RGBA", (128, 128), (59, 130, 246, 255)).save(assets_dir / "CalcLogo.scale-200.png")

    monkeypatch.setattr(
        _sp,
        "run",
        lambda *a, **kw: SimpleNamespace(returncode=0, stdout=str(uwp_dir) + "\n", stderr=""),
    )

    uri = icons_mod.get_app_icon_data_uri(
        "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App",
        "Calculator",
        cache_dir=cache_dir,
    )
    assert uri is not None
    assert uri.startswith("data:image/png;base64,")

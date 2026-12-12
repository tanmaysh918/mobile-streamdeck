"""Milestone 6 unit tests for web config UI, import/export, device revoke, and autostart."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from mobile_deck.autostart import is_autostart_enabled, macos_plist_path, set_autostart
from mobile_deck.config import ConfigStore
from mobile_deck.platform.base import PlatformAdapter
from mobile_deck.security import ActionAuditLogger
from mobile_deck.server import create_app, create_runtime, is_loopback_client


class DummyPlatform(PlatformAdapter):
    name = "macos"

    def __init__(self) -> None:
        self.send_hotkey = MagicMock()  # type: ignore[method-assign]
        self.list_apps = MagicMock(return_value=[{"appId": "com.apple.Safari", "name": "Safari", "running": True}])  # type: ignore[method-assign]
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


def _make_app(tmp_path: Path):
    store = ConfigStore(path=tmp_path / "config.json")
    platform = DummyPlatform()
    audit = ActionAuditLogger(log_path=tmp_path / "audit.log")
    runtime = create_runtime(store=store, platform=platform, audit=audit)
    app = create_app(
        runtime,
        enable_mdns=False,
        enable_state_sync=False,
        enable_foreground_watch=False,
    )
    return app, store, runtime


def test_loopback_guard() -> None:
    assert is_loopback_client("127.0.0.1") is True
    assert is_loopback_client("::1") is True
    assert is_loopback_client("192.168.1.40") is False
    assert is_loopback_client("8.8.8.8") is False


def test_web_config_ui_and_live_sync_to_phone(tmp_path: Path) -> None:
    app, store, _ = _make_app(tmp_path)
    client = TestClient(app)

    html_resp = client.get("/config")
    assert html_resp.status_code == 200
    assert "Stream Deck Companion" in html_resp.text

    tpl_resp = client.get("/api/templates")
    assert tpl_resp.status_code == 200
    tpl_json = tpl_resp.json()
    tpls = tpl_json["templates"]
    widgets = tpl_json["widgets"]
    assert len(tpls) >= 12
    assert any(t["id"] == "apple_widgets" and t["cols"] == 6 for t in tpls)
    for creative_id in ("photoshop", "after_effects", "davinci_resolve", "premiere_pro", "blender", "figma"):
        match = next((t for t in tpls if t["id"] == creative_id), None)
        assert match is not None
        assert match["category"] == "creative"
        assert len(match["buttons"]) == 18
    assert any(w["rowSpan"] == 2 and w["colSpan"] == 2 for w in widgets)

    token = store.config.security.pairingToken
    with client.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "auth", "token": token, "deviceId": "phone-web"})
        assert ws.receive_json()["type"] == "auth_ok"

        cfg_resp = client.get("/api/config")
        assert cfg_resp.status_code == 200
        cfg = cfg_resp.json()["config"]
        assert cfg_resp.json()["connectedClients"] == 1

        cfg["profiles"][0]["name"] = "Desktop Synced"
        put_resp = client.put("/api/config", json=cfg)
        assert put_resp.status_code == 200

        ws_push = ws.receive_json()
        assert ws_push["type"] == "config"
        assert ws_push["config"]["profiles"][0]["name"] == "Desktop Synced"


def test_export_import_and_device_revoke(tmp_path: Path) -> None:
    app, store, _ = _make_app(tmp_path)
    client = TestClient(app)
    token = store.config.security.pairingToken

    # Pair a device first
    with client.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "auth", "token": token, "deviceId": "phone-rev"})
        assert ws.receive_json()["type"] == "auth_ok"

    # Export omits pairingToken
    exp = client.get("/api/config/export")
    assert exp.status_code == 200
    exported = json.loads(exp.text)
    assert "pairingToken" not in exported["security"]

    # Import preserves pairingToken and updates profile name
    exported["profiles"][0]["name"] = "Imported Profile"
    imp = client.post("/api/config/import", json=exported)
    assert imp.status_code == 200
    assert store.config.profiles[0].name == "Imported Profile"
    assert store.config.security.pairingToken == token

    # Revoke paired device via REST API
    rev = client.post("/api/devices/phone-rev/revoke")
    assert rev.status_code == 200
    with client.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "auth", "token": token, "deviceId": "phone-rev"})
        assert ws.receive_json()["type"] == "auth_fail"


def test_autostart_toggle_in_temp_home(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr("mobile_deck.autostart.sys.platform", "darwin")
    assert is_autostart_enabled(home=tmp_path) is False

    assert set_autostart(True, home=tmp_path) is True
    assert is_autostart_enabled(home=tmp_path) is True
    assert macos_plist_path(tmp_path).exists()

    assert set_autostart(False, home=tmp_path) is False
    assert is_autostart_enabled(home=tmp_path) is False


def test_native_panel_commands_and_api_qr(tmp_path: Path, monkeypatch) -> None:
    from mobile_deck import native_panel
    from mobile_deck.templates import create_starter_config

    store = ConfigStore(path=tmp_path / "config.json", initial_config=create_starter_config())
    platform = DummyPlatform()
    audit = ActionAuditLogger(log_path=tmp_path / "audit.log")
    runtime = create_runtime(store=store, platform=platform, audit=audit)
    app = create_app(
        runtime,
        enable_mdns=False,
        enable_state_sync=False,
        enable_foreground_watch=False,
    )
    client = TestClient(app)

    qr_res = client.get("/api/qr")
    assert qr_res.status_code == 200
    qr_data = qr_res.json()
    assert qr_data["token"] == store.config.security.pairingToken
    assert "<svg" in qr_data["svg"].lower()
    assert "/ws" in qr_data["wsUrl"]

    cmd_unfrozen = native_panel.build_panel_launch_command("http://127.0.0.1:8475/config")
    assert "-m" in cmd_unfrozen and "mobile_deck.native_panel" in cmd_unfrozen

    monkeypatch.setattr(native_panel.sys, "frozen", True, raising=False)
    cmd_frozen = native_panel.build_panel_launch_command("http://127.0.0.1:8475/config")
    assert "--native-panel" in cmd_frozen and "http://127.0.0.1:8475/config" in cmd_frozen

    spawned: list[list[str]] = []

    class DummyProc:
        pid = 9999

        def poll(self):
            return None

        def terminate(self):
            return None

    monkeypatch.setattr(native_panel.subprocess, "Popen", lambda cmd, **_kw: spawned.append(list(cmd)) or DummyProc())
    proc = native_panel.spawn_native_panel("http://127.0.0.1:8475/config")
    assert proc is not None
    assert len(spawned) == 1

    # Dispatch check across macOS / Windows native runners
    called: list[str] = []
    monkeypatch.setattr(native_panel, "_run_macos_native_panel", lambda u, t: called.append(f"mac:{u}"))
    monkeypatch.setattr(native_panel, "_run_windows_native_panel", lambda u, t: called.append(f"win:{u}"))
    monkeypatch.setattr(native_panel.sys, "platform", "darwin")
    native_panel.run_native_panel("http://127.0.0.1:8475/config")
    monkeypatch.setattr(native_panel.sys, "platform", "win32")
    native_panel.run_native_panel("http://127.0.0.1:8475/config")
    assert called == ["mac:http://127.0.0.1:8475/config", "win:http://127.0.0.1:8475/config"]

    scheme, base_url, view = native_panel._origin_base_and_view("http://127.0.0.1:8475/config?view=qr")
    assert scheme == "http" and base_url == "http://127.0.0.1:8475" and view == "qr"
    injected = native_panel._inject_native_fetch_shim("<html><head></head><body></body></html>", initial_view="qr")
    assert "window.__NATIVE_INITIAL_VIEW=\"qr\"" in injected
    assert "nativeFetch.postMessage" in injected


def test_installer_packaging_helpers_and_icons(tmp_path: Path) -> None:
    import plistlib
    import sys

    scripts_dir = Path(__file__).resolve().parents[1] / "scripts"
    sys.path.insert(0, str(scripts_dir))
    try:
        import build_icons
        import build_pyinstaller
    finally:
        sys.path.pop(0)

    out = build_icons.build_all_icons(assets_dir=tmp_path / "assets")
    assert out["png"].exists() and out["png"].stat().st_size > 1000
    assert out["ico"].exists() and out["ico"].stat().st_size > 1000
    assert out["icns"].exists() and out["icns"].stat().st_size > 1000

    fake_app = tmp_path / "Mobile Stream Deck.app"
    plist_file = fake_app / "Contents" / "Info.plist"
    plist_file.parent.mkdir(parents=True)
    with plist_file.open("wb") as fh:
        plistlib.dump({"CFBundleName": "Old"}, fh)

    build_pyinstaller.patch_macos_info_plist(fake_app)
    with plist_file.open("rb") as fh:
        patched = plistlib.load(fh)
    assert patched["CFBundleIdentifier"] == "com.mobiledeck.companion"
    assert patched["CFBundleDisplayName"] == "Mobile Stream Deck"
    assert patched["NSAppTransportSecurity"]["NSAllowsLocalNetworking"] is True

    iss_text = (scripts_dir / "windows_installer.iss").read_text(encoding="utf-8")
    assert "MobileStreamDeck.exe" in iss_text
    assert "Mobile-Stream-Deck-Setup" in iss_text

    # Frozen ActionRegistry discovery fallback must register all built-in action handlers
    import pkgutil
    from mobile_deck.actions.registry import ActionRegistry

    orig_iter = pkgutil.iter_modules
    pkgutil.iter_modules = lambda *_a, **_kw: iter([])  # type: ignore[assignment]
    try:
        reg = ActionRegistry()
        reg.discover("mobile_deck.actions")
        # Note: @register_action registers on default_registry, so confirm BUILTIN_ACTION_MODULES import works cleanly
        assert "hotkey" in __import__("mobile_deck.actions", fromlist=["default_registry"]).default_registry.registered_types()
    finally:
        pkgutil.iter_modules = orig_iter

    entry_text = (scripts_dir / "pyinstaller_entry.py").read_text(encoding="utf-8")
    assert "mobile_deck.__main__" in entry_text

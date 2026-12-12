"""Milestone 3 unit tests for app switching, media, text, open_target, system, and list_apps."""

from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from mobile_deck.actions import ActionContext, default_registry
from mobile_deck.config import ActionSpec, CURRENT_SCHEMA_VERSION, ConfigStore, migrate_config_dict
from mobile_deck.platform.base import PlatformAdapter
from mobile_deck.security import ActionAuditLogger
from mobile_deck.server import create_app, create_runtime
from mobile_deck.templates import create_starter_config


class StubPlatformAdapter(PlatformAdapter):
    name = "macos"

    def __init__(self) -> None:
        self.send_hotkey = MagicMock()  # type: ignore[method-assign]
        self.list_apps = MagicMock(  # type: ignore[method-assign]
            return_value=[
                {"appId": "com.google.Chrome", "name": "Google Chrome", "running": True},
                {"appId": "com.microsoft.VSCode", "name": "Visual Studio Code", "running": False},
            ]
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


def test_registry_discovers_all_milestone3_actions() -> None:
    registered = set(default_registry.registered_types())
    assert {"hotkey", "switch_app", "media", "type_text", "open_target", "system"}.issubset(registered)


def test_milestone3_actions_dispatch_to_platform(tmp_path: Path) -> None:
    store = ConfigStore(path=tmp_path / "config.json")
    platform = StubPlatformAdapter()
    ctx = ActionContext(platform=platform, store=store, device_id="dev-1", button_id="b1")

    assert asyncio.run(
        default_registry.dispatch(
            ActionSpec(type="switch_app", params={"appId": "com.google.Chrome", "name": "Chrome"}),
            ctx,
        )
    ).ok
    platform.switch_or_launch_app.assert_called_once_with("com.google.Chrome", "Chrome")

    assert asyncio.run(
        default_registry.dispatch(
            ActionSpec(type="type_text", params={"text": "hello world", "paste": True}),
            ctx,
        )
    ).ok
    platform.type_text.assert_called_once_with("hello world", paste=True)

    assert asyncio.run(
        default_registry.dispatch(
            ActionSpec(type="open_target", params={"target": "https://example.com"}),
            ctx,
        )
    ).ok
    platform.open_target.assert_called_once_with("https://example.com")

    assert asyncio.run(
        default_registry.dispatch(
            ActionSpec(type="system", params={"command": "lock_screen"}),
            ctx,
        )
    ).ok
    platform.system_action.assert_called_once_with("lock_screen")


def test_media_set_volume_uses_params_override(tmp_path: Path) -> None:
    store = ConfigStore(path=tmp_path / "config.json")
    platform = StubPlatformAdapter()
    ctx = ActionContext(
        platform=platform,
        store=store,
        device_id="dev-1",
        button_id="btn-vol-slider",
        params_override={"level": 72},
    )
    outcome = asyncio.run(
        default_registry.dispatch(
            ActionSpec(type="media", params={"command": "set_volume", "level": 50}),
            ctx,
        )
    )
    assert outcome.ok is True
    platform.media_control.assert_called_once_with("set_volume", step=6, level=72)


def test_ws_list_apps_and_starter_buttons(tmp_path: Path) -> None:
    store = ConfigStore(path=tmp_path / "config.json", initial_config=create_starter_config())
    platform = StubPlatformAdapter()
    audit = ActionAuditLogger(log_path=tmp_path / "audit.log")
    runtime = create_runtime(store=store, platform=platform, audit=audit)
    app = create_app(runtime, enable_mdns=False)
    client = TestClient(app)

    token = store.config.security.pairingToken
    with client.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "auth", "token": token, "deviceId": "phone-1"})
        assert ws.receive_json()["type"] == "auth_ok"

        ws.send_json({"type": "list_apps", "id": "apps-1"})
        apps_msg = ws.receive_json()
        assert apps_msg["type"] == "apps"
        assert len(apps_msg["apps"]) == 2
        assert apps_msg["apps"][0]["appId"] == "com.google.Chrome"

        ws.send_json(
            {
                "type": "run_action",
                "id": "act-vol",
                "buttonId": "btn-vol-slider",
                "trigger": "tap",
                "paramsOverride": {"level": 35},
            }
        )
        res = ws.receive_json()
        assert res["ok"] is True
        platform.media_control.assert_called_once_with("set_volume", step=6, level=35)


def test_migrate_v1_starter_config_upgrades_to_v2() -> None:
    v1_raw = {
        "schemaVersion": 1,
        "activeProfileId": "default",
        "profiles": [
            {
                "id": "default",
                "name": "Starter",
                "pages": [
                    {
                        "id": "page-main",
                        "name": "Main",
                        "rows": 3,
                        "cols": 5,
                        "buttons": [{"id": "btn-copy"}],
                    }
                ],
            }
        ],
    }
    migrated = migrate_config_dict(v1_raw)
    assert migrated["schemaVersion"] == CURRENT_SCHEMA_VERSION
    assert len(migrated["profiles"]) == 1
    assert len(migrated["profiles"][0]["pages"]) == 1
    assert migrated["profiles"][0]["pages"][0]["buttons"] == []

    custom_raw = {
        "schemaVersion": 6,
        "activeProfileId": "default",
        "profiles": [
            {
                "id": "default",
                "name": "Custom",
                "pages": [
                    {
                        "id": "page-main",
                        "name": "Main",
                        "rows": 3,
                        "cols": 5,
                        "buttons": [{"id": "custom-btn-1"}],
                    }
                ],
            }
        ],
    }
    preserved = migrate_config_dict(custom_raw)
    assert preserved["profiles"][0]["pages"][0]["buttons"][0]["id"] == "custom-btn-1"


def test_macos_switch_or_launch_restores_minimized_windows(monkeypatch) -> None:
    import subprocess
    from mobile_deck.platform import macos as macos_mod

    class FakeRunningApp:
        def __init__(self, pid: int, hidden: bool = False) -> None:
            self._pid = pid
            self._hidden = hidden
            self.unhid = False
            self.activated_opts: list[int] = []

        def isHidden(self) -> bool:
            return self._hidden

        def unhide(self) -> None:
            self.unhid = True

        def processIdentifier(self) -> int:
            return self._pid

        def activateWithOptions_(self, opts: int) -> None:
            self.activated_opts.append(opts)

    adapter = macos_mod.MacOSAdapter()
    fake_app = FakeRunningApp(pid=4242, hidden=True)
    monkeypatch.setattr(adapter, "_find_running_apps_native", lambda _id, _n: [fake_app])
    monkeypatch.setattr(adapter, "_restore_windows_ax", lambda _pid: (1, 1, 1, True))

    calls: list[str] = []
    monkeypatch.setattr(macos_mod, "_run_osascript", lambda s: calls.append(s) or "")

    run_calls: list[list[str]] = []

    def fake_subproc_run(cmd, **_kwargs):
        run_calls.append(list(cmd))
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(macos_mod.subprocess, "run", fake_subproc_run)

    # 1. Native AX restore succeeded -> unhides, activates, no duplicate reopen needed
    adapter.switch_or_launch_app("com.google.Chrome", "Google Chrome")
    assert fake_app.unhid is True
    assert fake_app.activated_opts == [3]
    assert calls == []
    assert run_calls == [["open", "-b", "com.google.Chrome"]]

    # 2. AX couldn't see/restore any window -> sends miniaturized + reopen + activate
    calls.clear()
    run_calls.clear()
    monkeypatch.setattr(adapter, "_restore_windows_ax", lambda _pid: (0, 0, 0, False))
    adapter.switch_or_launch_app("com.apple.Safari", "Safari")
    assert len(calls) == 1
    assert "miniaturized of w" in calls[0]
    assert "reopen" in calls[0] and "activate" in calls[0]

    # 3. App not running at all -> launches cleanly with `open -b`
    calls.clear()
    run_calls.clear()
    monkeypatch.setattr(adapter, "_find_running_apps_native", lambda _id, _n: [])
    monkeypatch.setattr(macos_mod, "_run_osascript", lambda _s: "not_running")
    adapter.switch_or_launch_app("com.spotify.client", "Spotify")
    assert run_calls == [["open", "-b", "com.spotify.client"]]

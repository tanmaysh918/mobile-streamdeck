"""Milestone 1 unit tests for config schema, protocol, action registry, and WS auth."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from mobile_deck.actions import ActionRegistry
from mobile_deck.actions.hotkey import HotkeyAction
from mobile_deck.config import (
    CURRENT_SCHEMA_VERSION,
    ConfigStore,
    DeckConfig,
    migrate_config_dict,
)
from mobile_deck.platform.base import PlatformAdapter
from mobile_deck.protocol import AuthMessage, PingMessage, parse_client_message, sanitize_config_for_client
from mobile_deck.security import ActionAuditLogger
from mobile_deck.server import create_app, create_runtime
from mobile_deck.templates import create_starter_config


class MockPlatformAdapter(PlatformAdapter):
    name = "macos"

    def __init__(self) -> None:
        self.send_hotkey = MagicMock()  # type: ignore[method-assign]
        self.list_apps = MagicMock(return_value=[])  # type: ignore[method-assign]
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


def test_config_store_creates_and_reloads(tmp_path: Path) -> None:
    cfg_path = tmp_path / "config.json"
    store = ConfigStore(path=cfg_path)

    assert cfg_path.exists()
    assert store.config.schemaVersion == CURRENT_SCHEMA_VERSION
    assert len(store.config.profiles) == 1
    assert len(store.config.profiles[0].pages) == 1
    assert store.config.profiles[0].pages[0].cols == 6
    assert store.config.profiles[0].pages[0].buttons == []

    reloaded = ConfigStore(path=cfg_path)
    assert reloaded.config.security.pairingToken == store.config.security.pairingToken


def test_config_migration_rejects_future_version() -> None:
    with pytest.raises(ValueError, match="newer than supported"):
        migrate_config_dict({"schemaVersion": CURRENT_SCHEMA_VERSION + 1})


def test_protocol_parse_and_sanitize() -> None:
    msg = parse_client_message('{"type":"auth","token":"abc","deviceId":"dev-1"}')
    assert isinstance(msg, AuthMessage)
    assert msg.deviceId == "dev-1"

    ping = parse_client_message('{"type":"ping","id":"p1","clientTime":123}')
    assert isinstance(ping, PingMessage)

    raw_cfg = DeckConfig().model_dump()
    sanitized = sanitize_config_for_client(raw_cfg)
    assert "pairingToken" not in sanitized["security"]
    assert "allowedScripts" not in sanitized["security"]


def test_action_registry_dispatches_hotkey(tmp_path: Path) -> None:
    registry = ActionRegistry()
    registry.register(HotkeyAction)
    assert "hotkey" in registry.registered_types()

    store = ConfigStore(path=tmp_path / "config.json", initial_config=create_starter_config())
    platform = MockPlatformAdapter()
    from mobile_deck.actions.base import ActionContext

    btn = store.config.find_button("btn-copy")
    assert btn is not None
    ctx = ActionContext(
        platform=platform,
        store=store,
        device_id="dev-1",
        button_id=btn.id,
    )
    outcome = asyncio.run(registry.dispatch(btn.action, ctx))
    assert outcome.ok is True
    platform.send_hotkey.assert_called_once()


def _make_test_app(tmp_path: Path, max_actions: int = 25):
    store = ConfigStore(path=tmp_path / "config.json", initial_config=create_starter_config())
    store.config.security.maxActionsPerWindow = max_actions
    store.save()
    platform = MockPlatformAdapter()
    audit = ActionAuditLogger(log_path=tmp_path / "audit.log")
    runtime = create_runtime(store=store, platform=platform, audit=audit)
    app = create_app(runtime, enable_mdns=False, enable_state_sync=False)
    return app, store, platform, runtime, audit


def _receive_of_type(ws, expected_type: str):
    while True:
        msg = ws.receive_json()
        if msg.get("type") == expected_type:
            return msg


def test_ws_rejects_unauthenticated_message(tmp_path: Path) -> None:
    app, *_ = _make_test_app(tmp_path)
    client = TestClient(app)

    with client.websocket_connect("/ws") as ws:
        hello = ws.receive_json()
        assert hello["type"] == "hello"

        ws.send_json({"type": "get_config", "id": "1"})
        resp = ws.receive_json()
        assert resp["type"] == "auth_fail"


def test_ws_rejects_bad_token(tmp_path: Path) -> None:
    app, *_ = _make_test_app(tmp_path)
    client = TestClient(app)

    with client.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "auth", "token": "wrong-token", "deviceId": "phone-1"})
        resp = ws.receive_json()
        assert resp["type"] == "auth_fail"


def test_ws_auth_config_hotkey_audit_and_revocation(tmp_path: Path) -> None:
    app, store, platform, runtime, audit = _make_test_app(tmp_path)
    token = store.config.security.pairingToken
    client = TestClient(app)

    with client.websocket_connect("/ws") as ws:
        hello = ws.receive_json()
        assert hello["type"] == "hello"

        ws.send_json(
            {
                "type": "auth",
                "id": "a1",
                "token": token,
                "deviceId": "phone-1",
                "deviceName": "Test Phone",
            }
        )
        auth_ok = ws.receive_json()
        assert auth_ok["type"] == "auth_ok"

        ws.send_json({"type": "get_config", "id": "c1"})
        cfg_msg = ws.receive_json()
        assert cfg_msg["type"] == "config"
        assert "pairingToken" not in cfg_msg["config"]["security"]

        ws.send_json({"type": "run_action", "id": "r1", "buttonId": "btn-copy", "trigger": "tap"})
        result = _receive_of_type(ws, "action_result")
        assert result == {
            "type": "action_result",
            "id": "r1",
            "buttonId": "btn-copy",
            "ok": True,
            "error": None,
        }
        platform.send_hotkey.assert_called_once()

    audit_lines = audit.log_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(audit_lines) == 1
    entry = json.loads(audit_lines[0])
    assert entry["deviceId"] == "phone-1"
    assert entry["buttonId"] == "btn-copy"
    assert entry["ok"] is True

    assert runtime.auth.revoke_device("phone-1") is True
    with client.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "auth", "token": token, "deviceId": "phone-1"})
        auth_fail = ws.receive_json()
        assert auth_fail["type"] == "auth_fail"


def test_ws_rate_limiting(tmp_path: Path) -> None:
    app, store, platform, *_ = _make_test_app(tmp_path, max_actions=2)
    token = store.config.security.pairingToken
    client = TestClient(app)

    with client.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "auth", "token": token, "deviceId": "phone-rl"})
        assert ws.receive_json()["type"] == "auth_ok"

        for idx in range(3):
            ws.send_json({"type": "run_action", "id": f"r{idx}", "buttonId": "btn-copy"})
            res = ws.receive_json()
            if idx < 2:
                assert res["ok"] is True
            else:
                assert res["ok"] is False
                assert "Rate limit" in (res["error"] or "")

    assert platform.send_hotkey.call_count == 2


def test_qr_endpoint_renders_pairing_details(tmp_path: Path) -> None:
    app, store, *_ = _make_test_app(tmp_path)
    client = TestClient(app)

    resp = client.get("/qr")
    assert resp.status_code == 200
    assert store.config.security.pairingToken in resp.text

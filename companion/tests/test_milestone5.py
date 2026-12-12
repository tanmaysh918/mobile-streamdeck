"""Milestone 5 unit tests for folders, update_config security, and foreground_app pushes."""

from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from mobile_deck.actions import default_registry
from mobile_deck.config import ConfigStore
from mobile_deck.platform.base import PlatformAdapter
from mobile_deck.security import ActionAuditLogger
from mobile_deck.server import create_app, create_runtime, sync_foreground_app_once
from mobile_deck.templates import create_starter_config


class ForegroundMockPlatform(PlatformAdapter):
    name = "macos"

    def __init__(self) -> None:
        self.fg_app: dict[str, str] | None = {"appId": "com.apple.finder", "title": "Finder"}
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

    def get_foreground_app(self) -> dict[str, str] | None:
        return self.fg_app


def test_folder_nested_button_lookup_and_registry(tmp_path: Path) -> None:
    assert {"folder", "page_switch"}.issubset(set(default_registry.registered_types()))

    store = ConfigStore(path=tmp_path / "config.json", initial_config=create_starter_config())
    nested = store.config.find_button("btn-open-github")
    assert nested is not None
    assert nested.action.type == "open_target"
    assert any(p.id == "coding" for p in store.config.profiles)


def test_ws_update_config_preserves_security_and_foreground_app_pushes(tmp_path: Path) -> None:
    store = ConfigStore(path=tmp_path / "config.json", initial_config=create_starter_config())
    store.config.security.allowedScripts = {"safe_echo": ["echo", "hi"]}
    store.save()

    platform = ForegroundMockPlatform()
    audit = ActionAuditLogger(log_path=tmp_path / "audit.log")
    runtime = create_runtime(store=store, platform=platform, audit=audit)
    app = create_app(
        runtime,
        enable_mdns=False,
        enable_state_sync=False,
        enable_foreground_watch=False,
    )
    client = TestClient(app)

    original_token = store.config.security.pairingToken
    with client.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "auth", "token": original_token, "deviceId": "phone-1"})
        assert ws.receive_json()["type"] == "auth_ok"

        ws.send_json({"type": "get_config", "id": "c1"})
        cfg_msg = ws.receive_json()
        assert cfg_msg["type"] == "config"

        # Client attempts to update a button label AND tries to tamper with security
        edited = dict(cfg_msg["config"])
        edited["profiles"][0]["pages"][0]["buttons"][0]["label"] = "Browser"
        edited["security"] = {"pairingToken": "hacked", "scriptsEnabled": True}

        ws.send_json({"type": "update_config", "id": "u1", "config": edited})
        updated_msg = ws.receive_json()
        while updated_msg["type"] != "config":
            updated_msg = ws.receive_json()
        assert updated_msg["type"] == "config"
        assert updated_msg["config"]["profiles"][0]["pages"][0]["buttons"][0]["label"] == "Browser"
        assert "pairingToken" not in updated_msg["config"]["security"]
        assert store.config.security.pairingToken == original_token
        assert store.config.security.scriptsEnabled is False
        assert store.config.security.allowedScripts == {"safe_echo": ["echo", "hi"]}

        # Foreground app polling pushes foreground_app only on change
        asyncio.run(sync_foreground_app_once(runtime))
        fg1 = ws.receive_json()
        assert fg1 == {
            "type": "foreground_app",
            "id": None,
            "appId": "com.apple.finder",
            "title": "Finder",
        }

        platform.fg_app = {"appId": "com.microsoft.VSCode", "title": "server.py"}
        asyncio.run(sync_foreground_app_once(runtime))
        fg2 = ws.receive_json()
        assert fg2["type"] == "foreground_app"
        assert fg2["appId"] == "com.microsoft.VSCode"

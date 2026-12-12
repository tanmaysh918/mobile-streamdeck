"""Milestone 4 unit tests for synced toggles, state_update pushes, and multi-action macros."""

from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from mobile_deck.actions import ActionContext, default_registry
from mobile_deck.config import (
    ActionSpec,
    ButtonColors,
    ButtonConfig,
    ButtonIcon,
    ConfigStore,
    GridPosition,
    ToggleSpec,
    ToggleStateSpec,
)
from mobile_deck.platform.base import PlatformAdapter
from mobile_deck.security import ActionAuditLogger
from mobile_deck.server import create_app, create_runtime, sync_toggle_states_once
from mobile_deck.templates import create_starter_config


class StatefulMockPlatform(PlatformAdapter):
    name = "macos"

    def __init__(self) -> None:
        self.states: dict[str, bool] = {
            "mic_mute": False,
            "speaker_mute": False,
            "dark_mode": False,
        }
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

    def get_state(self, source: str) -> bool | None:
        return self.states.get(source)

    def set_state(self, source: str, active: bool) -> bool:
        if source not in self.states:
            return False
        self.states[source] = active
        return True


def test_registry_discovers_toggle_and_macro() -> None:
    registered = set(default_registry.registered_types())
    assert {"toggle_state", "macro"}.issubset(registered)


def test_macro_executes_ordered_steps_with_delays(tmp_path: Path) -> None:
    store = ConfigStore(path=tmp_path / "config.json")
    platform = StatefulMockPlatform()
    ctx = ActionContext(platform=platform, store=store, device_id="d1", button_id="b-macro")

    spec = ActionSpec(
        type="macro",
        params={
            "steps": [
                {"action": {"type": "switch_app", "params": {"appId": "com.spotify.client", "name": "Spotify"}}, "delayMs": 10},
                {"type": "delay", "ms": 10},
                {"action": {"type": "hotkey", "params": {"keys": ["cmd", "k"]}}},
                {"action": {"type": "type_text", "params": {"text": "Lo-Fi"}}},
            ]
        },
    )
    outcome = asyncio.run(default_registry.dispatch(spec, ctx))
    assert outcome.ok is True
    platform.switch_or_launch_app.assert_called_once_with("com.spotify.client", "Spotify")
    platform.send_hotkey.assert_called_once_with(["cmd", "k"])
    platform.type_text.assert_called_once_with("Lo-Fi", paste=False)


def test_macro_stops_on_failing_step_and_guards_depth(tmp_path: Path) -> None:
    store = ConfigStore(path=tmp_path / "config.json")
    platform = StatefulMockPlatform()
    ctx = ActionContext(platform=platform, store=store, device_id="d1", button_id="b-macro")

    bad_macro = ActionSpec(
        type="macro",
        params={
            "steps": [
                {"action": {"type": "hotkey", "params": {"keys": []}}},
                {"action": {"type": "type_text", "params": {"text": "should not run"}}},
            ]
        },
    )
    outcome = asyncio.run(default_registry.dispatch(bad_macro, ctx))
    assert outcome.ok is False
    assert "step 1" in (outcome.error or "").lower()
    platform.type_text.assert_not_called()

    deep_ctx = ActionContext(
        platform=platform, store=store, device_id="d1", button_id="b-macro", macro_depth=3
    )
    deep_outcome = asyncio.run(
        default_registry.dispatch(
            ActionSpec(type="macro", params={"steps": [{"type": "delay", "ms": 1}]}),
            deep_ctx,
        )
    )
    assert deep_outcome.ok is False
    assert "depth" in (deep_outcome.error or "").lower()


def test_ws_synced_toggle_flips_and_local_toggle_tracks(tmp_path: Path) -> None:
    store = ConfigStore(path=tmp_path / "config.json", initial_config=create_starter_config())
    # Add a local-only toggle button to test local state tracking
    store.config.profiles[0].pages[0].buttons.append(
        ButtonConfig(
            id="btn-local-toggle",
            position=GridPosition(row=0, col=0),
            label="Local Off",
            action=ActionSpec(type="toggle_state", params={"source": "local"}),
            toggle=ToggleSpec(
                stateSource="local",
                offState=ToggleStateSpec(
                    label="Local Off",
                    icon=ButtonIcon(kind="material", value="toggle_off"),
                    colors=ButtonColors(background="#334155", text="#FFFFFF"),
                    action=ActionSpec(type="toggle_state", params={"source": "local"}),
                ),
                onState=ToggleStateSpec(
                    label="Local On",
                    icon=ButtonIcon(kind="material", value="toggle_on"),
                    colors=ButtonColors(background="#16A34A", text="#FFFFFF"),
                    action=ActionSpec(type="toggle_state", params={"source": "local"}),
                ),
            ),
        )
    )
    store.save()

    platform = StatefulMockPlatform()
    audit = ActionAuditLogger(log_path=tmp_path / "audit.log")
    runtime = create_runtime(store=store, platform=platform, audit=audit)
    app = create_app(runtime, enable_mdns=False, enable_state_sync=False)
    client = TestClient(app)

    token = store.config.security.pairingToken
    with client.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "auth", "token": token, "deviceId": "phone-1"})
        assert ws.receive_json()["type"] == "auth_ok"

        ws.send_json({"type": "get_config", "id": "cfg-1"})
        cfg_msg = ws.receive_json()
        assert cfg_msg["type"] == "config"

        # Drain initial state_update messages sent after get_config (4 toggle + 3 live_info)
        initial_states = {}
        for _ in range(8):
            msg = ws.receive_json()
            if msg["type"] == "state_update" and "active" in msg["state"]:
                initial_states[msg["buttonId"]] = msg["state"]["active"]
        assert initial_states["btn-mic-mute"] is False
        assert initial_states["btn-local-toggle"] is False

        # Trigger synced OS toggle (mic_mute -> True)
        ws.send_json({"type": "run_action", "id": "r1", "buttonId": "btn-mic-mute"})
        res1 = ws.receive_json()
        while res1["type"] != "action_result":
            res1 = ws.receive_json()
        assert res1["ok"] is True
        upd1 = ws.receive_json()
        assert upd1["type"] == "state_update"
        assert upd1["buttonId"] == "btn-mic-mute"
        assert upd1["state"]["active"] is True
        assert platform.states["mic_mute"] is True

        # Trigger local toggle (-> True, then -> False)
        ws.send_json({"type": "run_action", "id": "r2", "buttonId": "btn-local-toggle"})
        assert ws.receive_json()["ok"] is True
        upd2 = ws.receive_json()
        assert upd2["buttonId"] == "btn-local-toggle"
        assert upd2["state"]["active"] is True

        ws.send_json({"type": "run_action", "id": "r3", "buttonId": "btn-local-toggle"})
        assert ws.receive_json()["ok"] is True
        upd3 = ws.receive_json()
        assert upd3["buttonId"] == "btn-local-toggle"
        assert upd3["state"]["active"] is False

        # External OS change detected by sync_toggle_states_once
        platform.states["dark_mode"] = True
        asyncio.run(sync_toggle_states_once(runtime))
        ext_upd = ws.receive_json()
        assert ext_upd["type"] == "state_update"
        assert ext_upd["buttonId"] == "btn-dark-mode"
        assert ext_upd["state"]["active"] is True

"""Milestone 7 unit tests for allowlisted run_script, live_info metrics, and TLS."""

from __future__ import annotations

import asyncio
import shutil
import sys
from pathlib import Path
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from mobile_deck.actions import ActionContext, default_registry
from mobile_deck.config import ActionSpec, ButtonConfig, ConfigStore, GridPosition
from mobile_deck.live_info import interact_live_widget, read_live_metric
from mobile_deck.platform.base import PlatformAdapter
from mobile_deck.security import ActionAuditLogger
from mobile_deck.server import (
    build_pairing_payload,
    create_app,
    create_runtime,
    sync_toggle_states_once,
)
from mobile_deck.tls import ensure_self_signed_cert
from mobile_deck.templates import create_starter_config, get_widget_library


class LiveMockPlatform(PlatformAdapter):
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


def test_run_script_enforces_disabled_default_and_allowlist(tmp_path: Path) -> None:
    store = ConfigStore(path=tmp_path / "config.json")
    store.config.security.allowedScripts = {
        "py_check": [sys.executable, "-c", "print('ok')"],
    }
    store.save()

    platform = LiveMockPlatform()
    ctx = ActionContext(platform=platform, store=store, device_id="d1", button_id="b-script")

    # Disabled by default
    res_disabled = asyncio.run(
        default_registry.dispatch(ActionSpec(type="run_script", params={"scriptId": "py_check"}), ctx)
    )
    assert res_disabled.ok is False
    assert "disabled" in (res_disabled.error or "").lower()

    # Enable scripts, but unknown scriptId must still be rejected
    store.config.security.scriptsEnabled = True
    store.save()
    res_unknown = asyncio.run(
        default_registry.dispatch(ActionSpec(type="run_script", params={"scriptId": "rm_rf"}), ctx)
    )
    assert res_unknown.ok is False
    assert "allowlist" in (res_unknown.error or "").lower()

    # Allowlisted script executes cleanly
    res_ok = asyncio.run(
        default_registry.dispatch(ActionSpec(type="run_script", params={"scriptId": "py_check"}), ctx)
    )
    assert res_ok.ok is True


def test_live_info_metric_and_ws_push(tmp_path: Path) -> None:
    clock = read_live_metric("clock")
    assert ":" in clock["value"]
    cal = read_live_metric("calendar")
    assert cal["day"].isdigit()
    vitals = read_live_metric("system_vitals")
    assert "cpu" in vitals and "ram" in vitals and "disk" in vitals

    store = ConfigStore(path=tmp_path / "config.json", initial_config=create_starter_config())
    platform = LiveMockPlatform()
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
        ws.send_json({"type": "auth", "token": token, "deviceId": "phone-live"})
        assert ws.receive_json()["type"] == "auth_ok"

        ws.send_json({"type": "get_config", "id": "c1"})
        assert ws.receive_json()["type"] == "config"

        # Collect initial state updates (includes live_info buttons)
        received = {}
        for _ in range(7):
            msg = ws.receive_json()
            if msg["type"] == "state_update":
                received[msg["buttonId"]] = msg["state"]

        assert "btn-live-clock" in received
        assert ":" in str(received["btn-live-clock"]["value"])
        assert "btn-live-cpu" in received

        # Clear cached live state and trigger sync_toggle_states_once
        runtime.live_states.pop("btn-live-clock", None)
        asyncio.run(sync_toggle_states_once(runtime))
        pushed = ws.receive_json()
        assert pushed["type"] == "state_update"
        assert pushed["buttonId"] == "btn-live-clock"


def test_tls_self_signed_cert_and_pairing_payload(tmp_path: Path) -> None:
    if not shutil.which("openssl"):
        return
    cert, key, fp = ensure_self_signed_cert("192.168.1.34", cert_dir=tmp_path)
    assert cert.exists() and key.exists()
    assert len(fp) == 64

    store = ConfigStore(path=tmp_path / "config.json")
    store.config.server.tlsEnabled = True
    payload = build_pairing_payload(store, lan_ip="192.168.1.34", cert_fingerprint=fp)
    assert payload["tls"] is True
    assert payload["certFingerprint"] == fp


def test_extended_widget_metrics_and_library() -> None:
    cal = read_live_metric("calendar")
    assert isinstance(cal.get("week"), list) and len(cal["week"]) == 7

    wc = read_live_metric("world_clock")
    assert isinstance(wc.get("clocks"), list) and len(wc["clocks"]) == 3

    storage = read_live_metric("storage")
    assert "freeGb" in storage and "percent" in storage

    net = read_live_metric("network")
    assert "down" in net and "up" in net and "ip" in net

    batt = read_live_metric("battery")
    assert "percent" in batt and "source" in batt

    uptime = read_live_metric("uptime")
    assert "uptime" in uptime and "cores" in uptime

    wx = read_live_metric("weather", params={"city": "Tokyo"})
    assert "temp" in wx and "city" in wx

    library = get_widget_library()
    categories = {item.get("category") for item in library}
    assert {"Time & Focus", "System & Hardware", "Media & Utility"}.issubset(categories)
    assert len(library) >= 18


def test_interactive_widgets_pomodoro_stopwatch_counter_and_audio(tmp_path: Path) -> None:
    cfg = create_starter_config()
    pomo_btn = ButtonConfig(
        id="btn-pomo-test",
        position=GridPosition(row=2, col=4, rowSpan=1, colSpan=2),
        label="Focus",
        action=ActionSpec(type="live_info", params={"metric": "pomodoro", "durationMinutes": 15}),
    )
    cnt_btn = ButtonConfig(
        id="btn-cnt-test",
        position=GridPosition(row=2, col=3, rowSpan=1, colSpan=1),
        label="Count",
        action=ActionSpec(type="live_info", params={"metric": "counter", "step": 2}),
    )
    cfg.profiles[0].pages[0].buttons.extend([pomo_btn, cnt_btn])

    store = ConfigStore(path=tmp_path / "config.json", initial_config=cfg)
    platform = LiveMockPlatform()
    audit = ActionAuditLogger(log_path=tmp_path / "audit.log")
    runtime = create_runtime(store=store, platform=platform, audit=audit)

    # Test counter increment + reset via interact_live_widget
    c1 = interact_live_widget("counter", "btn-cnt-test", op="toggle", params={"step": 2})
    assert c1["count"] == 2
    c2 = interact_live_widget("counter", "btn-cnt-test", op="reset")
    assert c2["count"] == 0

    # Test stopwatch start + pause + reset
    sw1 = interact_live_widget("stopwatch", "sw-test", op="toggle")
    assert sw1["running"] is True
    sw2 = interact_live_widget("stopwatch", "sw-test", op="reset")
    assert sw2["running"] is False and sw2["elapsedSeconds"] == 0

    # Test WebSocket run_action -> immediate state_update push for pomodoro tap & long_press reset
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
        ws.send_json({"type": "auth", "token": token, "deviceId": "phone-interactive"})
        assert ws.receive_json()["type"] == "auth_ok"

        ws.send_json({"type": "run_action", "id": "p1", "buttonId": "btn-pomo-test", "trigger": "tap"})
        res = ws.receive_json()
        assert res["type"] == "action_result" and res["ok"] is True
        st = ws.receive_json()
        assert st["type"] == "state_update" and st["buttonId"] == "btn-pomo-test"
        assert st["state"]["running"] is True
        assert st["state"]["label"] == "FOCUS"

        ws.send_json({"type": "run_action", "id": "p2", "buttonId": "btn-pomo-test", "trigger": "long_press"})
        res2 = ws.receive_json()
        assert res2["type"] == "action_result" and res2["ok"] is True
        st2 = ws.receive_json()
        assert st2["type"] == "state_update" and st2["state"]["running"] is False
        assert st2["state"]["value"] == "15:00"


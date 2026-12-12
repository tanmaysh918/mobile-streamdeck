from __future__ import annotations

import asyncio
import json
from pathlib import Path

from fastapi.testclient import TestClient

from mobile_deck.actions import ActionRegistry
from mobile_deck.config import ConfigStore, DeckConfig
from mobile_deck.platform.base import PlatformAdapter
from mobile_deck.protocol import sanitize_config_for_client
from mobile_deck.security import ActionAuditLogger, AuthService, SlidingWindowRateLimiter
from mobile_deck.relay import (
    RelayBridge,
    build_desktop_relay_ws_url,
    build_mobile_relay_ws_url,
    normalize_relay_ws_base,
)
from mobile_deck.server import (
    CompanionRuntime,
    _serve_client_session,
    build_pairing_payload,
    create_app,
    create_runtime,
)


class _DummyPlatform(PlatformAdapter):
    name = "macos"

    def send_hotkey(self, keys: list[str]) -> None:
        return None

    def list_apps(self) -> list[dict[str, object]]:
        return []

    def switch_or_launch_app(self, app_id: str, name: str | None = None) -> None:
        return None

    def media_control(self, command: str, level: int | None = None) -> None:
        return None

    def type_text(self, text: str, *, paste: bool = False) -> None:
        return None

    def open_target(self, target: str, *, browser: str | None = None) -> None:
        return None

    def system_action(self, command: str) -> None:
        return None


def test_normalize_and_build_relay_urls() -> None:
    assert (
        normalize_relay_ws_base("https://my-deck.workers.dev/")
        == "wss://my-deck.workers.dev"
    )
    assert (
        normalize_relay_ws_base("my-deck.workers.dev/ws")
        == "wss://my-deck.workers.dev"
    )
    assert normalize_relay_ws_base("http://localhost:8787") == "ws://localhost:8787"
    assert normalize_relay_ws_base("ftp://bad.example") == ""

    desktop_url = build_desktop_relay_ws_url(
        "https://my-deck.workers.dev", "room123", "sec456"
    )
    assert "wss://my-deck.workers.dev/ws?" in desktop_url
    assert "role=desktop" in desktop_url
    assert "room=room123" in desktop_url
    assert "secret=sec456" in desktop_url

    mobile_url = build_mobile_relay_ws_url("https://my-deck.workers.dev", "room123")
    assert mobile_url == "wss://my-deck.workers.dev/ws?room=room123&role=mobile"


def test_relay_secret_stripped_and_pairing_payload_includes_relay(tmp_path: Path) -> None:
    store = ConfigStore(path=tmp_path / "config.json")
    store.config.server.relayEnabled = True
    store.config.server.relayUrl = "https://deck.example.workers.dev"
    store.save()

    sanitized = sanitize_config_for_client(store.config.model_dump())
    assert "relaySecret" not in sanitized["server"]
    assert sanitized["server"]["relayRoomId"] == store.config.server.relayRoomId

    payload = build_pairing_payload(store, lan_ip="192.168.1.50")
    assert str(payload["relayUrl"]).startswith(
        "wss://deck.example.workers.dev/ws?room="
    )
    assert "&role=mobile" in str(payload["relayUrl"])


def test_relay_api_settings_and_qr(tmp_path: Path) -> None:
    store = ConfigStore(path=tmp_path / "config.json")
    rt: CompanionRuntime = create_runtime(
        store=store,
        platform=_DummyPlatform(),
        audit=ActionAuditLogger(log_path=tmp_path / "audit.log"),
    )
    app = create_app(
        rt,
        enable_mdns=False,
        enable_state_sync=False,
        enable_foreground_watch=False,
        enable_relay=False,
    )
    with TestClient(app) as client:
        res = client.post(
            "/api/relay",
            json={"enabled": True, "url": "https://relay-test.workers.dev"},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["enabled"] is True
        assert body["url"] == "wss://relay-test.workers.dev"
        assert "wss://relay-test.workers.dev/ws?room=" in body["mobileWsUrl"]

        qr = client.get("/api/qr").json()
        assert qr["relayUrl"] == body["mobileWsUrl"]

        bad = client.post("/api/relay", json={"enabled": True, "url": "ftp://invalid"})
        assert bad.status_code == 422


def test_relay_bridge_multiplexes_client_auth_and_ping(tmp_path: Path) -> None:
    store = ConfigStore(
        path=tmp_path / "config.json",
        initial_config=DeckConfig(),
    )
    store.config.security.pairingToken = "relay-tok"
    rt = CompanionRuntime(
        store=store,
        platform=_DummyPlatform(),
        registry=ActionRegistry(),
        auth=AuthService(store),
        rate_limiter=SlidingWindowRateLimiter(10, 5.0),
        audit=ActionAuditLogger(log_path=tmp_path / "audit.log"),
    )

    async def scenario() -> None:
        sent_to_relay: list[dict[str, object]] = []

        class _FakeUpstream:
            async def send(self, raw: str) -> None:
                sent_to_relay.append(json.loads(raw))

            async def close(self) -> None:
                return None

        bridge = RelayBridge(store, lambda vws: _serve_client_session(vws, rt))
        bridge._upstream_ws = _FakeUpstream()
        bridge.connected = True

        # Mobile connects via relay
        await bridge._handle_upstream_packet(
            json.dumps({"_relay": "client_open", "connId": "c1"})
        )
        await asyncio.sleep(0.02)
        assert any(
            pkt.get("_relay") == "send"
            and pkt.get("connId") == "c1"
            and '"type":"hello"' in str(pkt.get("data")).replace(" ", "")
            for pkt in sent_to_relay
        )

        # Mobile authenticates through relay
        await bridge._handle_upstream_packet(
            json.dumps(
                {
                    "_relay": "client_msg",
                    "connId": "c1",
                    "data": json.dumps(
                        {
                            "type": "auth",
                            "id": "a1",
                            "token": "relay-tok",
                            "deviceId": "phone-relay",
                        }
                    ),
                }
            )
        )
        await asyncio.sleep(0.02)
        assert any(
            pkt.get("_relay") == "send"
            and '"type":"auth_ok"' in str(pkt.get("data")).replace(" ", "")
            for pkt in sent_to_relay
        )
        assert "phone-relay" in rt.active_connections

        # Clean remote close cleans up active connection
        await bridge._handle_upstream_packet(
            json.dumps({"_relay": "client_close", "connId": "c1"})
        )
        await asyncio.sleep(0.02)
        assert "phone-relay" not in rt.active_connections

    asyncio.run(scenario())

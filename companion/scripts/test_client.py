#!/usr/bin/env python3
"""Milestone 1 WebSocket test client for the Mobile Stream Deck companion."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

import websockets


def load_local_token() -> str | None:
    """Read the pairing token from the default companion config if available."""
    if sys.platform == "darwin":
        cfg_path = Path.home() / "Library" / "Application Support" / "MobileDeck" / "config.json"
    elif sys.platform == "win32":
        import os

        cfg_path = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / "MobileDeck" / "config.json"
    else:
        cfg_path = Path.home() / ".config" / "mobile-deck" / "config.json"

    if not cfg_path.exists():
        return None
    data = json.loads(cfg_path.read_text(encoding="utf-8"))
    return data.get("security", {}).get("pairingToken")


async def recv_of_type(ws, expected_type: str) -> dict:
    """Read messages until the expected response type arrives (skipping async pushes)."""
    while True:
        msg = json.loads(await ws.recv())
        if msg.get("type") == expected_type:
            return msg
        print(f"<- ({msg.get('type')}):", json.dumps(msg))


async def run_test(host: str, port: int, token: str, button_id: str) -> int:
    uri = f"ws://{host}:{port}/ws"
    print(f"Connecting to {uri} ...")

    async with websockets.connect(uri) as ws:
        hello = await recv_of_type(ws, "hello")
        print("<- hello:", json.dumps(hello))

        auth_msg = {
            "type": "auth",
            "id": "auth-1",
            "token": token,
            "deviceId": "test-client-cli",
            "deviceName": "Milestone 1 Test Client",
        }
        await ws.send(json.dumps(auth_msg))
        auth_resp = json.loads(await ws.recv())
        print("<- auth response:", json.dumps(auth_resp))
        if auth_resp.get("type") != "auth_ok":
            print("Authentication failed!", file=sys.stderr)
            return 1

        await ws.send(json.dumps({"type": "ping", "id": "ping-1", "clientTime": 1}))
        pong = await recv_of_type(ws, "pong")
        print("<- pong:", json.dumps(pong))

        await ws.send(json.dumps({"type": "get_config", "id": "cfg-1"}))
        cfg_resp = await recv_of_type(ws, "config")
        profiles = cfg_resp.get("config", {}).get("profiles", [])
        print(f"<- config: {len(profiles)} profile(s) received")

        await ws.send(
            json.dumps(
                {
                    "type": "run_action",
                    "id": "act-1",
                    "buttonId": button_id,
                    "trigger": "tap",
                }
            )
        )
        act_resp = await recv_of_type(ws, "action_result")
        print("<- action_result:", json.dumps(act_resp))
        return 0 if act_resp.get("ok") else 2


def main() -> None:
    parser = argparse.ArgumentParser(description="Test client for Mobile Stream Deck companion")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8475)
    parser.add_argument("--token", default=None, help="Pairing token (auto-read from local config if omitted)")
    parser.add_argument("--button", default="btn-copy", help="Button ID to trigger")
    args = parser.parse_args()

    token = args.token or load_local_token()
    if not token:
        print("Error: --token is required (no local config.json found).", file=sys.stderr)
        sys.exit(1)

    code = asyncio.run(run_test(args.host, args.port, token, args.button))
    sys.exit(code)


if __name__ == "__main__":
    main()

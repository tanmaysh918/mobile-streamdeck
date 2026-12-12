"""Outbound WebSocket bridge to a hosted Cloudflare Workers relay."""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import socket
from typing import Any, Awaitable, Callable, Optional
from urllib.parse import urlencode, urlparse, urlunparse

from fastapi import WebSocketDisconnect

logger = logging.getLogger("mobile_deck.relay")

ClientHandler = Callable[["RelayClientWebSocket"], Awaitable[None]]


def normalize_relay_ws_base(raw_url: str) -> str:
    """Normalize a worker URL (https://, wss://, or bare domain) into base wss://.../ws-root."""
    raw = raw_url.strip()
    if not raw:
        return ""
    if "://" not in raw:
        raw = f"wss://{raw}"
    parsed = urlparse(raw)
    scheme = parsed.scheme.lower()
    if scheme == "https":
        scheme = "wss"
    elif scheme == "http":
        scheme = "ws"
    elif scheme not in {"ws", "wss"}:
        return ""

    if not parsed.netloc:
        return ""

    path = (parsed.path or "").rstrip("/")
    if path.endswith("/ws"):
        path = path[:-3]
    return urlunparse((scheme, parsed.netloc, path, "", "", ""))


def build_desktop_relay_ws_url(base_url: str, room_id: str, secret: str) -> str:
    """Construct the authenticated desktop WebSocket URL for a Cloudflare DeckRoom."""
    base = normalize_relay_ws_base(base_url)
    query = urlencode({"room": room_id, "role": "desktop", "secret": secret})
    return f"{base}/ws?{query}"


def build_mobile_relay_ws_url(base_url: str, room_id: str) -> str:
    """Construct the public room WebSocket URL embedded into pairing payloads for phones."""
    base = normalize_relay_ws_base(base_url)
    if not base or not room_id:
        return ""
    query = urlencode({"room": room_id, "role": "mobile"})
    return f"{base}/ws?{query}"


class RelayClientWebSocket:
    """WebSocket-compatible virtual adapter for a mobile phone connected via Cloudflare Relay."""

    def __init__(
        self,
        conn_id: str,
        send_envelope: Callable[[dict[str, Any]], Awaitable[None]],
    ) -> None:
        self.conn_id = conn_id
        self._send_envelope = send_envelope
        self._inbox: asyncio.Queue[Optional[str]] = asyncio.Queue()
        self._closed = False
        self._close_code = 1000
        self.client = None

    async def accept(self) -> None:
        return None

    async def send_text(self, data: str) -> None:
        if self._closed:
            raise WebSocketDisconnect(code=self._close_code)
        await self._send_envelope({"_relay": "send", "connId": self.conn_id, "data": data})

    async def receive_text(self) -> str:
        item = await self._inbox.get()
        if item is None:
            raise WebSocketDisconnect(code=self._close_code)
        return item

    def push_incoming(self, data: str) -> None:
        if not self._closed:
            self._inbox.put_nowait(data)

    def mark_remote_closed(self, code: int = 1000) -> None:
        if not self._closed:
            self._closed = True
            self._close_code = code
            self._inbox.put_nowait(None)

    async def close(self, code: int = 1000, reason: Optional[str] = None) -> None:
        was_closed = self._closed
        self.mark_remote_closed(code=code)
        if not was_closed:
            with contextlib.suppress(Exception):
                await self._send_envelope(
                    {
                        "_relay": "close_client",
                        "connId": self.conn_id,
                        "code": code,
                        "reason": reason or "",
                    }
                )


class RelayBridge:
    """Maintains an outbound persistent WebSocket to the configured Cloudflare Worker relay."""

    def __init__(self, store: Any, client_handler: ClientHandler) -> None:
        self.store = store
        self.client_handler = client_handler
        self.connected = False
        self.last_error: Optional[str] = None
        self._upstream_ws: Any = None
        self._send_lock = asyncio.Lock()
        self._wake_event = asyncio.Event()
        self._stop_requested = False
        self._task: Optional[asyncio.Task[None]] = None
        self._clients: dict[str, tuple[RelayClientWebSocket, asyncio.Task[None]]] = {}

    def status_dict(self) -> dict[str, object]:
        srv = self.store.config.server
        return {
            "enabled": bool(srv.relayEnabled),
            "url": srv.relayUrl,
            "roomId": srv.relayRoomId,
            "connected": self.connected,
            "error": self.last_error,
            "mobileWsUrl": build_mobile_relay_ws_url(srv.relayUrl, srv.relayRoomId)
            if srv.relayEnabled and srv.relayUrl
            else "",
        }

    def start(self) -> None:
        if self._task is None or self._task.done():
            self._stop_requested = False
            self._task = asyncio.create_task(self._run_loop())

    async def stop(self) -> None:
        self._stop_requested = True
        self._wake_event.set()
        if self._upstream_ws is not None:
            with contextlib.suppress(Exception):
                await self._upstream_ws.close()
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None
        await self._close_all_clients()

    def trigger_reconnect(self) -> None:
        """Apply updated relay settings immediately by bouncing any active upstream socket."""
        self._wake_event.set()
        if self._upstream_ws is not None:
            asyncio.create_task(self._close_upstream())

    async def _close_upstream(self) -> None:
        ws = self._upstream_ws
        if ws is not None:
            with contextlib.suppress(Exception):
                await ws.close()

    async def _send_envelope(self, payload: dict[str, Any]) -> None:
        ws = self._upstream_ws
        if ws is None:
            raise ConnectionError("Relay upstream is not connected")
        raw = json.dumps(payload)
        async with self._send_lock:
            await ws.send(raw)

    async def _close_all_clients(self) -> None:
        items = list(self._clients.items())
        self._clients.clear()
        for _conn_id, (vws, task) in items:
            vws.mark_remote_closed(code=1012)
            task.cancel()
        for _conn_id, (_vws, task) in items:
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await task

    async def _run_loop(self) -> None:
        try:
            from websockets.asyncio.client import connect as ws_connect
        except ImportError:  # pragma: no cover
            import websockets

            ws_connect = websockets.connect  # type: ignore[assignment]

        attempt = 0
        while not self._stop_requested:
            self._wake_event.clear()
            srv = self.store.config.server
            base = normalize_relay_ws_base(srv.relayUrl)

            if not srv.relayEnabled or not base or not srv.relayRoomId or not srv.relaySecret:
                self.connected = False
                if not srv.relayEnabled:
                    self.last_error = None
                await self._wake_event.wait()
                attempt = 0
                continue

            ws_url = build_desktop_relay_ws_url(base, srv.relayRoomId, srv.relaySecret)
            try:
                async with ws_connect(
                    ws_url,
                    ping_interval=15,
                    ping_timeout=8,
                    max_size=16 * 1024 * 1024,
                ) as ws:
                    with contextlib.suppress(Exception):
                        sock = ws.transport.get_extra_info("socket") if ws.transport else None
                        if sock is not None:
                            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                    self._upstream_ws = ws
                    self.connected = True
                    self.last_error = None
                    attempt = 0
                    logger.info("Connected to Cloudflare relay room %s", srv.relayRoomId)

                    keepalive = asyncio.create_task(self._keepalive_loop(ws))
                    try:
                        async for raw in ws:
                            await self._handle_upstream_packet(raw)
                    finally:
                        keepalive.cancel()
                        with contextlib.suppress(asyncio.CancelledError):
                            await keepalive
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self.last_error = str(exc)
                logger.warning("Cloudflare relay disconnected: %s", exc)
            finally:
                self._upstream_ws = None
                self.connected = False
                await self._close_all_clients()

            if self._stop_requested:
                break

            delay = min(1.0 * (2**attempt), 20.0)
            attempt += 1
            with contextlib.suppress(asyncio.TimeoutError):
                await asyncio.wait_for(self._wake_event.wait(), timeout=delay)

    async def _keepalive_loop(self, ws: Any) -> None:
        while True:
            await asyncio.sleep(15)
            try:
                async with self._send_lock:
                    await ws.send('{"_relay":"ping"}')
            except Exception:
                return

    async def _handle_upstream_packet(self, raw: Any) -> None:
        text = raw.decode("utf-8", errors="ignore") if isinstance(raw, bytes) else str(raw)
        try:
            pkt = json.loads(text)
        except ValueError:
            return
        if not isinstance(pkt, dict):
            return

        kind = pkt.get("_relay")
        if kind == "pong":
            return

        conn_id = str(pkt.get("connId") or "")
        if not conn_id:
            return

        if kind == "client_open":
            if conn_id in self._clients:
                old_ws, old_task = self._clients.pop(conn_id)
                old_ws.mark_remote_closed()
                old_task.cancel()
            vws = RelayClientWebSocket(conn_id, self._send_envelope)
            task = asyncio.create_task(self._run_client_session(conn_id, vws))
            self._clients[conn_id] = (vws, task)
        elif kind == "client_msg":
            entry = self._clients.get(conn_id)
            data = pkt.get("data")
            if entry and isinstance(data, str):
                entry[0].push_incoming(data)
        elif kind == "client_close":
            entry = self._clients.pop(conn_id, None)
            if entry:
                entry[0].mark_remote_closed(code=1000)

    async def _run_client_session(self, conn_id: str, vws: RelayClientWebSocket) -> None:
        try:
            await self.client_handler(vws)
        finally:
            self._clients.pop(conn_id, None)

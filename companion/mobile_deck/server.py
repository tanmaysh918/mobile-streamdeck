"""FastAPI + WebSocket companion server for Mobile Stream Deck."""

from __future__ import annotations

import asyncio
import html
import io
import ipaddress
import json
import logging
import secrets
import socket
import weakref
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Optional

from fastapi import Body, FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, Response
from pydantic import ValidationError

from . import __version__
from .actions import ActionContext, ActionRegistry, default_registry
from .autostart import is_autostart_enabled, set_autostart
from .config import ActionSpec, ButtonConfig, ConfigStore, DeckConfig, migrate_config_dict
from .discovery import MdnsAdvertiser
from .icons import (
    extract_domain_from_url,
    get_app_icon_data_uri,
    get_favicon_data_uri,
    resolve_app_icons_for_config,
)
from .live_info import invalidate_audio_hud_cache, read_live_metric
from .templates import get_starter_templates, get_widget_library
from .web_ui import WEB_CONFIG_HTML
from .platform import PlatformAdapter, create_platform_adapter
from .relay import RelayBridge, build_mobile_relay_ws_url, normalize_relay_ws_base
from .protocol import (
    PROTOCOL_VERSION,
    ActionResultMessage,
    AppsMessage,
    AuthFailMessage,
    AuthMessage,
    AuthOkMessage,
    ConfigMessage,
    ErrorMessage,
    ForegroundAppMessage,
    GetConfigMessage,
    HelloMessage,
    ListAppsMessage,
    PingMessage,
    PongMessage,
    RunActionMessage,
    StateUpdateMessage,
    UpdateConfigMessage,
    parse_client_message,
    sanitize_config_for_client,
)
from .security import ActionAuditLogger, AuthService, SlidingWindowRateLimiter

logger = logging.getLogger("mobile_deck.server")


def detect_lan_ip() -> str:
    """Best-effort detection of this host's primary LAN IPv4 address."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("10.255.255.255", 1))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


def is_lan_client(host: Optional[str]) -> bool:
    """Allow loopback, RFC1918 private, and link-local addresses only."""
    if not host:
        return False
    if host in {"testclient", "localhost"}:
        return True
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        return False
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped:
        addr = addr.ipv4_mapped
    return addr.is_loopback or addr.is_private or addr.is_link_local


def is_loopback_client(host: Optional[str]) -> bool:
    """Allow local desktop loopback only (for /config and admin REST APIs)."""
    if not host:
        return False
    if host in {"testclient", "localhost"}:
        return True
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        return False
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped:
        addr = addr.ipv4_mapped
    return addr.is_loopback


@dataclass
class CompanionRuntime:
    """Shared runtime dependencies injected into the FastAPI app."""

    store: ConfigStore
    platform: PlatformAdapter
    registry: ActionRegistry
    auth: AuthService
    rate_limiter: SlidingWindowRateLimiter
    audit: ActionAuditLogger
    auth_timeout_seconds: float = 10.0
    state_poll_interval_seconds: float = 2.0
    foreground_poll_interval_seconds: float = 1.5
    active_connections: dict[str, WebSocket] = field(default_factory=dict)
    toggle_states: dict[str, bool] = field(default_factory=dict)
    live_states: dict[str, dict[str, object]] = field(default_factory=dict)
    last_foreground_app: Optional[dict[str, str]] = None
    last_running_app_ids: Optional[set[str]] = None
    relay_bridge: Optional[RelayBridge] = None


def create_runtime(
    store: Optional[ConfigStore] = None,
    platform: Optional[PlatformAdapter] = None,
    registry: Optional[ActionRegistry] = None,
    audit: Optional[ActionAuditLogger] = None,
) -> CompanionRuntime:
    """Build a CompanionRuntime from defaults or injected test doubles."""
    cfg_store = store or ConfigStore()
    sec = cfg_store.config.security
    return CompanionRuntime(
        store=cfg_store,
        platform=platform or create_platform_adapter(),
        registry=registry or default_registry,
        auth=AuthService(cfg_store),
        rate_limiter=SlidingWindowRateLimiter(
            max_requests=sec.maxActionsPerWindow,
            window_seconds=sec.rateWindowSeconds,
        ),
        audit=audit or ActionAuditLogger(),
    )


def build_pairing_payload(
    store: ConfigStore,
    lan_ip: Optional[str] = None,
    cert_fingerprint: Optional[str] = None,
) -> dict[str, object]:
    """Build the QR pairing JSON payload for the mobile app."""
    srv = store.config.server
    payload: dict[str, object] = {
        "host": lan_ip or detect_lan_ip(),
        "port": srv.port,
        "token": store.config.security.pairingToken,
        "serverName": srv.serverName,
    }
    if srv.tlsEnabled:
        payload["tls"] = True
        if cert_fingerprint:
            payload["certFingerprint"] = cert_fingerprint
    if srv.relayEnabled and srv.relayUrl:
        relay_ws = build_mobile_relay_ws_url(srv.relayUrl, srv.relayRoomId)
        if relay_ws:
            payload["relayUrl"] = relay_ws
    return payload


def render_pairing_qr_svg(payload_json: str) -> str:
    """Render an SVG QR code for the pairing payload using pure-Python qrcode."""
    try:
        import qrcode
        import qrcode.image.svg

        qr = qrcode.QRCode(border=2, box_size=8)
        qr.add_data(payload_json)
        qr.make(fit=True)
        img = qr.make_image(image_factory=qrcode.image.svg.SvgPathImage)
        buf = io.BytesIO()
        img.save(buf)
        return buf.getvalue().decode("utf-8")
    except Exception as exc:
        return f"<p>QR generator unavailable ({html.escape(str(exc))}). Install <code>qrcode</code>.</p>"


async def resolve_toggle_state(
    rt: CompanionRuntime,
    button: ButtonConfig,
    *,
    prefer_cached: bool = False,
) -> bool:
    """Resolve current ON/OFF state from OS stateSource or local runtime tracking."""
    if button.toggle is None:
        return False
    if prefer_cached and button.id in rt.toggle_states:
        return rt.toggle_states[button.id]
    source = button.toggle.stateSource
    if source != "local":
        os_val = await asyncio.to_thread(rt.platform.get_state, source)
        if os_val is not None:
            rt.toggle_states[button.id] = os_val
            return os_val
    return rt.toggle_states.get(button.id, False)


async def broadcast_model(rt: CompanionRuntime, model: object) -> None:
    """Broadcast a Pydantic message to every currently authenticated client."""
    dead_ids: list[str] = []
    for dev_id, ws in list(rt.active_connections.items()):
        try:
            await _send_model(ws, model)
        except Exception:
            dead_ids.append(dev_id)
    for dev_id in dead_ids:
        rt.active_connections.pop(dev_id, None)


async def broadcast_state_update(rt: CompanionRuntime, button_id: str, active: bool) -> None:
    """Push a StateUpdateMessage to every currently authenticated client."""
    await broadcast_model(rt, StateUpdateMessage(buttonId=button_id, state={"active": active}))


async def sync_foreground_app_once(rt: CompanionRuntime) -> None:
    """Poll the foreground app and broadcast ForegroundAppMessage on change."""
    fg = await asyncio.to_thread(rt.platform.get_foreground_app)
    if fg is None:
        return
    if rt.last_foreground_app != fg:
        rt.last_foreground_app = fg
        if rt.active_connections:
            await broadcast_model(
                rt,
                ForegroundAppMessage(appId=fg["appId"], title=fg["title"]),
            )


async def _foreground_app_loop(rt: CompanionRuntime) -> None:
    while True:
        await asyncio.sleep(rt.foreground_poll_interval_seconds)
        if rt.active_connections:
            try:
                await sync_foreground_app_once(rt)
            except Exception as exc:
                logger.debug("Foreground app poll error: %s", exc)


def _enrich_apps_with_icons(
    apps: list[dict[str, object]],
    *,
    cache_dir: Optional[object] = None,
    max_extract: int = 250,
) -> list[dict[str, object]]:
    from pathlib import Path

    resolved_cache = cache_dir if isinstance(cache_dir, Path) else None
    enriched: list[dict[str, object]] = []
    for idx, app in enumerate(apps):
        item = dict(app)
        app_id = str(item.get("appId") or "")
        name = str(item.get("name") or "")
        if idx < max_extract or bool(item.get("running")):
            uri = get_app_icon_data_uri(app_id, name, cache_dir=resolved_cache)
            if uri:
                item["iconDataUri"] = uri
        enriched.append(item)
    return enriched


def _collect_running_app_ids(platform: PlatformAdapter) -> set[str]:
    fast = platform.get_running_app_ids()
    if fast is not None:
        return {str(x).strip().lower() for x in fast if x}
    try:
        apps = platform.list_apps()
    except Exception:
        return set()
    ids: set[str] = set()
    for a in apps:
        if a.get("running"):
            aid = str(a.get("appId") or "").strip().lower()
            aname = str(a.get("name") or "").strip().lower()
            if aid:
                ids.add(aid)
            if aname:
                ids.add(aname)
    return ids


def _is_switch_app_running(button: ButtonConfig, running_ids: set[str]) -> bool:
    aid = str(button.action.params.get("appId") or "").strip().lower()
    aname = str(button.action.params.get("name") or "").strip().lower()
    return (bool(aid) and aid in running_ids) or (bool(aname) and aname in running_ids)


def apply_client_config_update(rt: CompanionRuntime, raw_config: dict[str, object]) -> DeckConfig:
    """Validate and persist a client config update while preserving companion security settings."""
    candidate = dict(raw_config)
    candidate["security"] = rt.store.config.security.model_dump()
    cur_srv = rt.store.config.server.model_dump()
    incoming_srv = candidate.get("server")
    if isinstance(incoming_srv, dict):
        merged_srv = dict(cur_srv)
        merged_srv.update(incoming_srv)
        merged_srv["relaySecret"] = cur_srv.get("relaySecret", secrets.token_urlsafe(24))
        candidate["server"] = merged_srv
    else:
        candidate["server"] = cur_srv
    candidate["schemaVersion"] = rt.store.config.schemaVersion
    validated = DeckConfig.model_validate(candidate)
    rt.store.save(validated)
    return validated


async def sync_toggle_states_once(rt: CompanionRuntime) -> None:
    """Poll OS state sources, live-info metrics, and running app status, broadcasting any changes."""
    running_ids = await asyncio.to_thread(_collect_running_app_ids, rt.platform)
    rt.last_running_app_ids = set(running_ids)

    for button in rt.store.config.iter_buttons():
        if button.action.type == "switch_app":
            is_running = _is_switch_app_running(button, running_ids)
            run_state: dict[str, object] = {"running": is_running}
            if rt.live_states.get(button.id) != run_state:
                rt.live_states[button.id] = run_state
                if rt.active_connections:
                    await broadcast_model(
                        rt, StateUpdateMessage(buttonId=button.id, state=run_state)
                    )

        if button.toggle is not None and button.toggle.stateSource != "local":
            os_val = await asyncio.to_thread(rt.platform.get_state, button.toggle.stateSource)
            if os_val is not None:
                prev = rt.toggle_states.get(button.id)
                if prev != os_val:
                    rt.toggle_states[button.id] = os_val
                    if rt.active_connections:
                        await broadcast_state_update(rt, button.id, os_val)

        if button.action.type == "live_info":
            metric = str(button.action.params.get("metric", "clock"))
            data = await asyncio.to_thread(
                read_live_metric,
                metric,
                button_id=button.id,
                params=button.action.params,
            )
            if rt.live_states.get(button.id) != data:
                rt.live_states[button.id] = data
                if rt.active_connections:
                    await broadcast_model(
                        rt, StateUpdateMessage(buttonId=button.id, state=data)
                    )

        if button.action.type == "media" and button.action.params.get("command") == "set_volume":
            aud = await asyncio.to_thread(read_live_metric, "audio_hud")
            vol_state = {"level": aud.get("volume", 50), "muted": aud.get("muted", False)}
            if rt.live_states.get(button.id) != vol_state:
                rt.live_states[button.id] = vol_state
                if rt.active_connections:
                    await broadcast_model(
                        rt, StateUpdateMessage(buttonId=button.id, state=vol_state)
                    )


async def _state_sync_loop(rt: CompanionRuntime) -> None:
    while True:
        await asyncio.sleep(rt.state_poll_interval_seconds)
        if rt.active_connections:
            try:
                await sync_toggle_states_once(rt)
            except Exception as exc:
                logger.debug("State sync poll error: %s", exc)


def create_app(
    runtime: Optional[CompanionRuntime] = None,
    *,
    enable_mdns: bool = True,
    enable_state_sync: bool = True,
    enable_foreground_watch: bool = True,
    enable_relay: bool = True,
) -> FastAPI:
    """Create the FastAPI application with health, QR pairing, and WebSocket endpoints."""
    rt = runtime or create_runtime()
    if rt.relay_bridge is None:
        rt.relay_bridge = RelayBridge(rt.store, lambda vws: _serve_client_session(vws, rt))

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        advertiser: Optional[MdnsAdvertiser] = None
        sync_task: Optional[asyncio.Task[None]] = None
        fg_task: Optional[asyncio.Task[None]] = None
        if enable_mdns:
            advertiser = MdnsAdvertiser(
                server_name=rt.store.config.server.serverName,
                host=detect_lan_ip(),
                port=rt.store.config.server.port,
                version=__version__,
            )
            advertiser.start()
        if enable_state_sync:
            sync_task = asyncio.create_task(_state_sync_loop(rt))
        if enable_foreground_watch:
            fg_task = asyncio.create_task(_foreground_app_loop(rt))
        if enable_relay and rt.relay_bridge is not None:
            rt.relay_bridge.start()
        try:
            yield
        finally:
            if rt.relay_bridge is not None:
                await rt.relay_bridge.stop()
            for task in (sync_task, fg_task):
                if task is not None:
                    task.cancel()
                    try:
                        await task
                    except asyncio.CancelledError:
                        pass
            if advertiser is not None:
                advertiser.stop()

    app = FastAPI(title="Mobile Stream Deck Companion", version=__version__, lifespan=lifespan)
    app.state.runtime = rt

    @app.get("/health")
    async def health() -> dict[str, object]:
        return {
            "status": "ok",
            "version": __version__,
            "platform": rt.platform.name,
            "actions": rt.registry.registered_types(),
            "connectedClients": len(rt.active_connections),
        }

    def _require_loopback(request: Request) -> None:
        client_host = request.client.host if request.client else None
        if not is_loopback_client(client_host):
            raise HTTPException(status_code=403, detail="Localhost access only")

    @app.get("/config", response_class=HTMLResponse)
    async def config_ui(request: Request) -> HTMLResponse:
        _require_loopback(request)
        return HTMLResponse(content=WEB_CONFIG_HTML)

    @app.get("/api/config")
    async def api_get_config(request: Request) -> dict[str, object]:
        _require_loopback(request)
        icon_cache = rt.store.path.parent / "icons"
        app_icons = await asyncio.to_thread(
            resolve_app_icons_for_config, rt.store.config, cache_dir=icon_cache
        )
        running_ids = await asyncio.to_thread(_collect_running_app_ids, rt.platform)
        return {
            "config": sanitize_config_for_client(rt.store.config.model_dump()),
            "appIcons": app_icons,
            "runningAppIds": sorted(running_ids),
            "connectedClients": len(rt.active_connections),
        }

    @app.put("/api/config")
    async def api_update_config(
        request: Request, payload: dict[str, object] = Body(...)
    ) -> dict[str, object]:
        _require_loopback(request)
        try:
            updated = apply_client_config_update(rt, payload)
        except (ValidationError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        sanitized = sanitize_config_for_client(updated.model_dump())
        icon_cache = rt.store.path.parent / "icons"
        app_icons = await asyncio.to_thread(
            resolve_app_icons_for_config, updated, cache_dir=icon_cache
        )
        running_ids = await asyncio.to_thread(_collect_running_app_ids, rt.platform)
        rt.last_running_app_ids = set(running_ids)
        await broadcast_model(
            rt, ConfigMessage(config=sanitized, appIcons=app_icons, runningAppIds=sorted(running_ids))
        )
        return {
            "config": sanitized,
            "appIcons": app_icons,
            "runningAppIds": sorted(running_ids),
            "connectedClients": len(rt.active_connections),
        }

    @app.get("/api/config/export")
    async def api_export_config(request: Request) -> Response:
        _require_loopback(request)
        sanitized = sanitize_config_for_client(rt.store.config.model_dump())
        return Response(
            content=json.dumps(sanitized, indent=2),
            media_type="application/json",
            headers={"Content-Disposition": 'attachment; filename="mobile-deck-config.json"'},
        )

    @app.post("/api/config/import")
    async def api_import_config(
        request: Request, payload: dict[str, object] = Body(...)
    ) -> dict[str, object]:
        _require_loopback(request)
        try:
            migrated = migrate_config_dict(dict(payload))
            updated = apply_client_config_update(rt, migrated)
        except (ValidationError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        sanitized = sanitize_config_for_client(updated.model_dump())
        icon_cache = rt.store.path.parent / "icons"
        app_icons = await asyncio.to_thread(
            resolve_app_icons_for_config, updated, cache_dir=icon_cache
        )
        running_ids = await asyncio.to_thread(_collect_running_app_ids, rt.platform)
        rt.last_running_app_ids = set(running_ids)
        await broadcast_model(
            rt, ConfigMessage(config=sanitized, appIcons=app_icons, runningAppIds=sorted(running_ids))
        )
        return {
            "config": sanitized,
            "appIcons": app_icons,
            "runningAppIds": sorted(running_ids),
            "connectedClients": len(rt.active_connections),
        }

    @app.get("/api/apps")
    async def api_list_apps(
        request: Request,
        lite: int = 0,
        offset: int = 0,
        limit: int = 0,
    ) -> dict[str, object]:
        _require_loopback(request)
        apps = await asyncio.to_thread(rt.platform.list_apps)
        total = len(apps)
        if lite:
            return {"apps": apps, "total": total, "connectedClients": len(rt.active_connections)}
        sliced = apps[offset : offset + limit] if limit > 0 else apps[offset:]
        enriched = await asyncio.to_thread(
            _enrich_apps_with_icons, sliced, cache_dir=rt.store.path.parent / "icons"
        )
        return {
            "apps": enriched,
            "total": total,
            "offset": offset,
            "connectedClients": len(rt.active_connections),
        }

    @app.get("/api/templates")
    async def api_list_templates(request: Request) -> dict[str, object]:
        _require_loopback(request)
        apps = await asyncio.to_thread(rt.platform.list_apps)
        templates = get_starter_templates(rt.platform.name, apps)
        widgets = get_widget_library(rt.platform.name)
        return {"templates": templates, "widgets": widgets}

    @app.get("/api/favicon")
    async def api_fetch_favicon(request: Request, url: str = "") -> dict[str, object]:
        _require_loopback(request)
        domain = extract_domain_from_url(url)
        if not domain:
            return {"ok": False, "domain": None, "iconDataUri": None}
        uri = await asyncio.to_thread(
            get_favicon_data_uri, url, cache_dir=rt.store.path.parent / "icons"
        )
        return {"ok": bool(uri), "domain": domain, "iconDataUri": uri}

    @app.get("/api/autostart")
    async def api_get_autostart(request: Request) -> dict[str, bool]:
        _require_loopback(request)
        return {"enabled": is_autostart_enabled()}

    @app.post("/api/autostart")
    async def api_set_autostart(
        request: Request, payload: dict[str, object] = Body(...)
    ) -> dict[str, bool]:
        _require_loopback(request)
        enabled = bool(payload.get("enabled", False))
        actual = set_autostart(enabled)
        rt.store.config.server.autostart = actual
        rt.store.save()
        return {"enabled": actual}

    @app.get("/api/relay")
    async def api_get_relay(request: Request) -> dict[str, object]:
        _require_loopback(request)
        assert rt.relay_bridge is not None
        return rt.relay_bridge.status_dict()

    @app.post("/api/relay")
    async def api_set_relay(
        request: Request, payload: dict[str, object] = Body(...)
    ) -> dict[str, object]:
        _require_loopback(request)
        srv = rt.store.config.server
        if "url" in payload:
            raw_url = str(payload.get("url") or "").strip()
            if raw_url:
                normalized = normalize_relay_ws_base(raw_url)
                if not normalized:
                    raise HTTPException(
                        status_code=422,
                        detail="Invalid Cloudflare Worker relay URL (use https://... or wss://...)",
                    )
                srv.relayUrl = normalized
            else:
                srv.relayUrl = ""
        if "enabled" in payload:
            srv.relayEnabled = bool(payload["enabled"])
        if payload.get("regenerateRoom"):
            srv.relayRoomId = secrets.token_urlsafe(12)
            srv.relaySecret = secrets.token_urlsafe(24)
        else:
            if not srv.relayRoomId:
                srv.relayRoomId = secrets.token_urlsafe(12)
            if not srv.relaySecret:
                srv.relaySecret = secrets.token_urlsafe(24)

        rt.store.save()
        if rt.relay_bridge is not None:
            rt.relay_bridge.trigger_reconnect()
            return rt.relay_bridge.status_dict()
        return {}

    @app.post("/api/devices/{device_id}/revoke")
    async def api_revoke_device(request: Request, device_id: str) -> dict[str, object]:
        _require_loopback(request)
        revoked = rt.auth.revoke_device(device_id)
        if not revoked:
            raise HTTPException(status_code=404, detail="Device not found")
        ws = rt.active_connections.pop(device_id, None)
        if ws is not None:
            try:
                await ws.close(code=4001, reason="Device revoked")
            except Exception:
                pass
        return {"ok": True, "deviceId": device_id}

    @app.get("/api/qr")
    async def api_qr_payload(request: Request) -> dict[str, object]:
        _require_loopback(request)
        payload = build_pairing_payload(rt.store)
        payload_json = json.dumps(payload)
        svg = render_pairing_qr_svg(payload_json)
        ws_scheme = "wss" if rt.store.config.server.tlsEnabled else "ws"
        ws_addr = f"{ws_scheme}://{payload['host']}:{payload['port']}/ws"
        return {
            "svg": svg,
            "wsUrl": ws_addr,
            "relayUrl": payload.get("relayUrl", ""),
            "token": rt.store.config.security.pairingToken,
            "payload": payload,
        }

    @app.get("/qr", response_class=HTMLResponse)
    async def qr_page(request: Request) -> HTMLResponse:
        client_host = request.client.host if request.client else None
        if not is_lan_client(client_host):
            raise HTTPException(status_code=403, detail="LAN connections only")
        payload = build_pairing_payload(rt.store)
        payload_json = json.dumps(payload)
        svg = render_pairing_qr_svg(payload_json)
        ws_scheme = "wss" if rt.store.config.server.tlsEnabled else "ws"
        ws_addr = f"{ws_scheme}://{payload['host']}:{payload['port']}/ws"
        body = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Mobile Stream Deck — Pair Device</title>
  <style>
    :root {{ --ink:#08090b; --panel:#111317; --raised:#171a1f; --line:#23262d; --fg:#eceef2; --muted:#8f95a1; --dim:#5c626d; --live:#34d27b; }}
    * {{ box-sizing: border-box; }}
    body {{ margin:0; min-height:100vh; font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
           background:#0c1117; color:var(--fg); display:flex; align-items:center; justify-content:center; padding:24px; }}
    .back {{ position:fixed; left:20px; top:20px; display:inline-flex; align-items:center; gap:8px; height:36px;
             padding:0 12px; border-radius:8px; border:1px solid var(--line); background:var(--panel);
             color:var(--muted); text-decoration:none; font-size:13px; font-weight:500; }}
    .back:hover {{ color:var(--fg); }}
    .card {{ width:100%; max-width:440px; border-radius:28px; border:1px solid rgba(255,255,255,0.06);
             background:var(--panel); padding:28px; box-shadow:0 30px 80px -20px rgba(0,0,0,0.9), inset 0 1px 0 rgba(255,255,255,0.05); }}
    h2 {{ margin:0; text-align:center; font-size:15px; font-weight:600; line-height:1.4; }}
    .sub {{ margin:6px 0 0; text-align:center; font-size:12px; color:var(--muted); }}
    .qr {{ margin:24px auto 0; max-width:290px; aspect-ratio:1/1; background:#fff; border-radius:16px; padding:18px; display:flex; align-items:center; justify-content:center; }}
    .qr svg {{ width:100%; height:100%; }}
    dl {{ margin:24px 0 0; border-radius:16px; border:1px solid var(--line); background:var(--raised); overflow:hidden; }}
    .row {{ display:flex; align-items:center; gap:12px; padding:10px 14px; border-bottom:1px solid var(--line); }}
    .row:last-child {{ border-bottom:none; }}
    dt {{ width:106px; flex-shrink:0; font-size:12px; color:var(--muted); }}
    dd {{ margin:0; flex:1; min-width:0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;
          font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size:13px; font-weight:500; }}
    .cp {{ background:none; border:none; color:var(--dim); cursor:pointer; font-size:12px; padding:4px 6px; border-radius:6px; }}
    .cp:hover {{ color:var(--fg); }}
    .cp.ok {{ color:var(--live); }}
  </style>
</head>
<body>
  <a class="back" href="/config">← Config</a>
  <div class="card">
    <h2>Scan this QR code in the Mobile Stream Deck app on your phone</h2>
    <p class="sub">Pair → Scan QR Code. Your phone must be on the same Wi-Fi.</p>
    <div class="qr">{svg}</div>
    <dl>
      <div class="row">
        <dt>Server name</dt>
        <dd id="v-srv">{html.escape(str(payload["serverName"]))}</dd>
        <button class="cp" onclick="copyText('v-srv', this)">Copy</button>
      </div>
      <div class="row">
        <dt>LAN WebSocket</dt>
        <dd id="v-ws">{html.escape(ws_addr)}</dd>
        <button class="cp" onclick="copyText('v-ws', this)">Copy</button>
      </div>
      <div class="row">
        <dt>Pairing token</dt>
        <dd id="v-tok">{html.escape(str(payload["token"]))}</dd>
        <button class="cp" onclick="copyText('v-tok', this)">Copy</button>
      </div>
    </dl>
  </div>
  <script>
    function copyText(id, btn) {{
      const txt = document.getElementById(id).textContent;
      navigator.clipboard.writeText(txt).then(() => {{
        btn.textContent = 'Copied'; btn.classList.add('ok');
        setTimeout(() => {{ btn.textContent = 'Copy'; btn.classList.remove('ok'); }}, 1200);
      }});
    }}
  </script>
</body>
</html>"""
        return HTMLResponse(content=body)

    @app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket) -> None:
        client_host = websocket.client.host if websocket.client else None
        if not is_lan_client(client_host):
            await websocket.close(code=4003, reason="LAN connections only")
            return
        await _serve_client_session(websocket, rt)

    return app


async def _serve_client_session(websocket: object, rt: CompanionRuntime) -> None:
    """Run hello -> auth -> message loop for a LAN WebSocket or Cloudflare Relay client."""
    await websocket.accept()  # type: ignore[attr-defined]
    await _send_model(
        websocket,  # type: ignore[arg-type]
        HelloMessage(
            protocolVersion=PROTOCOL_VERSION,
            serverName=rt.store.config.server.serverName,
            platform=rt.platform.name,
            requiresAuth=True,
        ),
    )

    device_id = await _authenticate_connection(websocket, rt)  # type: ignore[arg-type]
    if device_id is None:
        return

    rt.active_connections[device_id] = websocket  # type: ignore[assignment]
    transport = "relay" if getattr(websocket, "conn_id", None) else "lan"
    logger.info("Device %s authenticated via %s", device_id, transport)
    try:
        await _handle_authenticated_loop(websocket, rt, device_id)  # type: ignore[arg-type]
    except WebSocketDisconnect:
        logger.info("Device %s disconnected (%s)", device_id, transport)
    finally:
        if rt.active_connections.get(device_id) is websocket:
            rt.active_connections.pop(device_id, None)


_WS_SEND_LOCKS: weakref.WeakKeyDictionary[object, asyncio.Lock] = weakref.WeakKeyDictionary()


async def _send_model(websocket: WebSocket, model: object) -> None:
    lock = _WS_SEND_LOCKS.get(websocket)
    if lock is None:
        lock = asyncio.Lock()
        try:
            _WS_SEND_LOCKS[websocket] = lock
        except TypeError:
            await websocket.send_text(model.model_dump_json())  # type: ignore[attr-defined]
            return
    async with lock:
        await websocket.send_text(model.model_dump_json())  # type: ignore[attr-defined]


async def _authenticate_connection(
    websocket: WebSocket, rt: CompanionRuntime
) -> Optional[str]:
    """Require an AuthMessage within auth_timeout_seconds before any other command."""
    try:
        raw_text = await asyncio.wait_for(
            websocket.receive_text(),
            timeout=rt.auth_timeout_seconds,
        )
    except asyncio.TimeoutError:
        await _send_model(websocket, AuthFailMessage(reason="Authentication timed out"))
        await websocket.close(code=4001, reason="Authentication timed out")
        return None
    except WebSocketDisconnect:
        return None

    try:
        msg = parse_client_message(raw_text)
    except (ValidationError, ValueError) as exc:
        await _send_model(websocket, AuthFailMessage(reason=f"Invalid auth frame: {exc}"))
        await websocket.close(code=4001, reason="Invalid auth frame")
        return None

    if not isinstance(msg, AuthMessage):
        await _send_model(
            websocket,
            AuthFailMessage(id=msg.id, reason="First message must be auth"),
        )
        await websocket.close(code=4001, reason="Authentication required")
        return None

    ok, reason = rt.auth.authenticate(msg.token, msg.deviceId, msg.deviceName)
    if not ok:
        await _send_model(websocket, AuthFailMessage(id=msg.id, reason=reason))
        await websocket.close(code=4001, reason=reason)
        return None

    await _send_model(
        websocket,
        AuthOkMessage(
            id=msg.id,
            deviceId=msg.deviceId,
            serverVersion=__version__,
        ),
    )
    return msg.deviceId


async def _handle_authenticated_loop(
    websocket: WebSocket, rt: CompanionRuntime, device_id: str
) -> None:
    """Process authenticated messages until disconnect."""
    action_tasks: set[asyncio.Task[None]] = set()
    try:
        while True:
            raw_text = await websocket.receive_text()
            try:
                msg = parse_client_message(raw_text)
            except (ValidationError, ValueError) as exc:
                await _send_model(
                    websocket,
                    ErrorMessage(code="validation_error", message=str(exc)),
                )
                continue

            if isinstance(msg, PingMessage):
                await _send_model(
                    websocket,
                    PongMessage(id=msg.id, clientTime=msg.clientTime),
                )
            elif isinstance(msg, GetConfigMessage):
                sanitized = sanitize_config_for_client(rt.store.config.model_dump())
                aud = await asyncio.to_thread(read_live_metric, "audio_hud")
                live_vol = aud.get("volume", 50)
                live_muted = bool(aud.get("muted", False))
                for prof in sanitized.get("profiles", []):
                    if not isinstance(prof, dict):
                        continue
                    for pg in prof.get("pages", []):
                        if not isinstance(pg, dict):
                            continue
                        for bdict in pg.get("buttons", []):
                            if not isinstance(bdict, dict):
                                continue
                            act = bdict.get("action")
                            if isinstance(act, dict) and act.get("type") == "media":
                                prm = act.get("params")
                                if isinstance(prm, dict) and prm.get("command") == "set_volume":
                                    prm["level"] = live_vol
                                    rt.live_states[str(bdict.get("id", ""))] = {
                                        "level": live_vol,
                                        "muted": live_muted,
                                    }
                icon_cache = rt.store.path.parent / "icons"
                app_icons = await asyncio.to_thread(
                    resolve_app_icons_for_config, rt.store.config, cache_dir=icon_cache
                )
                running_ids = await asyncio.to_thread(_collect_running_app_ids, rt.platform)
                rt.last_running_app_ids = set(running_ids)
                for button in rt.store.config.iter_buttons():
                    if button.action.type == "switch_app":
                        rt.live_states[button.id] = {
                            "running": _is_switch_app_running(button, running_ids)
                        }
                logger.info("Sending config to %s (%d app icons)", device_id, len(app_icons))
                await _send_model(
                    websocket,
                    ConfigMessage(
                        id=msg.id,
                        config=sanitized,
                        appIcons=app_icons,
                        runningAppIds=sorted(running_ids),
                    ),
                )
                for button in rt.store.config.iter_buttons():
                    if button.toggle is not None:
                        active = await resolve_toggle_state(rt, button)
                        await _send_model(
                            websocket,
                            StateUpdateMessage(buttonId=button.id, state={"active": active}),
                        )
                    if button.action.type == "live_info":
                        metric = str(button.action.params.get("metric", "clock"))
                        data = await asyncio.to_thread(
                            read_live_metric,
                            metric,
                            button_id=button.id,
                            params=button.action.params,
                        )
                        rt.live_states[button.id] = data
                        await _send_model(
                            websocket,
                            StateUpdateMessage(buttonId=button.id, state=data),
                        )
            elif isinstance(msg, UpdateConfigMessage):
                try:
                    updated = apply_client_config_update(rt, msg.config)
                except (ValidationError, ValueError) as exc:
                    await _send_model(
                        websocket,
                        ErrorMessage(id=msg.id, code="config_invalid", message=str(exc)),
                    )
                    continue
                sanitized = sanitize_config_for_client(updated.model_dump())
                icon_cache = rt.store.path.parent / "icons"
                app_icons = await asyncio.to_thread(
                    resolve_app_icons_for_config, updated, cache_dir=icon_cache
                )
                running_ids = await asyncio.to_thread(_collect_running_app_ids, rt.platform)
                rt.last_running_app_ids = set(running_ids)
                await broadcast_model(
                    rt,
                    ConfigMessage(
                        id=msg.id,
                        config=sanitized,
                        appIcons=app_icons,
                        runningAppIds=sorted(running_ids),
                    ),
                )
            elif isinstance(msg, ListAppsMessage):
                apps = await asyncio.to_thread(rt.platform.list_apps)
                enriched = await asyncio.to_thread(
                    _enrich_apps_with_icons, apps, cache_dir=rt.store.path.parent / "icons"
                )
                await _send_model(
                    websocket,
                    AppsMessage(id=msg.id, apps=enriched),
                )
            elif isinstance(msg, RunActionMessage):
                task = asyncio.create_task(_handle_run_action(websocket, rt, device_id, msg))
                action_tasks.add(task)

                def _on_action_done(t: asyncio.Task[None]) -> None:
                    action_tasks.discard(t)
                    if not t.cancelled():
                        exc = t.exception()
                        if exc is not None:
                            logger.warning("Action task for %s ended with %r", device_id, exc)

                task.add_done_callback(_on_action_done)
            else:
                await _send_model(
                    websocket,
                    ErrorMessage(
                        id=msg.id,
                        code="not_implemented",
                        message=f"Message type {msg.type!r} is scheduled for a later milestone",
                    ),
                )
    finally:
        for task in list(action_tasks):
            task.cancel()
        if action_tasks:
            await asyncio.gather(*action_tasks, return_exceptions=True)


async def _handle_run_action(
    websocket: WebSocket,
    rt: CompanionRuntime,
    device_id: str,
    msg: RunActionMessage,
) -> None:
    if not rt.rate_limiter.allow(device_id):
        err = "Rate limit exceeded; slow down button presses"
        rt.audit.record(
            device_id=device_id,
            button_id=msg.buttonId,
            action_type="rate_limited",
            trigger=msg.trigger,
            ok=False,
            error=err,
        )
        await _send_model(
            websocket,
            ActionResultMessage(id=msg.id, buttonId=msg.buttonId, ok=False, error=err),
        )
        return

    button = rt.store.config.find_button(msg.buttonId)
    if button is None:
        err = f"Button {msg.buttonId!r} not found in config"
        rt.audit.record(
            device_id=device_id,
            button_id=msg.buttonId,
            action_type="unknown",
            trigger=msg.trigger,
            ok=False,
            error=err,
        )
        await _send_model(
            websocket,
            ActionResultMessage(id=msg.id, buttonId=msg.buttonId, ok=False, error=err),
        )
        return

    next_toggle_active: Optional[bool] = None
    try:
        if msg.trigger == "tap" and button.toggle is not None:
            current_active = await resolve_toggle_state(rt, button, prefer_cached=True)
            next_toggle_active = not current_active
            raw_spec = button.toggle.onState.action if next_toggle_active else button.toggle.offState.action
            if raw_spec.type == "toggle_state" and raw_spec.params.get("active") is None:
                spec = ActionSpec(
                    type=raw_spec.type,
                    params={**raw_spec.params, "active": next_toggle_active},
                )
            else:
                spec = raw_spec
        elif msg.trigger == "long_press" and button.longPressAction is None and button.action.type == "live_info":
            lmetric = str(button.action.params.get("metric", ""))
            if lmetric in {"pomodoro", "stopwatch", "counter"}:
                spec = ActionSpec(type="live_info", params={**button.action.params, "op": "reset"})
            elif lmetric == "audio_hud":
                spec = ActionSpec(type="live_info", params={**button.action.params, "op": "toggle_mic"})
            else:
                spec = None
        else:
            spec = button.longPressAction if msg.trigger == "long_press" else button.action

        if spec is None:
            err = f"Button {msg.buttonId!r} has no long-press action configured"
            rt.audit.record(
                device_id=device_id,
                button_id=msg.buttonId,
                action_type="none",
                trigger=msg.trigger,
                ok=False,
                error=err,
            )
            await _send_model(
                websocket,
                ActionResultMessage(id=msg.id, buttonId=msg.buttonId, ok=False, error=err),
            )
            return

        ctx = ActionContext(
            platform=rt.platform,
            store=rt.store,
            device_id=device_id,
            button_id=msg.buttonId,
            params_override=msg.paramsOverride,
            registry=rt.registry,
        )
        outcome = await rt.registry.dispatch(spec, ctx)
    except Exception as exc:
        logger.exception("Unhandled error in _handle_run_action for %s", msg.buttonId)
        rt.audit.record(
            device_id=device_id,
            button_id=msg.buttonId,
            action_type=button.action.type,
            trigger=msg.trigger,
            ok=False,
            error=str(exc),
        )
        await _send_model(
            websocket,
            ActionResultMessage(id=msg.id, buttonId=msg.buttonId, ok=False, error=str(exc)),
        )
        return
    rt.audit.record(
        device_id=device_id,
        button_id=msg.buttonId,
        action_type=spec.type,
        trigger=msg.trigger,
        ok=outcome.ok,
        error=outcome.error,
    )
    await _send_model(
        websocket,
        ActionResultMessage(
            id=msg.id,
            buttonId=msg.buttonId,
            ok=outcome.ok,
            error=outcome.error,
        ),
    )

    if outcome.ok and button.action.type == "switch_app":
        aid = str(button.action.params.get("appId") or "").strip().lower()
        aname = str(button.action.params.get("name") or "").strip().lower()
        if rt.last_running_app_ids is None:
            rt.last_running_app_ids = set()
        if aid:
            rt.last_running_app_ids.add(aid)
        if aname:
            rt.last_running_app_ids.add(aname)
        run_state = {"running": True}
        rt.live_states[button.id] = run_state
        if rt.active_connections:
            await broadcast_model(rt, StateUpdateMessage(buttonId=button.id, state=run_state))

    if outcome.ok and button.action.type == "live_info":
        lmetric = str(button.action.params.get("metric", "clock"))
        data = await asyncio.to_thread(
            read_live_metric,
            lmetric,
            button_id=button.id,
            params=button.action.params,
        )
        rt.live_states[button.id] = data
        if rt.active_connections:
            await broadcast_model(rt, StateUpdateMessage(buttonId=button.id, state=data))

    if outcome.ok and button.action.type == "media" and spec.params.get("command") in {
        "set_volume",
        "volume_up",
        "volume_down",
        "volume_mute",
    }:
        invalidate_audio_hud_cache()
        if spec.params.get("command") == "set_volume":
            ovr_lvl = (msg.paramsOverride or {}).get("level", spec.params.get("level"))
            if ovr_lvl is not None:
                lvl = max(0, min(100, int(ovr_lvl)))
                vol_state = {"level": lvl, "muted": lvl == 0}
                rt.live_states[button.id] = vol_state
                if rt.active_connections:
                    await broadcast_model(rt, StateUpdateMessage(buttonId=button.id, state=vol_state))

    if outcome.ok and next_toggle_active is not None and button.toggle is not None:
        final_active = next_toggle_active
        rt.toggle_states[button.id] = final_active
        await broadcast_state_update(rt, button.id, final_active)

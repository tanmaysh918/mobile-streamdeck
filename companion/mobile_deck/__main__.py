"""CLI entry point for running the Mobile Stream Deck companion server."""

from __future__ import annotations

import argparse
import json
import logging
import multiprocessing
import os
import sys
import threading

import uvicorn

from .config import ConfigStore, get_app_data_dir
from .native_panel import run_native_panel
from .server import build_pairing_payload, create_app, create_runtime, detect_lan_ip
from .tls import ensure_self_signed_cert
from .tray import run_tray_app, tray_dependencies_available

logger = logging.getLogger("mobile_deck.cli")


def _ensure_frozen_stdio() -> None:
    """Redirect None stdout/stderr (macOS .app / Windows --noconsole) to a log file."""
    if sys.stdout is not None and sys.stderr is not None:
        return
    try:
        log_path = get_app_data_dir() / "companion.log"
        stream = log_path.open("a", encoding="utf-8", buffering=1)
    except Exception:
        stream = open(os.devnull, "w", encoding="utf-8")
    if sys.stdout is None:
        sys.stdout = stream
    if sys.stderr is None:
        sys.stderr = stream


def _print_ascii_qr(payload_json: str) -> None:
    try:
        import qrcode

        qr = qrcode.QRCode(border=1)
        qr.add_data(payload_json)
        qr.make(fit=True)
        qr.print_ascii(invert=True)
    except Exception:
        pass


def main() -> None:
    multiprocessing.freeze_support()
    _ensure_frozen_stdio()
    parser = argparse.ArgumentParser(description="Mobile Stream Deck Companion Server")
    parser.add_argument("--host", default=None, help="Bind host (defaults to config server.host)")
    parser.add_argument("--port", type=int, default=None, help="Bind port (defaults to config server.port)")
    parser.add_argument(
        "--show-token",
        action="store_true",
        help="Print pairing payload and exit without starting the server",
    )
    parser.add_argument(
        "--no-tray",
        action="store_true",
        help="Run headless without a system tray icon",
    )
    parser.add_argument(
        "--no-panel",
        action="store_true",
        help="Do not auto-open the native desktop panel window on startup",
    )
    parser.add_argument(
        "--native-panel",
        default=None,
        help="Internal: run only the native desktop panel window for the given URL",
    )
    parser.add_argument(
        "--panel-title",
        default="Mobile Stream Deck Studio",
        help="Window title when running --native-panel",
    )
    parser.add_argument(
        "--tls",
        action="store_true",
        help="Enable self-signed TLS (wss/https) with pinned cert fingerprint",
    )
    args = parser.parse_args()

    if args.native_panel:
        run_native_panel(args.native_panel, title=args.panel_title)
        return

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    store = ConfigStore()
    host = args.host or store.config.server.host
    port = args.port or store.config.server.port
    store.config.server.port = port
    if args.tls:
        store.config.server.tlsEnabled = True
    lan_ip = detect_lan_ip()

    ssl_kwargs: dict[str, str] = {}
    cert_fp: str | None = None
    if store.config.server.tlsEnabled:
        cert_path, key_path, cert_fp = ensure_self_signed_cert(lan_ip)
        ssl_kwargs = {"ssl_certfile": str(cert_path), "ssl_keyfile": str(key_path)}

    pairing_payload = build_pairing_payload(store, lan_ip=lan_ip, cert_fingerprint=cert_fp)
    payload_json = json.dumps(pairing_payload)
    scheme = "wss" if store.config.server.tlsEnabled else "ws"
    http_scheme = "https" if store.config.server.tlsEnabled else "http"

    print("=" * 60)
    print("Mobile Stream Deck Companion")
    print(f"Config file  : {store.path}")
    print(f"LAN WebSocket: {scheme}://{lan_ip}:{port}/ws")
    print(f"QR Pair Page : {http_scheme}://127.0.0.1:{port}/qr")
    print(f"Web Config UI: {http_scheme}://127.0.0.1:{port}/config")
    print(f"Pairing token: {store.config.security.pairingToken}")
    if cert_fp:
        print(f"TLS SHA-256  : {cert_fp}")
    print(f"Pairing JSON : {payload_json}")
    _print_ascii_qr(payload_json)
    print("=" * 60)

    if args.show_token:
        return

    runtime = create_runtime(store=store)
    app = create_app(runtime)

    is_frozen = getattr(sys, "frozen", False)
    uv_extra = {"log_config": None} if is_frozen else {}

    if not args.no_tray and tray_dependencies_available():
        uv_config = uvicorn.Config(app, host=host, port=port, log_level="info", **uv_extra, **ssl_kwargs)
        uv_server = uvicorn.Server(uv_config)
        server_thread = threading.Thread(target=uv_server.run, daemon=True)
        server_thread.start()

        def _stop_server() -> None:
            uv_server.should_exit = True

        try:
            run_tray_app(runtime, port, on_quit=_stop_server, open_on_start=not args.no_panel)
        except Exception as exc:
            logger.warning("Tray UI unavailable (%s); continuing headless", exc)
            server_thread.join()
        else:
            uv_server.should_exit = True
            server_thread.join(timeout=3)
        return

    uvicorn.run(app, host=host, port=port, log_level="info", **uv_extra, **ssl_kwargs)


if __name__ == "__main__":
    main()

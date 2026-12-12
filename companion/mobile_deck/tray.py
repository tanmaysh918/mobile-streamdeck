"""System tray integration using pystray and Pillow, launching native desktop panel windows."""

from __future__ import annotations

import logging
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path
from typing import Callable, Optional

from .autostart import is_autostart_enabled, set_autostart
from .native_panel import spawn_native_panel
from .server import CompanionRuntime

logger = logging.getLogger("mobile_deck.tray")


def create_tray_image():
    """Load the TapDeck app icon (or fall back to drawing a crisp 64x64 grid icon)."""
    from PIL import Image, ImageDraw

    candidates: list[Path] = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / "assets" / "app_icon.png")
    candidates.append(Path(__file__).resolve().parents[1] / "assets" / "app_icon.png")
    for candidate in candidates:
        if candidate.exists():
            try:
                with Image.open(candidate) as im:
                    resampling = getattr(Image, "Resampling", Image).LANCZOS
                    return im.convert("RGBA").resize((64, 64), resampling)
            except Exception:
                pass

    size = 64
    img = Image.new("RGBA", (size, size), (15, 23, 42, 255))
    draw = ImageDraw.Draw(img)

    # Rounded outer frame
    draw.rounded_rectangle([2, 2, size - 3, size - 3], radius=12, fill=(17, 24, 39, 255), outline=(59, 130, 246, 255), width=3)

    # 3x2 grid tiles
    colors = [
        (59, 130, 246, 255),
        (34, 197, 94, 255),
        (168, 85, 247, 255),
        (245, 158, 11, 255),
        (20, 184, 166, 255),
        (239, 68, 68, 255),
    ]
    idx = 0
    for r in range(2):
        for c in range(3):
            x0 = 10 + c * 16
            y0 = 14 + r * 20
            draw.rounded_rectangle([x0, y0, x0 + 12, y0 + 14], radius=3, fill=colors[idx])
            idx += 1
    return img


def _wait_until_http_ready(port: int, scheme: str = "http", timeout_s: float = 5.0) -> None:
    url = f"{scheme}://127.0.0.1:{port}/health"
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=0.5):
                return
        except Exception:
            time.sleep(0.12)


def run_tray_app(
    runtime: CompanionRuntime,
    port: int,
    on_quit: Callable[[], None],
    *,
    open_on_start: bool = True,
) -> None:
    """Run the pystray system tray icon on the main thread until Quit is selected."""
    import pystray

    panel_proc: Optional[subprocess.Popen[bytes]] = None
    scheme = "https" if runtime.store.config.server.tlsEnabled else "http"

    def _launch_panel(path: str) -> None:
        nonlocal panel_proc
        url = f"{scheme}://127.0.0.1:{port}{path}"
        panel_proc = spawn_native_panel(
            url,
            title="TapDeck Studio",
            existing_proc=panel_proc,
        )

    def _status_text(_item) -> str:
        count = len(runtime.active_connections)
        return f"Running on :{port} ({count} connected)"

    def _open_qr(_icon, _item) -> None:
        _launch_panel("/config?view=qr")

    def _open_config(_icon, _item) -> None:
        _launch_panel("/config")

    def _toggle_autostart(icon, _item) -> None:
        next_state = not is_autostart_enabled()
        actual = set_autostart(next_state)
        runtime.store.config.server.autostart = actual
        runtime.store.save()
        icon.update_menu()

    def _quit(icon, _item) -> None:
        if panel_proc is not None and panel_proc.poll() is None:
            try:
                panel_proc.terminate()
            except Exception:
                pass
        on_quit()
        icon.stop()

    menu = pystray.Menu(
        pystray.MenuItem(_status_text, None, enabled=False),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Open Native Panel", _open_config, default=True),
        pystray.MenuItem("Show Pairing QR", _open_qr),
        pystray.MenuItem(
            "Start at Login",
            _toggle_autostart,
            checked=lambda _item: is_autostart_enabled(),
        ),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Quit", _quit),
    )

    if open_on_start:
        def _auto_open() -> None:
            _wait_until_http_ready(port, scheme=scheme)
            _launch_panel("/config")

        threading.Thread(target=_auto_open, daemon=True).start()

    icon = pystray.Icon(
        name="TapDeck",
        icon=create_tray_image(),
        title="TapDeck Companion",
        menu=menu,
    )
    icon.run()


def tray_dependencies_available() -> bool:
    """Return True if pystray and PIL can be imported."""
    try:
        import PIL  # noqa: F401
        import pystray  # noqa: F401

        return True
    except Exception:
        return False

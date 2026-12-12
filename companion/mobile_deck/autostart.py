"""OS login autostart management for macOS, Windows, and Linux."""

from __future__ import annotations

import os
import plistlib
import shlex
import sys
from pathlib import Path
from typing import Optional

MACOS_LABEL = "com.mobiledeck.companion"
WINDOWS_VALUE_NAME = "MobileDeckCompanion"
LINUX_DESKTOP_NAME = "mobile-deck.desktop"


def _command_args() -> list[str]:
    if getattr(sys, "frozen", False):
        return [sys.executable]
    return [sys.executable, "-m", "mobile_deck"]


def macos_plist_path(home: Optional[Path] = None) -> Path:
    base = home or Path.home()
    return base / "Library" / "LaunchAgents" / f"{MACOS_LABEL}.plist"


def linux_desktop_path(home: Optional[Path] = None) -> Path:
    base = home or Path.home()
    xdg = os.environ.get("XDG_CONFIG_HOME")
    cfg_dir = Path(xdg) if (xdg and home is None) else (base / ".config")
    return cfg_dir / "autostart" / LINUX_DESKTOP_NAME


def is_autostart_enabled(*, home: Optional[Path] = None) -> bool:
    """Return True if login autostart is currently configured for this OS."""
    if sys.platform == "darwin":
        return macos_plist_path(home).exists()
    if sys.platform == "win32":
        try:
            import winreg  # type: ignore[import-not-found]

            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
            ) as key:
                winreg.QueryValueEx(key, WINDOWS_VALUE_NAME)
                return True
        except Exception:
            return False
    return linux_desktop_path(home).exists()


def set_autostart(enabled: bool, *, home: Optional[Path] = None) -> bool:
    """Enable or disable login autostart. Returns resulting enabled state."""
    if sys.platform == "darwin":
        plist_file = macos_plist_path(home)
        if not enabled:
            if plist_file.exists():
                plist_file.unlink()
            return False
        plist_file.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "Label": MACOS_LABEL,
            "ProgramArguments": _command_args(),
            "RunAtLoad": True,
            "KeepAlive": False,
        }
        with plist_file.open("wb") as fh:
            plistlib.dump(payload, fh)
        return True

    if sys.platform == "win32":
        import winreg  # type: ignore[import-not-found]

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0,
            winreg.KEY_SET_VALUE,
        ) as key:
            if not enabled:
                try:
                    winreg.DeleteValue(key, WINDOWS_VALUE_NAME)
                except FileNotFoundError:
                    pass
                return False
            cmd = " ".join(f'"{arg}"' for arg in _command_args())
            winreg.SetValueEx(key, WINDOWS_VALUE_NAME, 0, winreg.REG_SZ, cmd)
            return True

    desktop_file = linux_desktop_path(home)
    if not enabled:
        if desktop_file.exists():
            desktop_file.unlink()
        return False
    desktop_file.parent.mkdir(parents=True, exist_ok=True)
    exec_line = " ".join(shlex.quote(arg) for arg in _command_args())
    desktop_file.write_text(
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Mobile Stream Deck Companion\n"
        f"Exec={exec_line}\n"
        "Terminal=false\n"
        "X-GNOME-Autostart-enabled=true\n",
        encoding="utf-8",
    )
    return True

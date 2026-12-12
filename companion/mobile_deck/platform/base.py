"""Abstract OS platform interface for desktop automation."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Literal, Optional

PlatformName = Literal["macos", "windows", "linux"]


class PlatformError(RuntimeError):
    """Raised when an OS-level action fails or is unsupported on this session."""


class PlatformAdapter(ABC):
    """Unified interface for OS-specific automation implementations."""

    name: PlatformName

    @abstractmethod
    def send_hotkey(self, keys: list[str]) -> None:
        """Press and release a key combination (e.g. ['cmd', 'c'] or ['ctrl', 'shift', 'm'])."""

    @abstractmethod
    def list_apps(self) -> list[dict[str, object]]:
        """Return installed and running apps: [{appId, name, running}, ...]."""

    @abstractmethod
    def switch_or_launch_app(self, app_id: str, name: Optional[str] = None) -> None:
        """Bring a running app to the front or launch it if not running."""

    @abstractmethod
    def media_control(
        self,
        command: str,
        *,
        step: int = 6,
        level: Optional[int] = None,
    ) -> None:
        """Control playback or system output volume."""

    @abstractmethod
    def type_text(self, text: str, *, paste: bool = False) -> None:
        """Type text via keyboard events or paste via clipboard."""

    @abstractmethod
    def open_target(self, target: str) -> None:
        """Open a URL, file, or folder with the OS default handler."""

    @abstractmethod
    def system_action(self, command: str) -> None:
        """Run a system-level command (lock_screen, sleep, screenshot, show_desktop, toggle_mic, toggle_wifi)."""

    def get_state(self, source: str) -> Optional[bool]:
        """Read live OS toggle state ('mic_mute', 'speaker_mute', 'dnd', 'dark_mode'). Returns None if unsupported."""
        return None

    def set_state(self, source: str, active: bool) -> bool:
        """Set OS toggle state explicitly. Returns True if applied by the OS, False if unsupported."""
        return False

    def get_foreground_app(self) -> Optional[dict[str, str]]:
        """Return {'appId': ..., 'title': ...} for the active window, or None if unavailable."""
        return None

    def get_running_app_ids(self) -> Optional[set[str]]:
        """Fast lookup of currently running GUI app IDs (lowercase), or None to fall back to list_apps."""
        return None

    def capabilities(self) -> dict[str, bool]:
        """Report supported platform capabilities."""
        return {
            "hotkey": True,
            "apps": True,
            "media": True,
            "system": True,
        }

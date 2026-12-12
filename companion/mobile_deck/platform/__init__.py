"""Platform adapter factory."""

from __future__ import annotations

import sys

from .base import PlatformAdapter, PlatformError
from .linux import LinuxAdapter
from .macos import MacOSAdapter
from .windows import WindowsAdapter


def create_platform_adapter() -> PlatformAdapter:
    """Instantiate the PlatformAdapter matching the current OS."""
    if sys.platform == "darwin":
        return MacOSAdapter()
    if sys.platform == "win32":
        return WindowsAdapter()
    if sys.platform.startswith("linux"):
        return LinuxAdapter()
    raise PlatformError(f"Unsupported OS platform: {sys.platform}")


__all__ = [
    "LinuxAdapter",
    "MacOSAdapter",
    "PlatformAdapter",
    "PlatformError",
    "WindowsAdapter",
    "create_platform_adapter",
]

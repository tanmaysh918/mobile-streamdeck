"""Shared pynput key/text/media helpers for desktop adapters."""

from __future__ import annotations

import threading
from typing import Any

from .base import PlatformError

_CONTROLLER_LOCK = threading.Lock()
_CONTROLLER: Any = None


def _get_controller() -> Any:
    from pynput.keyboard import Controller

    global _CONTROLLER
    if _CONTROLLER is None:
        _CONTROLLER = Controller()
    return _CONTROLLER


def send_hotkey_via_pynput(keys: list[str], *, super_alias: str = "cmd") -> None:
    """Execute a key combination using pynput's keyboard controller."""
    if not keys:
        raise PlatformError("Hotkey requires at least one key")

    try:
        from pynput.keyboard import Controller, Key
    except Exception as exc:
        raise PlatformError(f"pynput keyboard backend unavailable: exc={exc}") from exc

    special_map: dict[str, Any] = {
        "ctrl": Key.ctrl,
        "control": Key.ctrl,
        "shift": Key.shift,
        "alt": Key.alt,
        "option": Key.alt,
        "cmd": Key.cmd,
        "command": Key.cmd,
        "super": Key.cmd if super_alias == "cmd" else Key.cmd,
        "win": Key.cmd,
        "meta": Key.cmd,
        "enter": Key.enter,
        "return": Key.enter,
        "tab": Key.tab,
        "space": Key.space,
        "esc": Key.esc,
        "escape": Key.esc,
        "backspace": Key.backspace,
        "delete": Key.delete,
        "up": Key.up,
        "down": Key.down,
        "left": Key.left,
        "right": Key.right,
        "home": Key.home,
        "end": Key.end,
        "pageup": Key.page_up,
        "pagedown": Key.page_down,
        "capslock": Key.caps_lock,
    }
    for i in range(1, 21):
        fkey = getattr(Key, f"f{i}", None)
        if fkey is not None:
            special_map[f"f{i}"] = fkey

    resolved: list[Any] = []
    for raw_key in keys:
        norm = raw_key.strip().lower()
        if not norm:
            continue
        if norm in special_map:
            resolved.append(special_map[norm])
        elif len(norm) == 1:
            resolved.append(norm)
        else:
            raise PlatformError(f"Unsupported key name: {raw_key!r}")

    if not resolved:
        raise PlatformError("Hotkey resolved to zero keys")

    with _CONTROLLER_LOCK:
        controller = _get_controller()
        pressed: list[Any] = []
        try:
            for key in resolved[:-1]:
                controller.press(key)
                pressed.append(key)
            controller.press(resolved[-1])
            controller.release(resolved[-1])
        except Exception as exc:
            raise PlatformError(f"Failed to send hotkey {keys}: {exc}") from exc
        finally:
            for key in reversed(pressed):
                try:
                    controller.release(key)
                except Exception:
                    pass


def press_media_key_via_pynput(command: str) -> None:
    """Press a standard media key using pynput."""
    try:
        from pynput.keyboard import Controller, Key
    except Exception as exc:
        raise PlatformError(f"pynput media key backend unavailable: {exc}") from exc

    key_map = {
        "play_pause": getattr(Key, "media_play_pause", None),
        "next": getattr(Key, "media_next", None),
        "previous": getattr(Key, "media_previous", None),
        "volume_up": getattr(Key, "media_volume_up", None),
        "volume_down": getattr(Key, "media_volume_down", None),
        "volume_mute": getattr(Key, "media_volume_mute", None),
    }
    target = key_map.get(command)
    if target is None:
        raise PlatformError(f"Unsupported media command: {command!r}")

    with _CONTROLLER_LOCK:
        controller = _get_controller()
        controller.press(target)
        controller.release(target)


def type_text_via_pynput(text: str) -> None:
    """Type literal text character-by-character via pynput."""
    try:
        from pynput.keyboard import Controller
    except Exception as exc:
        raise PlatformError(f"pynput keyboard backend unavailable: {exc}") from exc

    with _CONTROLLER_LOCK:
        controller = _get_controller()
        controller.type(text)

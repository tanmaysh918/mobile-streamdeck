"""Windows 11 platform adapter."""

from __future__ import annotations

import ctypes
import os
import subprocess
from pathlib import Path
from typing import Optional

from ._pynput_keys import press_media_key_via_pynput, send_hotkey_via_pynput, type_text_via_pynput
from .base import PlatformAdapter, PlatformError, PlatformName


class WindowsAdapter(PlatformAdapter):
    """Windows automation backend using ctypes / pywin32 / pynput / pycaw."""

    name: PlatformName = "windows"

    def send_hotkey(self, keys: list[str]) -> None:
        send_hotkey_via_pynput(keys)

    def list_apps(self) -> list[dict[str, object]]:
        apps: dict[str, dict[str, object]] = {}
        try:
            import win32gui
            import win32process
            import psutil  # type: ignore[import-not-found]

            def _enum_cb(hwnd: int, _extra: object) -> None:
                if not win32gui.IsWindowVisible(hwnd):
                    return
                title = win32gui.GetWindowText(hwnd)
                if not title:
                    return
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                try:
                    exe = psutil.Process(pid).exe()
                    name = Path(exe).stem
                except Exception:
                    exe = title
                    name = title
                apps[exe.lower()] = {"appId": exe, "name": name, "running": True}

            win32gui.EnumWindows(_enum_cb, None)
        except Exception:
            pass
        return sorted(apps.values(), key=lambda x: str(x["name"]).lower())

    def switch_or_launch_app(self, app_id: str, name: Optional[str] = None) -> None:
        try:
            import win32con
            import win32gui
            import win32process
            import psutil  # type: ignore[import-not-found]

            target_hwnd: Optional[int] = None

            def _find_cb(hwnd: int, _extra: object) -> None:
                nonlocal target_hwnd
                if target_hwnd is not None or not win32gui.IsWindowVisible(hwnd):
                    return
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                try:
                    exe = psutil.Process(pid).exe()
                    if exe.lower() == app_id.lower() or Path(exe).stem.lower() == (name or app_id).lower():
                        target_hwnd = hwnd
                except Exception:
                    pass

            win32gui.EnumWindows(_find_cb, None)
            if target_hwnd is not None:
                if win32gui.IsIconic(target_hwnd):
                    win32gui.ShowWindow(target_hwnd, win32con.SW_RESTORE)
                win32gui.SetForegroundWindow(target_hwnd)
                return
        except Exception:
            pass

        try:
            subprocess.Popen([app_id], shell=False)
        except Exception as exc:
            raise PlatformError(f"Failed to switch or launch {app_id!r}: {exc}") from exc

    def media_control(
        self,
        command: str,
        *,
        step: int = 6,
        level: Optional[int] = None,
    ) -> None:
        if command == "set_volume":
            if level is None:
                raise PlatformError("set_volume requires 'level'")
            try:
                from comtypes import CLSCTX_ALL  # type: ignore[import-not-found]
                from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume  # type: ignore[import-not-found]

                devices = AudioUtilities.GetSpeakers()
                interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
                volume = ctypes.cast(interface, ctypes.POINTER(IAudioEndpointVolume))
                volume.SetMasterVolumeLevelScalar(max(0.0, min(1.0, level / 100.0)), None)
                return
            except Exception as exc:
                raise PlatformError(f"pycaw required for set_volume on Windows: {exc}") from exc

        press_media_key_via_pynput(command)

    def type_text(self, text: str, *, paste: bool = False) -> None:
        if paste:
            subprocess.run(["clip"], input=text, text=True, check=True, timeout=5)
            send_hotkey_via_pynput(["ctrl", "v"])
            return
        type_text_via_pynput(text)

    def open_target(
        self,
        target: str,
        *,
        browser: Optional[str] = None,
        reuse_tab: bool = True,
    ) -> None:
        _ = reuse_tab
        try:
            if browser:
                subprocess.Popen([browser, target])
                return
            os.startfile(target)  # type: ignore[attr-defined]
        except Exception as exc:
            raise PlatformError(f"Failed to open {target!r}: {exc}") from exc

    def system_action(self, command: str) -> None:
        if command == "lock_screen":
            ctypes.windll.user32.LockWorkStation()  # type: ignore[attr-defined]
            return
        if command == "sleep":
            ctypes.windll.powrprof.SetSuspendState(False, True, False)  # type: ignore[attr-defined]
            return
        if command == "screenshot":
            send_hotkey_via_pynput(["win", "shift", "s"])
            return
        if command == "show_desktop":
            send_hotkey_via_pynput(["win", "d"])
            return
        raise PlatformError(f"Unsupported Windows system command: {command!r}")

    def get_state(self, source: str) -> Optional[bool]:
        if source == "dark_mode":
            try:
                import winreg  # type: ignore[import-not-found]

                with winreg.OpenKey(
                    winreg.HKEY_CURRENT_USER,
                    r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
                ) as key:
                    val, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
                    return int(val) == 0
            except Exception:
                return None

        if source == "speaker_mute":
            try:
                from comtypes import CLSCTX_ALL  # type: ignore[import-not-found]
                from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume  # type: ignore[import-not-found]

                devices = AudioUtilities.GetSpeakers()
                interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
                volume = ctypes.cast(interface, ctypes.POINTER(IAudioEndpointVolume))
                return bool(volume.GetMute())
            except Exception:
                return None

        return None

    def set_state(self, source: str, active: bool) -> bool:
        if source == "speaker_mute":
            try:
                from comtypes import CLSCTX_ALL  # type: ignore[import-not-found]
                from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume  # type: ignore[import-not-found]

                devices = AudioUtilities.GetSpeakers()
                interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
                volume = ctypes.cast(interface, ctypes.POINTER(IAudioEndpointVolume))
                volume.SetMute(1 if active else 0, None)
                return True
            except Exception:
                return False

    def get_foreground_app(self) -> Optional[dict[str, str]]:
        try:
            import win32gui
            import win32process
            import psutil  # type: ignore[import-not-found]

            hwnd = win32gui.GetForegroundWindow()
            if not hwnd:
                return None
            title = win32gui.GetWindowText(hwnd) or ""
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            exe = psutil.Process(pid).name()
            return {"appId": exe, "title": title or exe}
        except Exception:
            return None

        if source == "dark_mode":
            try:
                import winreg  # type: ignore[import-not-found]

                val = 0 if active else 1
                with winreg.OpenKey(
                    winreg.HKEY_CURRENT_USER,
                    r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
                    0,
                    winreg.KEY_SET_VALUE,
                ) as key:
                    winreg.SetValueEx(key, "AppsUseLightTheme", 0, winreg.REG_DWORD, val)
                    winreg.SetValueEx(key, "SystemUsesLightTheme", 0, winreg.REG_DWORD, val)
                return True
            except Exception:
                return False

    def get_foreground_app(self) -> Optional[dict[str, str]]:
        try:
            import win32gui
            import win32process
            import psutil  # type: ignore[import-not-found]

            hwnd = win32gui.GetForegroundWindow()
            if not hwnd:
                return None
            title = win32gui.GetWindowText(hwnd) or ""
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            exe = psutil.Process(pid).name()
            return {"appId": exe, "title": title or exe}
        except Exception:
            return None

        return False

    def get_foreground_app(self) -> Optional[dict[str, str]]:
        try:
            import win32gui
            import win32process
            import psutil  # type: ignore[import-not-found]

            hwnd = win32gui.GetForegroundWindow()
            if not hwnd:
                return None
            title = win32gui.GetWindowText(hwnd) or ""
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            exe = psutil.Process(pid).name()
            return {"appId": exe, "title": title or exe}
        except Exception:
            return None

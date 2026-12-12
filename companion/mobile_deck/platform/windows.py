"""Windows 11 / 10 platform adapter."""

from __future__ import annotations

import ctypes
import json
import os
import subprocess
import time
from pathlib import Path
from typing import Optional

from ._pynput_keys import press_media_key_via_pynput, send_hotkey_via_pynput, type_text_via_pynput
from .base import PlatformAdapter, PlatformError, PlatformName

CREATE_NO_WINDOW = 0x08000000
_INSTALLED_APPS_CACHE: dict[str, object] = {"ts": 0.0, "items": []}


def _clean_windows_path(raw: str) -> str:
    txt = (raw or "").strip().strip('"').strip("'")
    if "," in txt and not Path(txt).exists():
        # Strip icon index suffix like C:\foo\bar.exe,0
        txt = txt.split(",", 1)[0].strip().strip('"')
    return os.path.expandvars(txt)


def _skip_shortcut_name(stem: str) -> bool:
    low = stem.lower()
    return any(
        bad in low
        for bad in (
            "uninstall",
            "uninst",
            "remove ",
            "readme",
            "release notes",
            "documentation",
            "manual",
            "help",
            "repair",
            "updater",
            "diagnose",
        )
    )


def resolve_windows_shortcut(lnk_path: Path) -> tuple[Optional[str], Optional[str]]:
    """Resolve a .lnk file to (target_path, icon_location) using WScript.Shell."""
    try:
        import pythoncom  # type: ignore[import-not-found]
        import win32com.client  # type: ignore[import-not-found]

        pythoncom.CoInitialize()
        try:
            shell = win32com.client.Dispatch("WScript.Shell")
            sc = shell.CreateShortcut(str(lnk_path))
            target = _clean_windows_path(str(sc.TargetPath or ""))
            icon_loc = _clean_windows_path(str(sc.IconLocation or ""))
            return (target or None, icon_loc or None)
        finally:
            pythoncom.CoUninitialize()
    except Exception:
        return (None, None)


def _scan_installed_windows_apps() -> list[dict[str, str]]:
    """Collect installed Windows desktop & Store apps from Start Menu, Registry, and StartApps."""
    now = time.monotonic()
    cached = _INSTALLED_APPS_CACHE.get("items")
    if isinstance(cached, list) and cached and (now - float(_INSTALLED_APPS_CACHE.get("ts", 0.0))) < 45.0:
        return list(cached)

    found: dict[str, dict[str, str]] = {}
    seen_names: set[str] = set()

    # 1. Start Menu .lnk shortcuts (User + System)
    start_dirs = [
        Path(os.environ.get("ProgramData", r"C:\ProgramData"))
        / "Microsoft"
        / "Windows"
        / "Start Menu"
        / "Programs",
        Path(os.environ.get("APPDATA", ""))
        / "Microsoft"
        / "Windows"
        / "Start Menu"
        / "Programs",
    ]
    for root in start_dirs:
        if not root.exists():
            continue
        try:
            for lnk in root.rglob("*.lnk"):
                stem = lnk.stem.strip()
                if not stem or _skip_shortcut_name(stem):
                    continue
                target, icon_loc = resolve_windows_shortcut(lnk)
                if target and Path(target).exists() and target.lower().endswith(".exe"):
                    if _skip_shortcut_name(Path(target).stem):
                        continue
                    key = target.lower()
                    if key not in found:
                        found[key] = {
                            "appId": target,
                            "name": stem,
                            "iconPath": icon_loc or target,
                        }
                        seen_names.add(stem.lower())
                else:
                    key = str(lnk).lower()
                    if key not in found and stem.lower() not in seen_names:
                        found[key] = {
                            "appId": str(lnk),
                            "name": stem,
                            "iconPath": icon_loc or str(lnk),
                        }
                        seen_names.add(stem.lower())
        except OSError:
            continue

    # 2. Windows Registry App Paths
    try:
        import winreg  # type: ignore[import-not-found]

        sub = r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths"
        for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            try:
                with winreg.OpenKey(hive, sub) as root_key:
                    count = winreg.QueryInfoKey(root_key)[0]
                    for idx in range(count):
                        try:
                            key_name = winreg.EnumKey(root_key, idx)
                            with winreg.OpenKey(root_key, key_name) as app_key:
                                raw_val, _ = winreg.QueryValueEx(app_key, "")
                            exe = _clean_windows_path(str(raw_val))
                            if exe and exe.lower().endswith(".exe") and Path(exe).exists():
                                norm = exe.lower()
                                disp = Path(exe).stem
                                if norm not in found and not _skip_shortcut_name(disp):
                                    found[norm] = {
                                        "appId": exe,
                                        "name": disp,
                                        "iconPath": exe,
                                    }
                                    seen_names.add(disp.lower())
                        except Exception:
                            continue
            except Exception:
                continue
    except Exception:
        pass

    # 3. Microsoft Store / UWP & Start Menu Apps (Calculator, Terminal, Settings, etc.)
    try:
        proc = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                "Get-StartApps | Select-Object Name,AppID | ConvertTo-Json -Compress",
            ],
            capture_output=True,
            text=True,
            timeout=4,
            creationflags=CREATE_NO_WINDOW,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            raw = json.loads(proc.stdout.strip())
            rows = raw if isinstance(raw, list) else [raw]
            for row in rows:
                if not isinstance(row, dict):
                    continue
                name = str(row.get("Name") or "").strip()
                app_id = str(row.get("AppID") or "").strip()
                if not name or not app_id or _skip_shortcut_name(name):
                    continue
                if name.lower() in seen_names:
                    continue
                norm = app_id.lower()
                if norm not in found:
                    found[norm] = {"appId": app_id, "name": name, "iconPath": app_id}
                    seen_names.add(name.lower())
    except Exception:
        pass

    items = list(found.values())
    _INSTALLED_APPS_CACHE["ts"] = now
    _INSTALLED_APPS_CACHE["items"] = items
    return items


class WindowsAdapter(PlatformAdapter):
    """Windows automation backend using ctypes / pywin32 / pynput / pycaw."""

    name: PlatformName = "windows"

    def send_hotkey(self, keys: list[str]) -> None:
        send_hotkey_via_pynput(keys)

    def _running_gui_windows(self) -> dict[str, dict[str, object]]:
        running: dict[str, dict[str, object]] = {}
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
                running[exe.lower()] = {"appId": exe, "name": name, "running": True}

            win32gui.EnumWindows(_enum_cb, None)
        except Exception:
            pass
        return running

    def get_running_app_ids(self) -> Optional[set[str]]:
        running = self._running_gui_windows()
        if not running:
            return set()
        ids: set[str] = set()
        for key, item in running.items():
            ids.add(key)
            name = str(item.get("name") or "").strip().lower()
            if name:
                ids.add(name)
            try:
                ids.add(Path(str(item.get("appId") or "")).stem.lower())
            except Exception:
                pass
        return ids

    def list_apps(self) -> list[dict[str, object]]:
        running = self._running_gui_windows()
        running_stems = {
            Path(str(item["appId"])).stem.lower() for item in running.values() if item.get("appId")
        }
        apps_by_id: dict[str, dict[str, object]] = dict(running)

        for entry in _scan_installed_windows_apps():
            app_id = entry["appId"]
            name = entry["name"]
            norm = app_id.lower()
            stem = Path(app_id).stem.lower() if app_id.lower().endswith(".exe") else name.lower()
            is_open = norm in running or stem in running_stems or name.lower() in running_stems
            if norm not in apps_by_id:
                apps_by_id[norm] = {
                    "appId": app_id,
                    "name": name,
                    "running": is_open,
                }
            else:
                apps_by_id[norm]["running"] = bool(apps_by_id[norm]["running"] or is_open)

        return sorted(
            apps_by_id.values(),
            key=lambda x: (not bool(x["running"]), str(x["name"]).lower()),
        )

    def switch_or_launch_app(self, app_id: str, name: Optional[str] = None) -> None:
        try:
            import win32con
            import win32gui
            import win32process
            import psutil  # type: ignore[import-not-found]

            target_hwnd: Optional[int] = None
            want_stem = (
                Path(app_id).stem.lower()
                if app_id.lower().endswith(".exe")
                else (name or app_id).lower()
            )

            def _find_cb(hwnd: int, _extra: object) -> None:
                nonlocal target_hwnd
                if target_hwnd is not None or not win32gui.IsWindowVisible(hwnd):
                    return
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                try:
                    exe = psutil.Process(pid).exe()
                    if (
                        exe.lower() == app_id.lower()
                        or Path(exe).stem.lower() == want_stem
                        or (name and Path(exe).stem.lower() == name.lower())
                    ):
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
            if "!" in app_id and not Path(app_id).exists():
                subprocess.Popen(["explorer.exe", f"shell:AppsFolder\\{app_id}"], shell=False)
                return
            if app_id.lower().endswith(".lnk") and Path(app_id).exists():
                os.startfile(app_id)  # type: ignore[attr-defined]
                return
            subprocess.Popen([app_id], shell=False)
        except Exception as exc:
            if name:
                try:
                    os.startfile(name)  # type: ignore[attr-defined]
                    return
                except Exception:
                    pass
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

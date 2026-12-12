"""Linux platform adapter with X11 support and graceful Wayland degradation."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Optional

from ._pynput_keys import press_media_key_via_pynput, send_hotkey_via_pynput, type_text_via_pynput
from .base import PlatformAdapter, PlatformError, PlatformName


def is_wayland_session() -> bool:
    """Detect whether the current Linux desktop session is running Wayland."""
    session_type = os.environ.get("XDG_SESSION_TYPE", "").strip().lower()
    if session_type == "wayland":
        return True
    return bool(os.environ.get("WAYLAND_DISPLAY"))


class LinuxAdapter(PlatformAdapter):
    """Linux automation backend (X11 via xdotool/wmctrl/pynput, pactl for audio; degrades on Wayland)."""

    name: PlatformName = "linux"

    def __init__(self) -> None:
        self.wayland = is_wayland_session()

    def capabilities(self) -> dict[str, bool]:
        return {
            "hotkey": not self.wayland,
            "apps": not self.wayland,
            "media": True,
            "system": True,
        }

    def send_hotkey(self, keys: list[str]) -> None:
        if self.wayland:
            raise PlatformError(
                "Global hotkeys cannot be injected securely on Wayland without portal/ydotool setup. "
                "Switch to an X11 session for full hotkey support."
            )
        if not keys:
            raise PlatformError("Hotkey requires at least one key")

        xdotool = shutil.which("xdotool")
        if xdotool:
            combo = "+".join(_to_xdotool_key(k) for k in keys)
            proc = subprocess.run(
                [xdotool, "key", "--clearmodifiers", combo],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if proc.returncode != 0:
                raise PlatformError(f"xdotool failed: {proc.stderr.strip() or proc.stdout.strip()}")
            return

        send_hotkey_via_pynput(keys)

    def list_apps(self) -> list[dict[str, object]]:
        apps: dict[str, dict[str, object]] = {}
        running_classes: set[str] = set()

        if not self.wayland and shutil.which("wmctrl"):
            proc = subprocess.run(["wmctrl", "-lx"], capture_output=True, text=True, timeout=5)
            for line in proc.stdout.splitlines():
                parts = line.split(None, 4)
                if len(parts) >= 3:
                    wm_class = parts[2].split(".")[0].lower()
                    running_classes.add(wm_class)

        desktop_dirs = [
            Path("/usr/share/applications"),
            Path.home() / ".local" / "share" / "applications",
        ]
        for root in desktop_dirs:
            if not root.exists():
                continue
            for file in root.glob("*.desktop"):
                name = file.stem
                try:
                    for line in file.read_text(encoding="utf-8", errors="ignore").splitlines():
                        if line.startswith("Name="):
                            name = line.split("=", 1)[1].strip()
                            break
                except Exception:
                    pass
                app_id = file.stem
                apps[app_id] = {
                    "appId": app_id,
                    "name": name,
                    "running": app_id.lower() in running_classes or name.lower() in running_classes,
                }
        return sorted(apps.values(), key=lambda x: (not bool(x["running"]), str(x["name"]).lower()))

    def switch_or_launch_app(self, app_id: str, name: Optional[str] = None) -> None:
        if not self.wayland and shutil.which("wmctrl"):
            proc = subprocess.run(["wmctrl", "-xa", app_id], capture_output=True, text=True, timeout=5)
            if proc.returncode == 0:
                return
        if shutil.which("gtk-launch"):
            proc = subprocess.run(["gtk-launch", app_id], capture_output=True, text=True, timeout=5)
            if proc.returncode == 0:
                return
        if self.wayland:
            raise PlatformError(
                "Window focus switching is restricted on Wayland; launching failed for " + repr(app_id)
            )
        try:
            subprocess.Popen([name or app_id])
        except Exception as exc:
            raise PlatformError(f"Failed to launch {app_id!r}: {exc}") from exc

    def media_control(
        self,
        command: str,
        *,
        step: int = 6,
        level: Optional[int] = None,
    ) -> None:
        if command in {"play_pause", "next", "previous"}:
            if shutil.which("playerctl"):
                p_cmd = {"play_pause": "play-pause", "next": "next", "previous": "previous"}[command]
                subprocess.run(["playerctl", p_cmd], check=True, timeout=5)
                return
            press_media_key_via_pynput(command)
            return

        pactl = shutil.which("pactl")
        if not pactl:
            raise PlatformError("pactl is required for volume control on Linux")

        if command == "volume_up":
            subprocess.run([pactl, "set-sink-volume", "@DEFAULT_SINK@", f"+{max(1, step)}%"], check=True, timeout=5)
            return
        if command == "volume_down":
            subprocess.run([pactl, "set-sink-volume", "@DEFAULT_SINK@", f"-{max(1, step)}%"], check=True, timeout=5)
            return
        if command == "volume_mute":
            subprocess.run([pactl, "set-sink-mute", "@DEFAULT_SINK@", "toggle"], check=True, timeout=5)
            return
        if command == "set_volume":
            if level is None:
                raise PlatformError("set_volume requires 'level'")
            clamped = max(0, min(100, int(level)))
            subprocess.run([pactl, "set-sink-volume", "@DEFAULT_SINK@", f"{clamped}%"], check=True, timeout=5)
            return

        raise PlatformError(f"Unsupported media command: {command!r}")

    def type_text(self, text: str, *, paste: bool = False) -> None:
        if self.wayland:
            raise PlatformError("Typing text globally is restricted on Wayland.")
        if paste:
            if shutil.which("xclip"):
                subprocess.run(["xclip", "-selection", "clipboard"], input=text, text=True, check=True, timeout=5)
                self.send_hotkey(["ctrl", "v"])
                return
            raise PlatformError("xclip is required to paste snippets on X11")
        type_text_via_pynput(text)

    def open_target(
        self,
        target: str,
        *,
        browser: Optional[str] = None,
        reuse_tab: bool = True,
    ) -> None:
        _ = reuse_tab
        cmd = [browser, target] if browser else ["xdg-open", target]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=8)
        if proc.returncode != 0:
            raise PlatformError(proc.stderr.strip() or f"{cmd[0]} failed for {target!r}")

    def system_action(self, command: str) -> None:
        if command == "lock_screen":
            subprocess.run(["loginctl", "lock-session"], check=True, timeout=5)
            return
        if command == "sleep":
            subprocess.run(["systemctl", "suspend"], check=True, timeout=5)
            return
        if command == "show_desktop":
            if self.wayland or not shutil.which("wmctrl"):
                raise PlatformError("Show desktop requires wmctrl on X11")
            subprocess.run(["wmctrl", "-k", "on"], check=True, timeout=5)
            return
        if command == "toggle_mic":
            pactl = shutil.which("pactl")
            if not pactl:
                raise PlatformError("pactl required for toggle_mic")
            subprocess.run([pactl, "set-source-mute", "@DEFAULT_SOURCE@", "toggle"], check=True, timeout=5)
            return
        if command == "screenshot":
            for tool in (["gnome-screenshot", "-a"], ["flameshot", "gui"], ["xfce4-screenshooter", "-r"]):
                if shutil.which(tool[0]):
                    subprocess.Popen(tool)
                    return
            raise PlatformError("No supported screenshot utility found (gnome-screenshot/flameshot)")
        raise PlatformError(f"Unsupported Linux system command: {command!r}")

    def get_state(self, source: str) -> Optional[bool]:
        pactl = shutil.which("pactl")
        if source == "speaker_mute" and pactl:
            proc = subprocess.run([pactl, "get-sink-mute", "@DEFAULT_SINK@"], capture_output=True, text=True, timeout=3)
            if proc.returncode == 0:
                return "yes" in proc.stdout.lower()

        if source == "mic_mute" and pactl:
            proc = subprocess.run([pactl, "get-source-mute", "@DEFAULT_SOURCE@"], capture_output=True, text=True, timeout=3)
            if proc.returncode == 0:
                return "yes" in proc.stdout.lower()

        gsettings = shutil.which("gsettings")
        if source == "dark_mode" and gsettings:
            proc = subprocess.run(
                [gsettings, "get", "org.gnome.desktop.interface", "color-scheme"],
                capture_output=True,
                text=True,
                timeout=3,
            )
            if proc.returncode == 0:
                return "prefer-dark" in proc.stdout.lower()

        if source == "dnd" and gsettings:
            proc = subprocess.run(
                [gsettings, "get", "org.gnome.desktop.notifications", "show-banners"],
                capture_output=True,
                text=True,
                timeout=3,
            )
            if proc.returncode == 0:
                return proc.stdout.strip().lower() == "false"

        return None

    def set_state(self, source: str, active: bool) -> bool:
        pactl = shutil.which("pactl")
        if source == "speaker_mute" and pactl:
            subprocess.run([pactl, "set-sink-mute", "@DEFAULT_SINK@", "1" if active else "0"], check=True, timeout=5)
            return True
        if source == "mic_mute" and pactl:
            subprocess.run([pactl, "set-source-mute", "@DEFAULT_SOURCE@", "1" if active else "0"], check=True, timeout=5)
            return True

        gsettings = shutil.which("gsettings")
        if source == "dark_mode" and gsettings:
            scheme = "prefer-dark" if active else "default"
            subprocess.run([gsettings, "set", "org.gnome.desktop.interface", "color-scheme", scheme], check=True, timeout=5)
            return True
        if source == "dnd" and gsettings:
            show = "false" if active else "true"
            subprocess.run([gsettings, "set", "org.gnome.desktop.notifications", "show-banners", show], check=True, timeout=5)
            return True

        return False

    def get_foreground_app(self) -> Optional[dict[str, str]]:
        if self.wayland:
            return None
        xdotool = shutil.which("xdotool")
        if not xdotool:
            return None
        try:
            wid_proc = subprocess.run([xdotool, "getactivewindow"], capture_output=True, text=True, timeout=2)
            if wid_proc.returncode != 0:
                return None
            wid = wid_proc.stdout.strip()
            name_proc = subprocess.run([xdotool, "getwindowname", wid], capture_output=True, text=True, timeout=2)
            title = name_proc.stdout.strip()
            cls_proc = subprocess.run([xdotool, "getwindowclassname", wid], capture_output=True, text=True, timeout=2)
            app_id = cls_proc.stdout.strip() or title
            if app_id:
                return {"appId": app_id, "title": title or app_id}
        except Exception:
            pass
        return None


def _to_xdotool_key(raw: str) -> str:
    mapping = {
        "ctrl": "ctrl",
        "control": "ctrl",
        "shift": "shift",
        "alt": "alt",
        "super": "super",
        "win": "super",
        "cmd": "super",
        "enter": "Return",
        "return": "Return",
        "esc": "Escape",
        "escape": "Escape",
        "space": "space",
        "tab": "Tab",
        "backspace": "BackSpace",
        "delete": "Delete",
    }
    norm = raw.strip().lower()
    return mapping.get(norm, raw.strip())

"""Curated Quick Starter Templates and showcase presets for Mobile Stream Deck."""

from __future__ import annotations

import sys
import uuid
from typing import Any

from .config import (
    CURRENT_SCHEMA_VERSION,
    ActionSpec,
    ButtonColors,
    ButtonConfig,
    ButtonIcon,
    DeckConfig,
    GridPosition,
    PageConfig,
    ProfileConfig,
    ToggleSpec,
    ToggleStateSpec,
)


def _mod_for(platform_name: str) -> str:
    return "cmd" if platform_name == "macos" else "ctrl"


def _screenshot_keys_for(platform_name: str) -> list[str]:
    if platform_name == "macos":
        return ["cmd", "shift", "4"]
    return ["win", "shift", "s"]


def _platform_apps(platform_name: str) -> list[tuple[str, str, str, str]]:
    if platform_name == "macos":
        return [
            ("btn-app-chrome", "Chrome", "com.google.Chrome", "public"),
            ("btn-app-vscode", "VS Code", "com.microsoft.VSCode", "code"),
            ("btn-app-spotify", "Spotify", "com.spotify.client", "music_note"),
            ("btn-app-finder", "Finder", "com.apple.finder", "folder"),
        ]
    if platform_name == "windows":
        return [
            ("btn-app-chrome", "Chrome", "chrome.exe", "public"),
            ("btn-app-vscode", "VS Code", "Code.exe", "code"),
            ("btn-app-spotify", "Spotify", "Spotify.exe", "music_note"),
            ("btn-app-explorer", "Explorer", "explorer.exe", "folder"),
        ]
    return [
        ("btn-app-chrome", "Chrome", "google-chrome", "public"),
        ("btn-app-vscode", "VS Code", "code", "code"),
        ("btn-app-spotify", "Spotify", "spotify", "music_note"),
        ("btn-app-files", "Files", "org.gnome.Nautilus", "folder"),
    ]


def _uid(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


def _hotkey_grid(
    specs: list[tuple[int, int, str, str, str, list[str]]],
) -> list[ButtonConfig]:
    """Build a grid of hotkey ButtonConfig objects from compact tuple specs."""
    return [
        ButtonConfig(
            id=_uid("hk"),
            position=GridPosition(row=row, col=col),
            label=label,
            icon=ButtonIcon(kind="material", value=icon),
            colors=ButtonColors(background="#1b1e24", text=color),
            action=ActionSpec(type="hotkey", params={"keys": keys}),
        )
        for row, col, label, icon, color, keys in specs
    ]


def _essentials_buttons(platform_name: str, *, stable_ids: bool = False) -> list[ButtonConfig]:
    mod = _mod_for(platform_name)
    screenshot_keys = _screenshot_keys_for(platform_name)
    bid = (lambda fixed, pfx: fixed) if stable_ids else (lambda _fixed, pfx: _uid(pfx))

    buttons: list[ButtonConfig] = []
    for col, (fixed_id, label, app_id, icon_name) in enumerate(_platform_apps(platform_name)):
        buttons.append(
            ButtonConfig(
                id=bid(fixed_id, "app"),
                position=GridPosition(row=0, col=col),
                label=label,
                icon=ButtonIcon(kind="material", value=icon_name),
                colors=ButtonColors(background="#1b1e24", text="#eceef2"),
                action=ActionSpec(type="switch_app", params={"appId": app_id, "name": label}),
            )
        )
    buttons.extend(
        [
            ButtonConfig(
                id=bid("btn-lock", "lock"),
                position=GridPosition(row=0, col=4),
                label="Lock Screen",
                icon=ButtonIcon(kind="material", value="lock"),
                colors=ButtonColors(background="#1b1e24", text="#ff8a3d"),
                action=ActionSpec(type="system", params={"command": "lock_screen"}),
            ),
            ButtonConfig(
                id=bid("btn-copy", "copy"),
                position=GridPosition(row=1, col=0),
                label="Copy",
                icon=ButtonIcon(kind="material", value="content_copy"),
                colors=ButtonColors(background="#1b1e24", text="#8b7cf6"),
                action=ActionSpec(type="hotkey", params={"keys": [mod, "c"]}),
            ),
            ButtonConfig(
                id=bid("btn-paste", "paste"),
                position=GridPosition(row=1, col=1),
                label="Paste",
                icon=ButtonIcon(kind="material", value="content_paste"),
                colors=ButtonColors(background="#1b1e24", text="#8b7cf6"),
                action=ActionSpec(type="hotkey", params={"keys": [mod, "v"]}),
            ),
            ButtonConfig(
                id=bid("btn-undo", "undo"),
                position=GridPosition(row=1, col=2),
                label="Undo",
                icon=ButtonIcon(kind="material", value="undo"),
                colors=ButtonColors(background="#1b1e24", text="#8b7cf6"),
                action=ActionSpec(type="hotkey", params={"keys": [mod, "z"]}),
            ),
            ButtonConfig(
                id=bid("btn-screenshot", "shot"),
                position=GridPosition(row=1, col=3),
                label="Screenshot",
                icon=ButtonIcon(kind="material", value="screenshot_monitor"),
                colors=ButtonColors(background="#1b1e24", text="#8b7cf6"),
                action=ActionSpec(type="hotkey", params={"keys": screenshot_keys}),
            ),
            ButtonConfig(
                id=bid("btn-mic-mute", "mic"),
                position=GridPosition(row=1, col=4),
                label="Mic Live",
                icon=ButtonIcon(kind="material", value="mic"),
                colors=ButtonColors(background="#1b1e24", text="#8f95a1"),
                action=ActionSpec(type="toggle_state", params={"source": "mic_mute"}),
                toggle=ToggleSpec(
                    stateSource="mic_mute",
                    offState=ToggleStateSpec(
                        label="Mic Live",
                        icon=ButtonIcon(kind="material", value="mic"),
                        colors=ButtonColors(background="#1b1e24", text="#8f95a1"),
                        action=ActionSpec(type="toggle_state", params={"source": "mic_mute", "active": False}),
                    ),
                    onState=ToggleStateSpec(
                        label="Mic Muted",
                        icon=ButtonIcon(kind="material", value="mic_off"),
                        colors=ButtonColors(background="#1b1e24", text="#f2545b"),
                        action=ActionSpec(type="toggle_state", params={"source": "mic_mute", "active": True}),
                    ),
                ),
            ),
            ButtonConfig(
                id=bid("btn-play-pause", "play"),
                position=GridPosition(row=2, col=0),
                label="Play / Pause",
                icon=ButtonIcon(kind="material", value="play_arrow"),
                colors=ButtonColors(background="#1b1e24", text="#ef6fae"),
                action=ActionSpec(type="media", params={"command": "play_pause"}),
            ),
            ButtonConfig(
                id=bid("btn-next", "next"),
                position=GridPosition(row=2, col=1),
                label="Next Track",
                icon=ButtonIcon(kind="material", value="skip_next"),
                colors=ButtonColors(background="#1b1e24", text="#ef6fae"),
                action=ActionSpec(type="media", params={"command": "next"}),
            ),
            ButtonConfig(
                id=bid("btn-vol-down", "voldn"),
                position=GridPosition(row=2, col=2),
                label="Vol -",
                icon=ButtonIcon(kind="material", value="volume_down"),
                colors=ButtonColors(background="#1b1e24", text="#ef6fae"),
                action=ActionSpec(type="media", params={"command": "volume_down", "step": 6}),
            ),
            ButtonConfig(
                id=bid("btn-vol-up", "volup"),
                position=GridPosition(row=2, col=3),
                label="Vol +",
                icon=ButtonIcon(kind="material", value="volume_up"),
                colors=ButtonColors(background="#1b1e24", text="#ef6fae"),
                action=ActionSpec(type="media", params={"command": "volume_up", "step": 6}),
            ),
            ButtonConfig(
                id=bid("btn-dnd", "dnd"),
                position=GridPosition(row=2, col=4),
                label="DND Off",
                icon=ButtonIcon(kind="material", value="notifications"),
                colors=ButtonColors(background="#1b1e24", text="#8f95a1"),
                action=ActionSpec(type="toggle_state", params={"source": "dnd"}),
                toggle=ToggleSpec(
                    stateSource="dnd",
                    offState=ToggleStateSpec(
                        label="DND Off",
                        icon=ButtonIcon(kind="material", value="notifications"),
                        colors=ButtonColors(background="#1b1e24", text="#8f95a1"),
                        action=ActionSpec(type="toggle_state", params={"source": "dnd", "active": False}),
                    ),
                    onState=ToggleStateSpec(
                        label="DND On",
                        icon=ButtonIcon(kind="material", value="do_not_disturb_on"),
                        colors=ButtonColors(background="#1b1e24", text="#f5b33d"),
                        action=ActionSpec(type="toggle_state", params={"source": "dnd", "active": True}),
                    ),
                ),
            ),
        ]
    )
    return buttons


def create_starter_config() -> DeckConfig:
    """Create the full showcase deck config (used by templates and legacy test suites)."""
    platform_name = (
        "macos"
        if sys.platform == "darwin"
        else ("windows" if sys.platform == "win32" else "linux")
    )
    mod = _mod_for(platform_name)
    buttons = _essentials_buttons(platform_name, stable_ids=True)

    extras_buttons = [
        ButtonConfig(
            id="btn-vol-slider",
            position=GridPosition(row=0, col=0),
            label="Volume",
            icon=ButtonIcon(kind="material", value="tune"),
            colors=ButtonColors(background="#1b1e24", text="#ff8a3d"),
            action=ActionSpec(type="media", params={"command": "set_volume", "level": 50}),
        ),
        ButtonConfig(
            id="btn-vol-mute",
            position=GridPosition(row=0, col=1),
            label="Speakers",
            icon=ButtonIcon(kind="material", value="volume_up"),
            colors=ButtonColors(background="#1b1e24", text="#8f95a1"),
            action=ActionSpec(type="toggle_state", params={"source": "speaker_mute"}),
            toggle=ToggleSpec(
                stateSource="speaker_mute",
                offState=ToggleStateSpec(
                    label="Speakers",
                    icon=ButtonIcon(kind="material", value="volume_up"),
                    colors=ButtonColors(background="#1b1e24", text="#8f95a1"),
                    action=ActionSpec(type="toggle_state", params={"source": "speaker_mute", "active": False}),
                ),
                onState=ToggleStateSpec(
                    label="Muted",
                    icon=ButtonIcon(kind="material", value="volume_off"),
                    colors=ButtonColors(background="#1b1e24", text="#f2545b"),
                    action=ActionSpec(type="toggle_state", params={"source": "speaker_mute", "active": True}),
                ),
            ),
        ),
        ButtonConfig(
            id="btn-dark-mode",
            position=GridPosition(row=0, col=2),
            label="Light Mode",
            icon=ButtonIcon(kind="material", value="light_mode"),
            colors=ButtonColors(background="#1b1e24", text="#8f95a1"),
            action=ActionSpec(type="toggle_state", params={"source": "dark_mode"}),
            toggle=ToggleSpec(
                stateSource="dark_mode",
                offState=ToggleStateSpec(
                    label="Light Mode",
                    icon=ButtonIcon(kind="material", value="light_mode"),
                    colors=ButtonColors(background="#1b1e24", text="#8f95a1"),
                    action=ActionSpec(type="toggle_state", params={"source": "dark_mode", "active": False}),
                ),
                onState=ToggleStateSpec(
                    label="Dark Mode",
                    icon=ButtonIcon(kind="material", value="dark_mode"),
                    colors=ButtonColors(background="#1b1e24", text="#4c9dff"),
                    action=ActionSpec(type="toggle_state", params={"source": "dark_mode", "active": True}),
                ),
            ),
        ),
        ButtonConfig(
            id="btn-macro-standup",
            position=GridPosition(row=0, col=3),
            label="Focus Macro",
            icon=ButtonIcon(kind="material", value="bolt"),
            colors=ButtonColors(background="#1b1e24", text="#e8c547"),
            action=ActionSpec(
                type="macro",
                params={
                    "steps": [
                        {"action": {"type": "toggle_state", "params": {"source": "dnd", "active": True}}, "delayMs": 250},
                        {"action": {"type": "media", "params": {"command": "set_volume", "level": 30}}},
                    ]
                },
            ),
        ),
        ButtonConfig(
            id="btn-folder-utils",
            position=GridPosition(row=0, col=4),
            label="Quick Links",
            icon=ButtonIcon(kind="material", value="folder"),
            colors=ButtonColors(background="#1b1e24", text="#c9a86a"),
            action=ActionSpec(
                type="folder",
                params={
                    "title": "Quick Links",
                    "rows": 3,
                    "cols": 5,
                    "buttons": [
                        ButtonConfig(
                            id="btn-open-github",
                            position=GridPosition(row=0, col=0),
                            label="GitHub",
                            icon=ButtonIcon(kind="material", value="open_in_new"),
                            colors=ButtonColors(background="#1b1e24", text="#4c9dff"),
                            action=ActionSpec(type="open_target", params={"target": "https://github.com"}),
                        ).model_dump(),
                        ButtonConfig(
                            id="btn-type-lgtm",
                            position=GridPosition(row=0, col=1),
                            label="LGTM",
                            icon=ButtonIcon(kind="material", value="chat"),
                            colors=ButtonColors(background="#1b1e24", text="#2fc6b5"),
                            action=ActionSpec(type="type_text", params={"text": "LGTM! 🚀", "paste": True}),
                        ).model_dump(),
                    ],
                },
            ),
        ),
        ButtonConfig(
            id="btn-live-clock",
            position=GridPosition(row=1, col=0),
            label="Local time",
            icon=ButtonIcon(kind="material", value="schedule"),
            colors=ButtonColors(background="#1b1e24", text="#eceef2"),
            action=ActionSpec(type="live_info", params={"metric": "clock"}),
        ),
        ButtonConfig(
            id="btn-live-cpu",
            position=GridPosition(row=1, col=1),
            label="CPU",
            icon=ButtonIcon(kind="material", value="memory"),
            colors=ButtonColors(background="#1b1e24", text="#34d27b"),
            action=ActionSpec(type="live_info", params={"metric": "cpu"}),
        ),
        ButtonConfig(
            id="btn-live-ram",
            position=GridPosition(row=1, col=2),
            label="RAM",
            icon=ButtonIcon(kind="material", value="storage"),
            colors=ButtonColors(background="#1b1e24", text="#f5b33d"),
            action=ActionSpec(type="live_info", params={"metric": "ram"}),
        ),
    ]

    vscode_id = (
        "com.microsoft.VSCode"
        if platform_name == "macos"
        else ("Code.exe" if platform_name == "windows" else "code")
    )
    coding_buttons = [
        ButtonConfig(
            id="btn-code-palette",
            position=GridPosition(row=0, col=0),
            label="Palette",
            icon=ButtonIcon(kind="material", value="terminal"),
            colors=ButtonColors(background="#1b1e24", text="#8b7cf6"),
            action=ActionSpec(type="hotkey", params={"keys": [mod, "shift", "p"]}),
        ),
        ButtonConfig(
            id="btn-code-save",
            position=GridPosition(row=0, col=1),
            label="Save All",
            icon=ButtonIcon(kind="material", value="save"),
            colors=ButtonColors(background="#1b1e24", text="#8b7cf6"),
            action=ActionSpec(
                type="hotkey",
                params={"keys": [mod, "alt", "s"] if platform_name == "macos" else [mod, "k", "s"]},
            ),
        ),
        ButtonConfig(
            id="btn-code-comment",
            position=GridPosition(row=0, col=2),
            label="Comment",
            icon=ButtonIcon(kind="material", value="code"),
            colors=ButtonColors(background="#1b1e24", text="#8b7cf6"),
            action=ActionSpec(type="hotkey", params={"keys": [mod, "/"]}),
        ),
        ButtonConfig(
            id="btn-code-finder",
            position=GridPosition(row=0, col=3),
            label="Quick Open",
            icon=ButtonIcon(kind="material", value="search"),
            colors=ButtonColors(background="#1b1e24", text="#8b7cf6"),
            action=ActionSpec(type="hotkey", params={"keys": [mod, "p"]}),
        ),
        ButtonConfig(
            id="btn-code-back-profile",
            position=GridPosition(row=0, col=4),
            label="Starter",
            icon=ButtonIcon(kind="material", value="home"),
            colors=ButtonColors(background="#1b1e24", text="#4c9dff"),
            action=ActionSpec(type="page_switch", params={"profileId": "default"}),
        ),
    ]

    return DeckConfig(
        schemaVersion=CURRENT_SCHEMA_VERSION,
        activeProfileId="default",
        profiles=[
            ProfileConfig(
                id="default",
                name="Starter",
                pages=[
                    PageConfig(id="page-main", name="Main", rows=3, cols=5, buttons=buttons),
                    PageConfig(id="page-extras", name="Extras", rows=3, cols=5, buttons=extras_buttons),
                ],
            ),
            ProfileConfig(
                id="coding",
                name="Coding",
                linkedAppIds=[vscode_id],
                pages=[
                    PageConfig(id="page-coding-main", name="VS Code", rows=3, cols=5, buttons=coding_buttons)
                ],
            ),
        ],
    )


def get_starter_templates(
    platform_name: str | None = None,
    installed_apps: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Build Quick Starter Templates tailored to the host OS and optionally installed apps."""
    os_name = platform_name or (
        "macos"
        if sys.platform == "darwin"
        else ("windows" if sys.platform == "win32" else "linux")
    )
    mod = _mod_for(os_name)
    shot = _screenshot_keys_for(os_name)
    vscode_id = (
        "com.microsoft.VSCode"
        if os_name == "macos"
        else ("Code.exe" if os_name == "windows" else "code")
    )
    terminal_id = (
        "com.apple.Terminal"
        if os_name == "macos"
        else ("wt.exe" if os_name == "windows" else "org.gnome.Terminal")
    )
    spotify_id = (
        "com.spotify.client"
        if os_name == "macos"
        else ("Spotify.exe" if os_name == "windows" else "spotify")
    )

    # Dynamic Installed Apps Dock (up to 18 slots = 3x6, running first)
    app_buttons: list[ButtonConfig] = []
    if installed_apps:
        ordered = sorted(installed_apps, key=lambda a: (not bool(a.get("running")), str(a.get("name", "")).lower()))
        for idx, app in enumerate(ordered[:18]):
            app_id = str(app.get("appId") or "").strip()
            app_name = str(app.get("name") or app_id).strip()
            if not app_id:
                continue
            app_buttons.append(
                ButtonConfig(
                    id=_uid("app"),
                    position=GridPosition(row=idx // 6, col=idx % 6),
                    label=app_name,
                    icon=ButtonIcon(kind="material", value="apps"),
                    colors=ButtonColors(background="#1b1e24", text="#eceef2"),
                    action=ActionSpec(type="switch_app", params={"appId": app_id, "name": app_name}),
                )
            )
    if not app_buttons:
        for idx, (_fid, label, app_id, icon_name) in enumerate(_platform_apps(os_name)):
            app_buttons.append(
                ButtonConfig(
                    id=_uid("app"),
                    position=GridPosition(row=0, col=idx),
                    label=label,
                    icon=ButtonIcon(kind="material", value=icon_name),
                    colors=ButtonColors(background="#1b1e24", text="#eceef2"),
                    action=ActionSpec(type="switch_app", params={"appId": app_id, "name": label}),
                )
            )

    essentials = _essentials_buttons(os_name, stable_ids=False)

    media_buttons = [
        ButtonConfig(
            id=_uid("app"),
            position=GridPosition(row=0, col=0),
            label="Spotify",
            icon=ButtonIcon(kind="material", value="music_note"),
            colors=ButtonColors(background="#1b1e24", text="#eceef2"),
            action=ActionSpec(type="switch_app", params={"appId": spotify_id, "name": "Spotify"}),
        ),
        ButtonConfig(
            id=_uid("prev"),
            position=GridPosition(row=0, col=1),
            label="Previous",
            icon=ButtonIcon(kind="material", value="skip_previous"),
            colors=ButtonColors(background="#1b1e24", text="#ef6fae"),
            action=ActionSpec(type="media", params={"command": "previous"}),
        ),
        ButtonConfig(
            id=_uid("play"),
            position=GridPosition(row=0, col=2),
            label="Play / Pause",
            icon=ButtonIcon(kind="material", value="play_arrow"),
            colors=ButtonColors(background="#1b1e24", text="#ef6fae"),
            action=ActionSpec(type="media", params={"command": "play_pause"}),
        ),
        ButtonConfig(
            id=_uid("next"),
            position=GridPosition(row=0, col=3),
            label="Next",
            icon=ButtonIcon(kind="material", value="skip_next"),
            colors=ButtonColors(background="#1b1e24", text="#ef6fae"),
            action=ActionSpec(type="media", params={"command": "next"}),
        ),
        ButtonConfig(
            id=_uid("volset"),
            position=GridPosition(row=0, col=4),
            label="Volume",
            icon=ButtonIcon(kind="material", value="tune"),
            colors=ButtonColors(background="#1b1e24", text="#ef6fae"),
            action=ActionSpec(type="media", params={"command": "set_volume", "level": 50}),
        ),
        ButtonConfig(
            id=_uid("voldn"),
            position=GridPosition(row=1, col=0),
            label="Vol -",
            icon=ButtonIcon(kind="material", value="volume_down"),
            colors=ButtonColors(background="#1b1e24", text="#ef6fae"),
            action=ActionSpec(type="media", params={"command": "volume_down", "step": 6}),
        ),
        ButtonConfig(
            id=_uid("volup"),
            position=GridPosition(row=1, col=1),
            label="Vol +",
            icon=ButtonIcon(kind="material", value="volume_up"),
            colors=ButtonColors(background="#1b1e24", text="#ef6fae"),
            action=ActionSpec(type="media", params={"command": "volume_up", "step": 6}),
        ),
        ButtonConfig(
            id=_uid("spkmute"),
            position=GridPosition(row=1, col=2),
            label="Speakers",
            icon=ButtonIcon(kind="material", value="volume_up"),
            colors=ButtonColors(background="#1b1e24", text="#8f95a1"),
            action=ActionSpec(type="toggle_state", params={"source": "speaker_mute"}),
            toggle=ToggleSpec(
                stateSource="speaker_mute",
                offState=ToggleStateSpec(
                    label="Speakers",
                    icon=ButtonIcon(kind="material", value="volume_up"),
                    colors=ButtonColors(background="#1b1e24", text="#8f95a1"),
                    action=ActionSpec(type="toggle_state", params={"source": "speaker_mute", "active": False}),
                ),
                onState=ToggleStateSpec(
                    label="Muted",
                    icon=ButtonIcon(kind="material", value="volume_off"),
                    colors=ButtonColors(background="#1b1e24", text="#f2545b"),
                    action=ActionSpec(type="toggle_state", params={"source": "speaker_mute", "active": True}),
                ),
            ),
        ),
        ButtonConfig(
            id=_uid("mic"),
            position=GridPosition(row=1, col=3),
            label="Mic Live",
            icon=ButtonIcon(kind="material", value="mic"),
            colors=ButtonColors(background="#1b1e24", text="#8f95a1"),
            action=ActionSpec(type="toggle_state", params={"source": "mic_mute"}),
            toggle=ToggleSpec(
                stateSource="mic_mute",
                offState=ToggleStateSpec(
                    label="Mic Live",
                    icon=ButtonIcon(kind="material", value="mic"),
                    colors=ButtonColors(background="#1b1e24", text="#8f95a1"),
                    action=ActionSpec(type="toggle_state", params={"source": "mic_mute", "active": False}),
                ),
                onState=ToggleStateSpec(
                    label="Mic Muted",
                    icon=ButtonIcon(kind="material", value="mic_off"),
                    colors=ButtonColors(background="#1b1e24", text="#f2545b"),
                    action=ActionSpec(type="toggle_state", params={"source": "mic_mute", "active": True}),
                ),
            ),
        ),
        ButtonConfig(
            id=_uid("dnd"),
            position=GridPosition(row=1, col=4),
            label="DND Off",
            icon=ButtonIcon(kind="material", value="notifications"),
            colors=ButtonColors(background="#1b1e24", text="#8f95a1"),
            action=ActionSpec(type="toggle_state", params={"source": "dnd"}),
            toggle=ToggleSpec(
                stateSource="dnd",
                offState=ToggleStateSpec(
                    label="DND Off",
                    icon=ButtonIcon(kind="material", value="notifications"),
                    colors=ButtonColors(background="#1b1e24", text="#8f95a1"),
                    action=ActionSpec(type="toggle_state", params={"source": "dnd", "active": False}),
                ),
                onState=ToggleStateSpec(
                    label="DND On",
                    icon=ButtonIcon(kind="material", value="do_not_disturb_on"),
                    colors=ButtonColors(background="#1b1e24", text="#f5b33d"),
                    action=ActionSpec(type="toggle_state", params={"source": "dnd", "active": True}),
                ),
            ),
        ),
        ButtonConfig(
            id=_uid("nowplaying"),
            position=GridPosition(row=2, col=0),
            label="Now Playing",
            icon=ButtonIcon(kind="material", value="music_note"),
            colors=ButtonColors(background="#1b1e24", text="#1db954"),
            action=ActionSpec(type="live_info", params={"metric": "now_playing"}),
        ),
        ButtonConfig(
            id=_uid("focus"),
            position=GridPosition(row=2, col=1),
            label="Focus Macro",
            icon=ButtonIcon(kind="material", value="bolt"),
            colors=ButtonColors(background="#1b1e24", text="#e8c547"),
            action=ActionSpec(
                type="macro",
                params={
                    "steps": [
                        {"action": {"type": "toggle_state", "params": {"source": "dnd", "active": True}}, "delayMs": 250},
                        {"action": {"type": "media", "params": {"command": "set_volume", "level": 30}}},
                    ]
                },
            ),
        ),
    ]

    coding_buttons = [
        ButtonConfig(
            id=_uid("vscode"),
            position=GridPosition(row=0, col=0),
            label="VS Code",
            icon=ButtonIcon(kind="material", value="code"),
            colors=ButtonColors(background="#1b1e24", text="#eceef2"),
            action=ActionSpec(type="switch_app", params={"appId": vscode_id, "name": "VS Code"}),
        ),
        ButtonConfig(
            id=_uid("term"),
            position=GridPosition(row=0, col=1),
            label="Terminal",
            icon=ButtonIcon(kind="material", value="terminal"),
            colors=ButtonColors(background="#1b1e24", text="#eceef2"),
            action=ActionSpec(type="switch_app", params={"appId": terminal_id, "name": "Terminal"}),
        ),
        ButtonConfig(
            id=_uid("pal"),
            position=GridPosition(row=0, col=2),
            label="Palette",
            icon=ButtonIcon(kind="material", value="terminal"),
            colors=ButtonColors(background="#1b1e24", text="#8b7cf6"),
            action=ActionSpec(type="hotkey", params={"keys": [mod, "shift", "p"]}),
        ),
        ButtonConfig(
            id=_uid("qopen"),
            position=GridPosition(row=0, col=3),
            label="Quick Open",
            icon=ButtonIcon(kind="material", value="search"),
            colors=ButtonColors(background="#1b1e24", text="#8b7cf6"),
            action=ActionSpec(type="hotkey", params={"keys": [mod, "p"]}),
        ),
        ButtonConfig(
            id=_uid("saveall"),
            position=GridPosition(row=0, col=4),
            label="Save All",
            icon=ButtonIcon(kind="material", value="save"),
            colors=ButtonColors(background="#1b1e24", text="#8b7cf6"),
            action=ActionSpec(
                type="hotkey",
                params={"keys": [mod, "alt", "s"] if os_name == "macos" else [mod, "k", "s"]},
            ),
        ),
        ButtonConfig(
            id=_uid("comment"),
            position=GridPosition(row=1, col=0),
            label="Comment",
            icon=ButtonIcon(kind="material", value="code"),
            colors=ButtonColors(background="#1b1e24", text="#8b7cf6"),
            action=ActionSpec(type="hotkey", params={"keys": [mod, "/"]}),
        ),
        ButtonConfig(
            id=_uid("find"),
            position=GridPosition(row=1, col=1),
            label="Find Files",
            icon=ButtonIcon(kind="material", value="find_in_page"),
            colors=ButtonColors(background="#1b1e24", text="#8b7cf6"),
            action=ActionSpec(type="hotkey", params={"keys": [mod, "shift", "f"]}),
        ),
        ButtonConfig(
            id=_uid("copy"),
            position=GridPosition(row=1, col=2),
            label="Copy",
            icon=ButtonIcon(kind="material", value="content_copy"),
            colors=ButtonColors(background="#1b1e24", text="#8b7cf6"),
            action=ActionSpec(type="hotkey", params={"keys": [mod, "c"]}),
        ),
        ButtonConfig(
            id=_uid("paste"),
            position=GridPosition(row=1, col=3),
            label="Paste",
            icon=ButtonIcon(kind="material", value="content_paste"),
            colors=ButtonColors(background="#1b1e24", text="#8b7cf6"),
            action=ActionSpec(type="hotkey", params={"keys": [mod, "v"]}),
        ),
        ButtonConfig(
            id=_uid("undo"),
            position=GridPosition(row=1, col=4),
            label="Undo",
            icon=ButtonIcon(kind="material", value="undo"),
            colors=ButtonColors(background="#1b1e24", text="#8b7cf6"),
            action=ActionSpec(type="hotkey", params={"keys": [mod, "z"]}),
        ),
        ButtonConfig(
            id=_uid("gh"),
            position=GridPosition(row=2, col=0),
            label="GitHub",
            icon=ButtonIcon(kind="material", value="open_in_new"),
            colors=ButtonColors(background="#1b1e24", text="#4c9dff"),
            action=ActionSpec(type="open_target", params={"target": "https://github.com"}),
        ),
        ButtonConfig(
            id=_uid("lgtm"),
            position=GridPosition(row=2, col=1),
            label="LGTM",
            icon=ButtonIcon(kind="material", value="chat"),
            colors=ButtonColors(background="#1b1e24", text="#2fc6b5"),
            action=ActionSpec(type="type_text", params={"text": "LGTM! 🚀", "paste": True}),
        ),
        ButtonConfig(
            id=_uid("cpu"),
            position=GridPosition(row=2, col=2),
            label="CPU",
            icon=ButtonIcon(kind="material", value="memory"),
            colors=ButtonColors(background="#1b1e24", text="#34d27b"),
            action=ActionSpec(type="live_info", params={"metric": "cpu"}),
        ),
        ButtonConfig(
            id=_uid("ram"),
            position=GridPosition(row=2, col=3),
            label="RAM",
            icon=ButtonIcon(kind="material", value="storage"),
            colors=ButtonColors(background="#1b1e24", text="#f5b33d"),
            action=ActionSpec(type="live_info", params={"metric": "ram"}),
        ),
        ButtonConfig(
            id=_uid("clock"),
            position=GridPosition(row=2, col=4),
            label="Clock",
            icon=ButtonIcon(kind="material", value="schedule"),
            colors=ButtonColors(background="#1b1e24", text="#eceef2"),
            action=ActionSpec(type="live_info", params={"metric": "clock"}),
        ),
    ]

    productivity_buttons = [
        ButtonConfig(
            id=_uid("copy"),
            position=GridPosition(row=0, col=0),
            label="Copy",
            icon=ButtonIcon(kind="material", value="content_copy"),
            colors=ButtonColors(background="#1b1e24", text="#8b7cf6"),
            action=ActionSpec(type="hotkey", params={"keys": [mod, "c"]}),
        ),
        ButtonConfig(
            id=_uid("cut"),
            position=GridPosition(row=0, col=1),
            label="Cut",
            icon=ButtonIcon(kind="material", value="content_cut"),
            colors=ButtonColors(background="#1b1e24", text="#8b7cf6"),
            action=ActionSpec(type="hotkey", params={"keys": [mod, "x"]}),
        ),
        ButtonConfig(
            id=_uid("paste"),
            position=GridPosition(row=0, col=2),
            label="Paste",
            icon=ButtonIcon(kind="material", value="content_paste"),
            colors=ButtonColors(background="#1b1e24", text="#8b7cf6"),
            action=ActionSpec(type="hotkey", params={"keys": [mod, "v"]}),
        ),
        ButtonConfig(
            id=_uid("undo"),
            position=GridPosition(row=0, col=3),
            label="Undo",
            icon=ButtonIcon(kind="material", value="undo"),
            colors=ButtonColors(background="#1b1e24", text="#8b7cf6"),
            action=ActionSpec(type="hotkey", params={"keys": [mod, "z"]}),
        ),
        ButtonConfig(
            id=_uid("redo"),
            position=GridPosition(row=0, col=4),
            label="Redo",
            icon=ButtonIcon(kind="material", value="redo"),
            colors=ButtonColors(background="#1b1e24", text="#8b7cf6"),
            action=ActionSpec(type="hotkey", params={"keys": [mod, "shift", "z"]}),
        ),
        ButtonConfig(
            id=_uid("selall"),
            position=GridPosition(row=1, col=0),
            label="Select All",
            icon=ButtonIcon(kind="material", value="select_all"),
            colors=ButtonColors(background="#1b1e24", text="#8b7cf6"),
            action=ActionSpec(type="hotkey", params={"keys": [mod, "a"]}),
        ),
        ButtonConfig(
            id=_uid("find"),
            position=GridPosition(row=1, col=1),
            label="Find",
            icon=ButtonIcon(kind="material", value="search"),
            colors=ButtonColors(background="#1b1e24", text="#8b7cf6"),
            action=ActionSpec(type="hotkey", params={"keys": [mod, "f"]}),
        ),
        ButtonConfig(
            id=_uid("shot"),
            position=GridPosition(row=1, col=2),
            label="Screenshot",
            icon=ButtonIcon(kind="material", value="screenshot_monitor"),
            colors=ButtonColors(background="#1b1e24", text="#8b7cf6"),
            action=ActionSpec(type="hotkey", params={"keys": shot}),
        ),
        ButtonConfig(
            id=_uid("dark"),
            position=GridPosition(row=1, col=3),
            label="Light Mode",
            icon=ButtonIcon(kind="material", value="light_mode"),
            colors=ButtonColors(background="#1b1e24", text="#8f95a1"),
            action=ActionSpec(type="toggle_state", params={"source": "dark_mode"}),
            toggle=ToggleSpec(
                stateSource="dark_mode",
                offState=ToggleStateSpec(
                    label="Light Mode",
                    icon=ButtonIcon(kind="material", value="light_mode"),
                    colors=ButtonColors(background="#1b1e24", text="#8f95a1"),
                    action=ActionSpec(type="toggle_state", params={"source": "dark_mode", "active": False}),
                ),
                onState=ToggleStateSpec(
                    label="Dark Mode",
                    icon=ButtonIcon(kind="material", value="dark_mode"),
                    colors=ButtonColors(background="#1b1e24", text="#4c9dff"),
                    action=ActionSpec(type="toggle_state", params={"source": "dark_mode", "active": True}),
                ),
            ),
        ),
        ButtonConfig(
            id=_uid("desktop"),
            position=GridPosition(row=1, col=4),
            label="Desktop",
            icon=ButtonIcon(kind="material", value="desktop_windows"),
            colors=ButtonColors(background="#1b1e24", text="#ff8a3d"),
            action=ActionSpec(type="system", params={"command": "show_desktop"}),
        ),
    ]

    system_buttons = [
        ButtonConfig(
            id=_uid("clock"),
            position=GridPosition(row=0, col=0),
            label="Local time",
            icon=ButtonIcon(kind="material", value="schedule"),
            colors=ButtonColors(background="#1b1e24", text="#eceef2"),
            action=ActionSpec(type="live_info", params={"metric": "clock"}),
        ),
        ButtonConfig(
            id=_uid("cpu"),
            position=GridPosition(row=0, col=1),
            label="CPU",
            icon=ButtonIcon(kind="material", value="memory"),
            colors=ButtonColors(background="#1b1e24", text="#34d27b"),
            action=ActionSpec(type="live_info", params={"metric": "cpu"}),
        ),
        ButtonConfig(
            id=_uid("ram"),
            position=GridPosition(row=0, col=2),
            label="RAM",
            icon=ButtonIcon(kind="material", value="storage"),
            colors=ButtonColors(background="#1b1e24", text="#f5b33d"),
            action=ActionSpec(type="live_info", params={"metric": "ram"}),
        ),
        ButtonConfig(
            id=_uid("shot"),
            position=GridPosition(row=0, col=3),
            label="Screenshot",
            icon=ButtonIcon(kind="material", value="screenshot_monitor"),
            colors=ButtonColors(background="#1b1e24", text="#ff8a3d"),
            action=ActionSpec(type="system", params={"command": "screenshot"}),
        ),
        ButtonConfig(
            id=_uid("desktop"),
            position=GridPosition(row=0, col=4),
            label="Desktop",
            icon=ButtonIcon(kind="material", value="desktop_windows"),
            colors=ButtonColors(background="#1b1e24", text="#ff8a3d"),
            action=ActionSpec(type="system", params={"command": "show_desktop"}),
        ),
        ButtonConfig(
            id=_uid("lock"),
            position=GridPosition(row=1, col=0),
            label="Lock Screen",
            icon=ButtonIcon(kind="material", value="lock"),
            colors=ButtonColors(background="#1b1e24", text="#ff8a3d"),
            action=ActionSpec(type="system", params={"command": "lock_screen"}),
        ),
        ButtonConfig(
            id=_uid("sleep"),
            position=GridPosition(row=1, col=1),
            label="Sleep",
            icon=ButtonIcon(kind="material", value="bedtime"),
            colors=ButtonColors(background="#1b1e24", text="#ff8a3d"),
            action=ActionSpec(type="system", params={"command": "sleep"}),
        ),
        ButtonConfig(
            id=_uid("wifi"),
            position=GridPosition(row=1, col=2),
            label="Wi-Fi",
            icon=ButtonIcon(kind="material", value="wifi"),
            colors=ButtonColors(background="#1b1e24", text="#ff8a3d"),
            action=ActionSpec(type="system", params={"command": "toggle_wifi"}),
        ),
        ButtonConfig(
            id=_uid("mic"),
            position=GridPosition(row=1, col=3),
            label="Mic Live",
            icon=ButtonIcon(kind="material", value="mic"),
            colors=ButtonColors(background="#1b1e24", text="#8f95a1"),
            action=ActionSpec(type="toggle_state", params={"source": "mic_mute"}),
            toggle=ToggleSpec(
                stateSource="mic_mute",
                offState=ToggleStateSpec(
                    label="Mic Live",
                    icon=ButtonIcon(kind="material", value="mic"),
                    colors=ButtonColors(background="#1b1e24", text="#8f95a1"),
                    action=ActionSpec(type="toggle_state", params={"source": "mic_mute", "active": False}),
                ),
                onState=ToggleStateSpec(
                    label="Mic Muted",
                    icon=ButtonIcon(kind="material", value="mic_off"),
                    colors=ButtonColors(background="#1b1e24", text="#f2545b"),
                    action=ActionSpec(type="toggle_state", params={"source": "mic_mute", "active": True}),
                ),
            ),
        ),
        ButtonConfig(
            id=_uid("dnd"),
            position=GridPosition(row=1, col=4),
            label="DND Off",
            icon=ButtonIcon(kind="material", value="notifications"),
            colors=ButtonColors(background="#1b1e24", text="#8f95a1"),
            action=ActionSpec(type="toggle_state", params={"source": "dnd"}),
            toggle=ToggleSpec(
                stateSource="dnd",
                offState=ToggleStateSpec(
                    label="DND Off",
                    icon=ButtonIcon(kind="material", value="notifications"),
                    colors=ButtonColors(background="#1b1e24", text="#8f95a1"),
                    action=ActionSpec(type="toggle_state", params={"source": "dnd", "active": False}),
                ),
                onState=ToggleStateSpec(
                    label="DND On",
                    icon=ButtonIcon(kind="material", value="do_not_disturb_on"),
                    colors=ButtonColors(background="#1b1e24", text="#f5b33d"),
                    action=ActionSpec(type="toggle_state", params={"source": "dnd", "active": True}),
                ),
            ),
        ),
    ]

    apple_widget_buttons = [
        ButtonConfig(
            id=_uid("w-clock"),
            position=GridPosition(row=0, col=0, rowSpan=2, colSpan=2),
            label="Clock",
            icon=ButtonIcon(kind="material", value="schedule"),
            colors=ButtonColors(background="#1b1e24", text="#eceef2"),
            action=ActionSpec(type="live_info", params={"metric": "clock", "widgetStyle": "apple_clock"}),
        ),
        ButtonConfig(
            id=_uid("w-cal"),
            position=GridPosition(row=0, col=2, rowSpan=1, colSpan=1),
            label="Calendar",
            icon=ButtonIcon(kind="material", value="calendar_today"),
            colors=ButtonColors(background="#1b1e24", text="#ff453a"),
            action=ActionSpec(type="live_info", params={"metric": "calendar", "widgetStyle": "apple_calendar"}),
        ),
        ButtonConfig(
            id=_uid("w-dark"),
            position=GridPosition(row=1, col=2, rowSpan=1, colSpan=1),
            label="Appearance",
            icon=ButtonIcon(kind="material", value="light_mode"),
            colors=ButtonColors(background="#1b1e24", text="#8f95a1"),
            action=ActionSpec(type="toggle_state", params={"source": "dark_mode"}),
            toggle=ToggleSpec(
                stateSource="dark_mode",
                offState=ToggleStateSpec(
                    label="Light",
                    icon=ButtonIcon(kind="material", value="light_mode"),
                    colors=ButtonColors(background="#1b1e24", text="#8f95a1"),
                    action=ActionSpec(type="toggle_state", params={"source": "dark_mode", "active": False}),
                ),
                onState=ToggleStateSpec(
                    label="Dark",
                    icon=ButtonIcon(kind="material", value="dark_mode"),
                    colors=ButtonColors(background="#1b1e24", text="#4c9dff"),
                    action=ActionSpec(type="toggle_state", params={"source": "dark_mode", "active": True}),
                ),
            ),
        ),
        ButtonConfig(
            id=_uid("w-music"),
            position=GridPosition(row=0, col=3, rowSpan=1, colSpan=3),
            label="Now Playing",
            icon=ButtonIcon(kind="material", value="music_note"),
            colors=ButtonColors(background="#1b1e24", text="#ff375f"),
            action=ActionSpec(
                type="live_info",
                params={"metric": "now_playing", "widgetStyle": "apple_music", "tapTogglePlay": True},
            ),
        ),
        ButtonConfig(
            id=_uid("w-vitals"),
            position=GridPosition(row=1, col=3, rowSpan=1, colSpan=3),
            label="System Vitals",
            icon=ButtonIcon(kind="material", value="monitoring"),
            colors=ButtonColors(background="#1b1e24", text="#30d158"),
            action=ActionSpec(type="live_info", params={"metric": "system_vitals", "widgetStyle": "apple_vitals"}),
        ),
        ButtonConfig(
            id=_uid("w-dnd"),
            position=GridPosition(row=2, col=0, rowSpan=1, colSpan=2),
            label="Focus Off",
            icon=ButtonIcon(kind="material", value="notifications"),
            colors=ButtonColors(background="#1b1e24", text="#8f95a1"),
            action=ActionSpec(type="toggle_state", params={"source": "dnd"}),
            toggle=ToggleSpec(
                stateSource="dnd",
                offState=ToggleStateSpec(
                    label="Focus Off",
                    icon=ButtonIcon(kind="material", value="notifications"),
                    colors=ButtonColors(background="#1b1e24", text="#8f95a1"),
                    action=ActionSpec(type="toggle_state", params={"source": "dnd", "active": False}),
                ),
                onState=ToggleStateSpec(
                    label="Focus On",
                    icon=ButtonIcon(kind="material", value="do_not_disturb_on"),
                    colors=ButtonColors(background="#1b1e24", text="#bf5af2"),
                    action=ActionSpec(type="toggle_state", params={"source": "dnd", "active": True}),
                ),
            ),
        ),
        ButtonConfig(
            id=_uid("w-mic"),
            position=GridPosition(row=2, col=2, rowSpan=1, colSpan=1),
            label="Mic Live",
            icon=ButtonIcon(kind="material", value="mic"),
            colors=ButtonColors(background="#1b1e24", text="#8f95a1"),
            action=ActionSpec(type="toggle_state", params={"source": "mic_mute"}),
            toggle=ToggleSpec(
                stateSource="mic_mute",
                offState=ToggleStateSpec(
                    label="Mic Live",
                    icon=ButtonIcon(kind="material", value="mic"),
                    colors=ButtonColors(background="#1b1e24", text="#8f95a1"),
                    action=ActionSpec(type="toggle_state", params={"source": "mic_mute", "active": False}),
                ),
                onState=ToggleStateSpec(
                    label="Muted",
                    icon=ButtonIcon(kind="material", value="mic_off"),
                    colors=ButtonColors(background="#1b1e24", text="#ff453a"),
                    action=ActionSpec(type="toggle_state", params={"source": "mic_mute", "active": True}),
                ),
            ),
        ),
        ButtonConfig(
            id=_uid("w-prev"),
            position=GridPosition(row=2, col=3, rowSpan=1, colSpan=1),
            label="Prev",
            icon=ButtonIcon(kind="material", value="skip_previous"),
            colors=ButtonColors(background="#1b1e24", text="#ef6fae"),
            action=ActionSpec(type="media", params={"command": "previous"}),
        ),
        ButtonConfig(
            id=_uid("w-play"),
            position=GridPosition(row=2, col=4, rowSpan=1, colSpan=1),
            label="Play",
            icon=ButtonIcon(kind="material", value="play_arrow"),
            colors=ButtonColors(background="#1b1e24", text="#ef6fae"),
            action=ActionSpec(type="media", params={"command": "play_pause"}),
        ),
        ButtonConfig(
            id=_uid("w-next"),
            position=GridPosition(row=2, col=5, rowSpan=1, colSpan=1),
            label="Next",
            icon=ButtonIcon(kind="material", value="skip_next"),
            colors=ButtonColors(background="#1b1e24", text="#ef6fae"),
            action=ActionSpec(type="media", params={"command": "next"}),
        ),
    ]

    adobe_ps = (
        "com.adobe.Photoshop"
        if os_name == "macos"
        else ("Photoshop.exe" if os_name == "win32" else "photoshop")
    )
    adobe_ae = (
        "com.adobe.AfterEffects"
        if os_name == "macos"
        else ("AfterFX.exe" if os_name == "win32" else "aftereffects")
    )
    davinci_id = (
        "com.blackmagic-design.DaVinciResolve"
        if os_name == "macos"
        else ("Resolve.exe" if os_name == "win32" else "resolve")
    )
    premiere_id = (
        "com.adobe.PremierePro"
        if os_name == "macos"
        else ("Adobe Premiere Pro.exe" if os_name == "win32" else "premiere")
    )
    blender_id = (
        "org.blenderfoundation.blender"
        if os_name == "macos"
        else ("blender.exe" if os_name == "win32" else "blender")
    )
    figma_id = (
        "com.figma.Desktop"
        if os_name == "macos"
        else ("Figma.exe" if os_name == "win32" else "figma-linux")
    )

    photoshop_buttons = _hotkey_grid([
        (0, 0, "Brush", "brush", "#31a8ff", ["b"]),
        (0, 1, "Eraser", "auto_fix_high", "#31a8ff", ["e"]),
        (0, 2, "Lasso", "create", "#31a8ff", ["l"]),
        (0, 3, "Clone", "palette", "#31a8ff", ["s"]),
        (0, 4, "Size -", "remove", "#8b7cf6", ["["]),
        (0, 5, "Size +", "add", "#8b7cf6", ["]"]),
        (1, 0, "Liquify", "animation", "#ef6fae", [mod, "shift", "x"]),
        (1, 1, "Camera Raw", "camera_alt", "#ef6fae", [mod, "shift", "a"]),
        (1, 2, "Transform", "transform", "#ff8a3d", [mod, "t"]),
        (1, 3, "Hue / Sat", "tune", "#2fc6b5", [mod, "u"]),
        (1, 4, "Levels", "timeline", "#2fc6b5", [mod, "l"]),
        (1, 5, "Curves", "monitoring", "#2fc6b5", [mod, "m"]),
        (2, 0, "New Layer", "layers", "#4c9dff", [mod, "shift", "n"]),
        (2, 1, "Duplicate", "content_copy", "#4c9dff", [mod, "j"]),
        (2, 2, "Merge Down", "layers", "#4c9dff", [mod, "e"]),
        (2, 3, "Deselect", "crop", "#8b7cf6", [mod, "d"]),
        (2, 4, "Undo", "undo", "#8b7cf6", [mod, "z"]),
        (2, 5, "Save", "save", "#34d27b", [mod, "s"]),
    ])

    after_effects_buttons = _hotkey_grid([
        (0, 0, "Position", "pan_tool", "#9999ff", ["p"]),
        (0, 1, "Scale", "transform", "#9999ff", ["s"]),
        (0, 2, "Rotation", "loop", "#9999ff", ["r"]),
        (0, 3, "Opacity", "visibility", "#9999ff", ["t"]),
        (0, 4, "Anchor", "crop", "#9999ff", ["a"]),
        (0, 5, "Keyframes", "timeline", "#f5b33d", ["u"]),
        (1, 0, "Easy Ease", "animation", "#ef6fae", ["f9"]),
        (1, 1, "Graph View", "monitoring", "#ef6fae", ["shift", "f3"]),
        (1, 2, "Split Layer", "content_cut", "#ff8a3d", [mod, "shift", "d"]),
        (1, 3, "Precompose", "layers", "#4c9dff", [mod, "shift", "c"]),
        (1, 4, "Add Solid", "grid_on", "#2fc6b5", [mod, "y"]),
        (1, 5, "Effects", "auto_fix_high", "#ef6fae", ["e"]),
        (2, 0, "Select", "pan_tool", "#8b7cf6", ["v"]),
        (2, 1, "Pen Tool", "create", "#8b7cf6", ["g"]),
        (2, 2, "Trim In", "skip_previous", "#2fc6b5", ["["]),
        (2, 3, "Trim Out", "skip_next", "#2fc6b5", ["]"]),
        (2, 4, "Preview", "play_arrow", "#34d27b", ["space"]),
        (2, 5, "Duplicate", "content_copy", "#4c9dff", [mod, "d"]),
    ])

    davinci_buttons = _hotkey_grid([
        (0, 0, "Select", "pan_tool", "#ff5a36", ["a"]),
        (0, 1, "Blade", "content_cut", "#ff5a36", ["b"]),
        (0, 2, "Trim Mode", "tune", "#ff5a36", ["t"]),
        (0, 3, "Dyn Trim", "timeline", "#ff5a36", ["w"]),
        (0, 4, "Split Clip", "bolt", "#ff8a3d", [mod, "\\"]),
        (0, 5, "Ripple Del", "delete", "#f2545b", ["shift", "backspace"]),
        (1, 0, "Play Rev", "skip_previous", "#ef6fae", ["j"]),
        (1, 1, "Stop", "pause", "#ef6fae", ["k"]),
        (1, 2, "Play Fwd", "play_arrow", "#ef6fae", ["l"]),
        (1, 3, "Marker", "bookmark", "#4c9dff", ["m"]),
        (1, 4, "Link Clips", "link", "#2fc6b5", [mod, "alt", "l"]),
        (1, 5, "Grab Still", "camera_alt", "#8b7cf6", [mod, "alt", "g"]),
        (2, 0, "Edit Page", "movie", "#4c9dff", ["shift", "4"]),
        (2, 1, "Fusion FX", "auto_fix_high", "#9999ff", ["shift", "5"]),
        (2, 2, "Color Page", "palette", "#f5b33d", ["shift", "6"]),
        (2, 3, "Fairlight", "music_note", "#2fc6b5", ["shift", "7"]),
        (2, 4, "Deliver", "save", "#34d27b", ["shift", "8"]),
        (2, 5, "Loop Play", "loop", "#ef6fae", [mod, "/"]),
    ])

    premiere_buttons = _hotkey_grid([
        (0, 0, "Select", "pan_tool", "#9999ff", ["v"]),
        (0, 1, "Razor", "content_cut", "#9999ff", ["c"]),
        (0, 2, "Ripple", "tune", "#9999ff", ["b"]),
        (0, 3, "Slip Tool", "timeline", "#9999ff", ["y"]),
        (0, 4, "Add Edit", "bolt", "#ff8a3d", [mod, "k"]),
        (0, 5, "Ripple Del", "delete", "#f2545b", ["shift", "backspace"]),
        (1, 0, "Play Rev", "skip_previous", "#ef6fae", ["j"]),
        (1, 1, "Pause", "pause", "#ef6fae", ["k"]),
        (1, 2, "Play Fwd", "play_arrow", "#ef6fae", ["l"]),
        (1, 3, "Mark In", "bookmark", "#4c9dff", ["i"]),
        (1, 4, "Mark Out", "bookmark", "#4c9dff", ["o"]),
        (1, 5, "Speed/Dur", "animation", "#f5b33d", [mod, "r"]),
        (2, 0, "Transition", "auto_fix_high", "#ef6fae", [mod, "d"]),
        (2, 1, "Audio Gain", "volume_up", "#2fc6b5", ["g"]),
        (2, 2, "Link/Unlnk", "link", "#2fc6b5", [mod, "l"]),
        (2, 3, "Fit View", "zoom_in", "#8b7cf6", ["\\"]),
        (2, 4, "Undo", "undo", "#8b7cf6", [mod, "z"]),
        (2, 5, "Export", "save", "#34d27b", [mod, "m"]),
    ])

    blender_buttons = _hotkey_grid([
        (0, 0, "Move", "pan_tool", "#ea7600", ["g"]),
        (0, 1, "Rotate", "loop", "#ea7600", ["r"]),
        (0, 2, "Scale", "transform", "#ea7600", ["s"]),
        (0, 3, "Extrude", "view_in_ar", "#ff8a3d", ["e"]),
        (0, 4, "Inset", "crop", "#ff8a3d", ["i"]),
        (0, 5, "Bevel", "auto_fix_high", "#ff8a3d", [mod, "b"]),
        (1, 0, "Loop Cut", "content_cut", "#4c9dff", [mod, "r"]),
        (1, 1, "Edit Mode", "edit", "#4c9dff", ["tab"]),
        (1, 2, "Shading", "palette", "#8b7cf6", ["z"]),
        (1, 3, "Select All", "grid_on", "#2fc6b5", ["a"]),
        (1, 4, "Hide", "visibility", "#8f95a1", ["h"]),
        (1, 5, "Unhide All", "visibility", "#2fc6b5", ["alt", "h"]),
        (2, 0, "Join Mesh", "link", "#4c9dff", [mod, "j"]),
        (2, 1, "Duplicate", "content_copy", "#4c9dff", ["shift", "d"]),
        (2, 2, "Delete", "delete", "#f2545b", ["x"]),
        (2, 3, "Play Anim", "play_arrow", "#34d27b", ["space"]),
        (2, 4, "Render F12", "camera_alt", "#ef6fae", ["f12"]),
        (2, 5, "Undo", "undo", "#8b7cf6", [mod, "z"]),
    ])

    figma_buttons = _hotkey_grid([
        (0, 0, "Move", "pan_tool", "#a259ff", ["v"]),
        (0, 1, "Frame", "crop", "#a259ff", ["f"]),
        (0, 2, "Rectangle", "grid_on", "#a259ff", ["r"]),
        (0, 3, "Pen", "create", "#a259ff", ["p"]),
        (0, 4, "Text", "text_fields", "#a259ff", ["t"]),
        (0, 5, "Eyedrop", "colorize", "#ef6fae", ["i"]),
        (1, 0, "AutoLayout", "dashboard", "#4c9dff", ["shift", "a"]),
        (1, 1, "Component", "view_in_ar", "#4c9dff", [mod, "alt", "k"]),
        (1, 2, "Group", "layers", "#2fc6b5", [mod, "g"]),
        (1, 3, "Ungroup", "layers", "#2fc6b5", [mod, "shift", "g"]),
        (1, 4, "Duplicate", "content_copy", "#8b7cf6", [mod, "d"]),
        (1, 5, "Lock", "lock", "#ff8a3d", [mod, "shift", "l"]),
        (2, 0, "Front", "skip_next", "#8b7cf6", ["]"]),
        (2, 1, "Back", "skip_previous", "#8b7cf6", ["["]),
        (2, 2, "Zoom 100%", "zoom_in", "#4c9dff", ["shift", "0"]),
        (2, 3, "Zoom Fit", "search", "#4c9dff", ["shift", "1"]),
        (2, 4, "Hide UI", "visibility", "#8f95a1", [mod, "\\"]),
        (2, 5, "Undo", "undo", "#8b7cf6", [mod, "z"]),
    ])

    templates = [
        {
            "id": "photoshop",
            "category": "creative",
            "name": "Adobe Photoshop",
            "description": "Tools, Liquify, Camera Raw, Hue/Sat, Levels, Curves, layers & brush sizing.",
            "icon": "brush",
            "accent": "#31a8ff",
            "rows": 3,
            "cols": 6,
            "linkedAppIds": [adobe_ps],
            "buttons": [b.model_dump() for b in photoshop_buttons],
        },
        {
            "id": "after_effects",
            "category": "creative",
            "name": "Adobe After Effects",
            "description": "Transform props (P/S/R/T), Easy Ease, Graph View, Split Layer, Precomp & Preview.",
            "icon": "auto_fix_high",
            "accent": "#9999ff",
            "rows": 3,
            "cols": 6,
            "linkedAppIds": [adobe_ae],
            "buttons": [b.model_dump() for b in after_effects_buttons],
        },
        {
            "id": "davinci_resolve",
            "category": "creative",
            "name": "DaVinci Resolve",
            "description": "Blade, Trim, Ripple Delete, J/K/L shuttle, Markers, Grab Still & Page switches.",
            "icon": "movie",
            "accent": "#ff5a36",
            "rows": 3,
            "cols": 6,
            "linkedAppIds": [davinci_id],
            "buttons": [b.model_dump() for b in davinci_buttons],
        },
        {
            "id": "premiere_pro",
            "category": "creative",
            "name": "Adobe Premiere Pro",
            "description": "Razor, Ripple, Add Edit, J/K/L shuttle, In/Out, Speed, Transitions & Export.",
            "icon": "theaters",
            "accent": "#9999ff",
            "rows": 3,
            "cols": 6,
            "linkedAppIds": [premiere_id],
            "buttons": [b.model_dump() for b in premiere_buttons],
        },
        {
            "id": "blender",
            "category": "creative",
            "name": "Blender 3D",
            "description": "Move/Rotate/Scale, Extrude, Bevel, Loop Cut, Edit Mode, Shading & Render F12.",
            "icon": "view_in_ar",
            "accent": "#ea7600",
            "rows": 3,
            "cols": 6,
            "linkedAppIds": [blender_id],
            "buttons": [b.model_dump() for b in blender_buttons],
        },
        {
            "id": "figma",
            "category": "creative",
            "name": "Figma Design",
            "description": "Frame, Rect, Pen, Auto Layout, Components, Group, Zoom & Arrange shortcuts.",
            "icon": "design_services",
            "accent": "#a259ff",
            "rows": 3,
            "cols": 6,
            "linkedAppIds": [figma_id],
            "buttons": [b.model_dump() for b in figma_buttons],
        },
        {
            "id": "apple_widgets",
            "category": "general",
            "name": "Apple Widgets Control",
            "description": "Apple-style 2×2 Clock, Calendar, 1×3 Now Playing, System Vitals bars & Focus pill.",
            "icon": "dashboard",
            "accent": "#0a84ff",
            "rows": 3,
            "cols": 6,
            "linkedAppIds": [],
            "buttons": [b.model_dump() for b in apple_widget_buttons],
        },
        {
            "id": "essentials",
            "category": "general",
            "name": "Everyday Essentials",
            "description": "Balanced 3x6 starter with top apps, clipboard shortcuts, media keys, mic & DND.",
            "icon": "dashboard",
            "accent": "#4c9dff",
            "rows": 3,
            "cols": 6,
            "linkedAppIds": [],
            "buttons": [b.model_dump() for b in essentials],
        },
        {
            "id": "apps_dock",
            "category": "general",
            "name": "Installed Apps Dock",
            "description": "Full-size logo grid populated automatically from your installed desktop apps.",
            "icon": "apps",
            "accent": "#2fc6b5",
            "rows": 3,
            "cols": 6,
            "linkedAppIds": [],
            "buttons": [b.model_dump() for b in app_buttons],
        },
        {
            "id": "media",
            "category": "general",
            "name": "Media & Audio",
            "description": "Playback controls, volume slider, speaker & mic mutes, DND, and Now Playing.",
            "icon": "music_note",
            "accent": "#ef6fae",
            "rows": 3,
            "cols": 6,
            "linkedAppIds": [spotify_id],
            "buttons": [b.model_dump() for b in media_buttons],
        },
        {
            "id": "coding",
            "category": "general",
            "name": "Developer / VS Code",
            "description": "VS Code, Terminal, Command Palette, Quick Open, Save All, snippets & CPU/RAM.",
            "icon": "code",
            "accent": "#8b7cf6",
            "rows": 3,
            "cols": 6,
            "linkedAppIds": [vscode_id],
            "buttons": [b.model_dump() for b in coding_buttons],
        },
        {
            "id": "productivity",
            "category": "general",
            "name": "Editing & Shortcuts",
            "description": "Copy, cut, paste, undo, redo, find, screenshot, dark mode, and show desktop.",
            "icon": "edit",
            "accent": "#2fc6b5",
            "rows": 3,
            "cols": 6,
            "linkedAppIds": [],
            "buttons": [b.model_dump() for b in productivity_buttons],
        },
        {
            "id": "system",
            "category": "general",
            "name": "System & Live Stats",
            "description": "Live clock, CPU & RAM meters alongside Lock, Sleep, Wi-Fi, Mic, and DND toggles.",
            "icon": "monitoring",
            "accent": "#ff8a3d",
            "rows": 3,
            "cols": 6,
            "linkedAppIds": [],
            "buttons": [b.model_dump() for b in system_buttons],
        },
    ]
    return templates


def get_widget_library(platform_name: str | None = None) -> list[dict[str, Any]]:
    """Return a rich gallery of Apple-style widget blocks users can drop into any custom grid."""
    _ = platform_name
    return [
        # --- Time & Focus ---
        {
            "id": "widget-apple-clock-2x2",
            "category": "Time & Focus",
            "name": "Apple Clock",
            "sizeLabel": "2×2",
            "description": "StandBy clock card with weekday and frosted date pill.",
            "accent": "#0a84ff",
            "icon": "schedule",
            "rowSpan": 2,
            "colSpan": 2,
            "button": ButtonConfig(
                id=_uid("w-clock"),
                position=GridPosition(row=0, col=0, rowSpan=2, colSpan=2),
                label="Clock",
                icon=ButtonIcon(kind="material", value="schedule"),
                colors=ButtonColors(background="#1b1e24", text="#eceef2"),
                action=ActionSpec(type="live_info", params={"metric": "clock", "widgetStyle": "apple_clock"}),
            ).model_dump(),
        },
        {
            "id": "widget-apple-clock-1x2",
            "category": "Time & Focus",
            "name": "Compact Clock",
            "sizeLabel": "1×2",
            "description": "Wide clock & date widget strip.",
            "accent": "#0a84ff",
            "icon": "schedule",
            "rowSpan": 1,
            "colSpan": 2,
            "button": ButtonConfig(
                id=_uid("w-clock"),
                position=GridPosition(row=0, col=0, rowSpan=1, colSpan=2),
                label="Clock",
                icon=ButtonIcon(kind="material", value="schedule"),
                colors=ButtonColors(background="#1b1e24", text="#eceef2"),
                action=ActionSpec(type="live_info", params={"metric": "clock", "widgetStyle": "apple_clock"}),
            ).model_dump(),
        },
        {
            "id": "widget-flip-clock-1x2",
            "category": "Time & Focus",
            "name": "Flip Clock",
            "sizeLabel": "1×2",
            "description": "Retro split-flap HH | MM tiles with crisp tabular digits.",
            "accent": "#64d2ff",
            "icon": "schedule",
            "rowSpan": 1,
            "colSpan": 2,
            "button": ButtonConfig(
                id=_uid("w-flip"),
                position=GridPosition(row=0, col=0, rowSpan=1, colSpan=2),
                label="Flip Clock",
                icon=ButtonIcon(kind="material", value="schedule"),
                colors=ButtonColors(background="#1b1e24", text="#eceef2"),
                action=ActionSpec(type="live_info", params={"metric": "clock", "widgetStyle": "flip_clock"}),
            ).model_dump(),
        },
        {
            "id": "widget-world-clock-1x3",
            "category": "Time & Focus",
            "name": "World Clock",
            "sizeLabel": "1×3",
            "description": "Multi-timezone strip (NYC · LON · TYO) with day/night badges.",
            "accent": "#5e5ce6",
            "icon": "public",
            "rowSpan": 1,
            "colSpan": 3,
            "button": ButtonConfig(
                id=_uid("w-world"),
                position=GridPosition(row=0, col=0, rowSpan=1, colSpan=3),
                label="World Clock",
                icon=ButtonIcon(kind="material", value="public"),
                colors=ButtonColors(background="#1b1e24", text="#5e5ce6"),
                action=ActionSpec(
                    type="live_info",
                    params={
                        "metric": "world_clock",
                        "widgetStyle": "apple_world",
                        "zones": [
                            {"label": "NYC", "tz": "America/New_York"},
                            {"label": "LON", "tz": "Europe/London"},
                            {"label": "TYO", "tz": "Asia/Tokyo"},
                        ],
                    },
                ),
            ).model_dump(),
        },
        {
            "id": "widget-apple-calendar",
            "category": "Time & Focus",
            "name": "Apple Calendar",
            "sizeLabel": "1×1",
            "description": "Iconic red-accent weekday header + bold date tile.",
            "accent": "#ff453a",
            "icon": "calendar_today",
            "rowSpan": 1,
            "colSpan": 1,
            "button": ButtonConfig(
                id=_uid("w-cal"),
                position=GridPosition(row=0, col=0, rowSpan=1, colSpan=1),
                label="Calendar",
                icon=ButtonIcon(kind="material", value="calendar_today"),
                colors=ButtonColors(background="#1b1e24", text="#ff453a"),
                action=ActionSpec(type="live_info", params={"metric": "calendar", "widgetStyle": "apple_calendar"}),
            ).model_dump(),
        },
        {
            "id": "widget-apple-calendar-2x2",
            "category": "Time & Focus",
            "name": "Calendar Week",
            "sizeLabel": "2×2",
            "description": "Large Apple Calendar card with live 7-day week strip.",
            "accent": "#ff453a",
            "icon": "calendar_today",
            "rowSpan": 2,
            "colSpan": 2,
            "button": ButtonConfig(
                id=_uid("w-calw"),
                position=GridPosition(row=0, col=0, rowSpan=2, colSpan=2),
                label="Calendar",
                icon=ButtonIcon(kind="material", value="calendar_today"),
                colors=ButtonColors(background="#1b1e24", text="#ff453a"),
                action=ActionSpec(type="live_info", params={"metric": "calendar", "widgetStyle": "apple_calendar"}),
            ).model_dump(),
        },
        {
            "id": "widget-pomodoro-1x2",
            "category": "Time & Focus",
            "name": "Focus Timer",
            "sizeLabel": "1×2",
            "description": "25-min Pomodoro countdown. Tap to Start/Pause, hold to Reset.",
            "accent": "#ff9f0a",
            "icon": "timer",
            "rowSpan": 1,
            "colSpan": 2,
            "button": ButtonConfig(
                id=_uid("w-pomo"),
                position=GridPosition(row=0, col=0, rowSpan=1, colSpan=2),
                label="Focus 25m",
                icon=ButtonIcon(kind="material", value="timer"),
                colors=ButtonColors(background="#1b1e24", text="#ff9f0a"),
                action=ActionSpec(type="live_info", params={"metric": "pomodoro", "durationMinutes": 25, "widgetStyle": "apple_pomodoro"}),
                longPressAction=ActionSpec(type="live_info", params={"metric": "pomodoro", "durationMinutes": 25, "op": "reset"}),
            ).model_dump(),
        },
        {
            "id": "widget-pomodoro-2x2",
            "category": "Time & Focus",
            "name": "Focus Studio",
            "sizeLabel": "2×2",
            "description": "Large Pomodoro countdown card with progress bar. Tap Pause, hold Reset.",
            "accent": "#ff9f0a",
            "icon": "timer",
            "rowSpan": 2,
            "colSpan": 2,
            "button": ButtonConfig(
                id=_uid("w-pomo2"),
                position=GridPosition(row=0, col=0, rowSpan=2, colSpan=2),
                label="Focus 25m",
                icon=ButtonIcon(kind="material", value="timer"),
                colors=ButtonColors(background="#1b1e24", text="#ff9f0a"),
                action=ActionSpec(type="live_info", params={"metric": "pomodoro", "durationMinutes": 25, "widgetStyle": "apple_pomodoro"}),
                longPressAction=ActionSpec(type="live_info", params={"metric": "pomodoro", "durationMinutes": 25, "op": "reset"}),
            ).model_dump(),
        },
        {
            "id": "widget-stopwatch-1x2",
            "category": "Time & Focus",
            "name": "Stopwatch",
            "sizeLabel": "1×2",
            "description": "Live session timer. Tap to Start/Pause, hold to Reset.",
            "accent": "#32ade6",
            "icon": "timer",
            "rowSpan": 1,
            "colSpan": 2,
            "button": ButtonConfig(
                id=_uid("w-sw"),
                position=GridPosition(row=0, col=0, rowSpan=1, colSpan=2),
                label="Stopwatch",
                icon=ButtonIcon(kind="material", value="timer"),
                colors=ButtonColors(background="#1b1e24", text="#32ade6"),
                action=ActionSpec(type="live_info", params={"metric": "stopwatch", "widgetStyle": "apple_stopwatch"}),
                longPressAction=ActionSpec(type="live_info", params={"metric": "stopwatch", "op": "reset"}),
            ).model_dump(),
        },
        # --- System & Hardware ---
        {
            "id": "widget-apple-vitals-1x3",
            "category": "System & Hardware",
            "name": "System Vitals",
            "sizeLabel": "1×3",
            "description": "CPU, RAM & Disk mini-cards with live percentage tracks.",
            "accent": "#30d158",
            "icon": "monitoring",
            "rowSpan": 1,
            "colSpan": 3,
            "button": ButtonConfig(
                id=_uid("w-vitals"),
                position=GridPosition(row=0, col=0, rowSpan=1, colSpan=3),
                label="System Vitals",
                icon=ButtonIcon(kind="material", value="monitoring"),
                colors=ButtonColors(background="#1b1e24", text="#30d158"),
                action=ActionSpec(type="live_info", params={"metric": "system_vitals", "widgetStyle": "apple_vitals"}),
            ).model_dump(),
        },
        {
            "id": "widget-apple-vitals-2x2",
            "category": "System & Hardware",
            "name": "System Vitals Card",
            "sizeLabel": "2×2",
            "description": "Square 2×2 CPU, RAM & Disk telemetry card.",
            "accent": "#30d158",
            "icon": "monitoring",
            "rowSpan": 2,
            "colSpan": 2,
            "button": ButtonConfig(
                id=_uid("w-vitals"),
                position=GridPosition(row=0, col=0, rowSpan=2, colSpan=2),
                label="System Vitals",
                icon=ButtonIcon(kind="material", value="monitoring"),
                colors=ButtonColors(background="#1b1e24", text="#30d158"),
                action=ActionSpec(type="live_info", params={"metric": "system_vitals", "widgetStyle": "apple_vitals"}),
            ).model_dump(),
        },
        {
            "id": "widget-network-1x2",
            "category": "System & Hardware",
            "name": "Network Speed",
            "sizeLabel": "1×2",
            "description": "Live download/upload throughput & LAN IP readout.",
            "accent": "#64d2ff",
            "icon": "wifi",
            "rowSpan": 1,
            "colSpan": 2,
            "button": ButtonConfig(
                id=_uid("w-net"),
                position=GridPosition(row=0, col=0, rowSpan=1, colSpan=2),
                label="Network",
                icon=ButtonIcon(kind="material", value="wifi"),
                colors=ButtonColors(background="#1b1e24", text="#64d2ff"),
                action=ActionSpec(type="live_info", params={"metric": "network", "widgetStyle": "apple_network"}),
            ).model_dump(),
        },
        {
            "id": "widget-storage-1x2",
            "category": "System & Hardware",
            "name": "Disk Storage",
            "sizeLabel": "1×2",
            "description": "Apple Storage-style bar showing free GB and used space.",
            "accent": "#0a84ff",
            "icon": "storage",
            "rowSpan": 1,
            "colSpan": 2,
            "button": ButtonConfig(
                id=_uid("w-disk"),
                position=GridPosition(row=0, col=0, rowSpan=1, colSpan=2),
                label="Macintosh HD",
                icon=ButtonIcon(kind="material", value="storage"),
                colors=ButtonColors(background="#1b1e24", text="#0a84ff"),
                action=ActionSpec(type="live_info", params={"metric": "storage", "widgetStyle": "apple_storage"}),
            ).model_dump(),
        },
        {
            "id": "widget-battery-1x2",
            "category": "System & Hardware",
            "name": "Battery & Power",
            "sizeLabel": "1×2",
            "description": "Shows Mac/laptop charge or connected Bluetooth accessory battery.",
            "accent": "#30d158",
            "icon": "battery",
            "rowSpan": 1,
            "colSpan": 2,
            "button": ButtonConfig(
                id=_uid("w-batt"),
                position=GridPosition(row=0, col=0, rowSpan=1, colSpan=2),
                label="Power",
                icon=ButtonIcon(kind="material", value="battery"),
                colors=ButtonColors(background="#1b1e24", text="#30d158"),
                action=ActionSpec(type="live_info", params={"metric": "battery", "widgetStyle": "apple_battery"}),
            ).model_dump(),
        },
        {
            "id": "widget-uptime-1x2",
            "category": "System & Hardware",
            "name": "System Uptime",
            "sizeLabel": "1×2",
            "description": "Shows host uptime, CPU core count, and 1-minute load average.",
            "accent": "#bf5af2",
            "icon": "memory",
            "rowSpan": 1,
            "colSpan": 2,
            "button": ButtonConfig(
                id=_uid("w-up"),
                position=GridPosition(row=0, col=0, rowSpan=1, colSpan=2),
                label="Uptime",
                icon=ButtonIcon(kind="material", value="memory"),
                colors=ButtonColors(background="#1b1e24", text="#bf5af2"),
                action=ActionSpec(type="live_info", params={"metric": "uptime", "widgetStyle": "apple_uptime"}),
            ).model_dump(),
        },
        # --- Media & Utility ---
        {
            "id": "widget-apple-music-1x3",
            "category": "Media & Utility",
            "name": "Now Playing",
            "sizeLabel": "1×3",
            "description": "Live Spotify / Apple Music banner. Tap to Play/Pause.",
            "accent": "#ff375f",
            "icon": "music_note",
            "rowSpan": 1,
            "colSpan": 3,
            "button": ButtonConfig(
                id=_uid("w-music"),
                position=GridPosition(row=0, col=0, rowSpan=1, colSpan=3),
                label="Now Playing",
                icon=ButtonIcon(kind="material", value="music_note"),
                colors=ButtonColors(background="#1b1e24", text="#ff375f"),
                action=ActionSpec(type="live_info", params={"metric": "now_playing", "widgetStyle": "apple_music", "tapTogglePlay": True}),
            ).model_dump(),
        },
        {
            "id": "widget-apple-music-2x2",
            "category": "Media & Utility",
            "name": "Now Playing Card",
            "sizeLabel": "2×2",
            "description": "Square 2×2 Apple Music tile with album badge and equalizer.",
            "accent": "#ff375f",
            "icon": "music_note",
            "rowSpan": 2,
            "colSpan": 2,
            "button": ButtonConfig(
                id=_uid("w-music2"),
                position=GridPosition(row=0, col=0, rowSpan=2, colSpan=2),
                label="Now Playing",
                icon=ButtonIcon(kind="material", value="music_note"),
                colors=ButtonColors(background="#1b1e24", text="#ff375f"),
                action=ActionSpec(type="live_info", params={"metric": "now_playing", "widgetStyle": "apple_music", "tapTogglePlay": True}),
            ).model_dump(),
        },
        {
            "id": "widget-audio-hud-1x2",
            "category": "Media & Utility",
            "name": "Audio HUD",
            "sizeLabel": "1×2",
            "description": "Live speaker volume & mic status. Tap Speaker Mute, hold Mic Mute.",
            "accent": "#ff9f0a",
            "icon": "volume_up",
            "rowSpan": 1,
            "colSpan": 2,
            "button": ButtonConfig(
                id=_uid("w-aud"),
                position=GridPosition(row=0, col=0, rowSpan=1, colSpan=2),
                label="Audio HUD",
                icon=ButtonIcon(kind="material", value="volume_up"),
                colors=ButtonColors(background="#1b1e24", text="#ff9f0a"),
                action=ActionSpec(type="live_info", params={"metric": "audio_hud", "widgetStyle": "apple_audio"}),
                longPressAction=ActionSpec(type="live_info", params={"metric": "audio_hud", "op": "toggle_mic"}),
            ).model_dump(),
        },
        {
            "id": "widget-weather-1x2",
            "category": "Media & Utility",
            "name": "Weather Strip",
            "sizeLabel": "1×2",
            "description": "Apple Weather sky-blue card with temperature & condition.",
            "accent": "#38bdf8",
            "icon": "wb_sunny",
            "rowSpan": 1,
            "colSpan": 2,
            "button": ButtonConfig(
                id=_uid("w-wx1"),
                position=GridPosition(row=0, col=0, rowSpan=1, colSpan=2),
                label="Weather",
                icon=ButtonIcon(kind="material", value="wb_sunny"),
                colors=ButtonColors(background="#1b1e24", text="#38bdf8"),
                action=ActionSpec(type="live_info", params={"metric": "weather", "widgetStyle": "apple_weather", "city": ""}),
            ).model_dump(),
        },
        {
            "id": "widget-weather-2x2",
            "category": "Media & Utility",
            "name": "Weather Card",
            "sizeLabel": "2×2",
            "description": "2×2 Apple Weather card with city, temperature, and High/Low.",
            "accent": "#38bdf8",
            "icon": "wb_sunny",
            "rowSpan": 2,
            "colSpan": 2,
            "button": ButtonConfig(
                id=_uid("w-wx2"),
                position=GridPosition(row=0, col=0, rowSpan=2, colSpan=2),
                label="Weather",
                icon=ButtonIcon(kind="material", value="wb_sunny"),
                colors=ButtonColors(background="#1b1e24", text="#38bdf8"),
                action=ActionSpec(type="live_info", params={"metric": "weather", "widgetStyle": "apple_weather", "city": ""}),
            ).model_dump(),
        },
        {
            "id": "widget-counter-1x1",
            "category": "Media & Utility",
            "name": "Tap Counter",
            "sizeLabel": "1×1",
            "description": "Tally counter for takes, reps, or commits. Tap +1, hold to Reset.",
            "accent": "#ffd60a",
            "icon": "counter",
            "rowSpan": 1,
            "colSpan": 1,
            "button": ButtonConfig(
                id=_uid("w-cnt"),
                position=GridPosition(row=0, col=0, rowSpan=1, colSpan=1),
                label="Counter",
                icon=ButtonIcon(kind="material", value="add"),
                colors=ButtonColors(background="#1b1e24", text="#ffd60a"),
                action=ActionSpec(type="live_info", params={"metric": "counter", "step": 1, "widgetStyle": "apple_counter"}),
                longPressAction=ActionSpec(type="live_info", params={"metric": "counter", "op": "reset"}),
            ).model_dump(),
        },
        {
            "id": "widget-apple-focus-1x2",
            "category": "Media & Utility",
            "name": "Focus / DND Pill",
            "sizeLabel": "1×2",
            "description": "Wide Control Center style Focus / Do Not Disturb toggle.",
            "accent": "#bf5af2",
            "icon": "do_not_disturb_on",
            "rowSpan": 1,
            "colSpan": 2,
            "button": ButtonConfig(
                id=_uid("w-dnd"),
                position=GridPosition(row=0, col=0, rowSpan=1, colSpan=2),
                label="Focus Off",
                icon=ButtonIcon(kind="material", value="notifications"),
                colors=ButtonColors(background="#1b1e24", text="#8f95a1"),
                action=ActionSpec(type="toggle_state", params={"source": "dnd"}),
                toggle=ToggleSpec(
                    stateSource="dnd",
                    offState=ToggleStateSpec(
                        label="Focus Off",
                        icon=ButtonIcon(kind="material", value="notifications"),
                        colors=ButtonColors(background="#1b1e24", text="#8f95a1"),
                        action=ActionSpec(type="toggle_state", params={"source": "dnd", "active": False}),
                    ),
                    onState=ToggleStateSpec(
                        label="Focus On",
                        icon=ButtonIcon(kind="material", value="do_not_disturb_on"),
                        colors=ButtonColors(background="#1b1e24", text="#bf5af2"),
                        action=ActionSpec(type="toggle_state", params={"source": "dnd", "active": True}),
                    ),
                ),
            ).model_dump(),
        },
        {
            "id": "widget-apple-volume-1x2",
            "category": "Media & Utility",
            "name": "Volume Slider (Wide)",
            "sizeLabel": "1×2",
            "description": "Inline horizontal Control Center volume slider right on the tile.",
            "accent": "#ff9f0a",
            "icon": "tune",
            "rowSpan": 1,
            "colSpan": 2,
            "button": ButtonConfig(
                id=_uid("w-vol"),
                position=GridPosition(row=0, col=0, rowSpan=1, colSpan=2),
                label="Volume",
                icon=ButtonIcon(kind="material", value="volume_up"),
                colors=ButtonColors(background="#1b1e24", text="#ff9f0a"),
                action=ActionSpec(type="media", params={"command": "set_volume", "level": 50}),
            ).model_dump(),
        },
        {
            "id": "widget-apple-volume-2x1",
            "category": "Media & Utility",
            "name": "Volume Slider (Tall)",
            "sizeLabel": "2×1",
            "description": "Inline vertical iOS Control Center volume fader right on the tile.",
            "accent": "#ff9f0a",
            "icon": "tune",
            "rowSpan": 2,
            "colSpan": 1,
            "button": ButtonConfig(
                id=_uid("w-volv"),
                position=GridPosition(row=0, col=0, rowSpan=2, colSpan=1),
                label="Volume",
                icon=ButtonIcon(kind="material", value="volume_up"),
                colors=ButtonColors(background="#1b1e24", text="#ff9f0a"),
                action=ActionSpec(type="media", params={"command": "set_volume", "level": 50}),
            ).model_dump(),
        },
    ]

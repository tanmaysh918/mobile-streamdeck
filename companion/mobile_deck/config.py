"""Configuration schema, OS app-data storage, and migration for Mobile Stream Deck."""

from __future__ import annotations

import json
import os
import secrets
import sys
from pathlib import Path
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

CURRENT_SCHEMA_VERSION = 8


def get_app_data_dir() -> Path:
    """Return the OS-appropriate user application data directory for MobileDeck."""
    override = os.environ.get("MOBILE_DECK_DATA_DIR")
    if override:
        path = Path(override).expanduser()
        path.mkdir(parents=True, exist_ok=True)
        return path

    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support" / "MobileDeck"
    elif sys.platform == "win32":
        appdata = os.environ.get("APPDATA")
        base = (Path(appdata) if appdata else Path.home() / "AppData" / "Roaming") / "MobileDeck"
    else:
        xdg = os.environ.get("XDG_CONFIG_HOME")
        base = (Path(xdg) if xdg else Path.home() / ".config") / "mobile-deck"

    base.mkdir(parents=True, exist_ok=True)
    return base


class GridPosition(BaseModel):
    """Zero-based row/column coordinate inside a page grid."""

    row: int = Field(ge=0)
    col: int = Field(ge=0)
    rowSpan: int = Field(default=1, ge=1)
    colSpan: int = Field(default=1, ge=1)


class ButtonIcon(BaseModel):
    """Visual icon descriptor for a deck button."""

    kind: Literal["material", "emoji", "image"] = "material"
    value: str = "smart_button"


class ButtonColors(BaseModel):
    """Background and foreground colors for a deck button."""

    background: str = "#1E293B"
    text: str = "#F8FAFC"


class ActionSpec(BaseModel):
    """Action definition attached to a button tap or long-press."""

    type: str = Field(min_length=1)
    params: dict[str, Any] = Field(default_factory=dict)


class ToggleStateSpec(BaseModel):
    """Visual + action configuration for a single toggle state (ON or OFF)."""

    label: str
    icon: ButtonIcon
    colors: ButtonColors
    action: ActionSpec


class ToggleSpec(BaseModel):
    """Two-state toggle configuration."""

    onState: ToggleStateSpec
    offState: ToggleStateSpec
    stateSource: Literal["local", "mic_mute", "speaker_mute", "dnd", "dark_mode"] = "local"


class ButtonConfig(BaseModel):
    """Single button definition within a page."""

    id: str = Field(min_length=1)
    position: GridPosition
    label: str
    icon: ButtonIcon = Field(default_factory=ButtonIcon)
    colors: ButtonColors = Field(default_factory=ButtonColors)
    action: ActionSpec
    longPressAction: Optional[ActionSpec] = None
    toggle: Optional[ToggleSpec] = None


class PageConfig(BaseModel):
    """A grid page containing buttons."""

    id: str = Field(min_length=1)
    name: str
    rows: int = Field(default=3, ge=1, le=12)
    cols: int = Field(default=6, ge=1, le=12)
    buttons: list[ButtonConfig] = Field(default_factory=list)


class ProfileConfig(BaseModel):
    """A deck profile optionally bound to foreground app identifiers."""

    id: str = Field(min_length=1)
    name: str
    linkedAppIds: list[str] = Field(default_factory=list)
    pages: list[PageConfig] = Field(default_factory=list)


class PairedDevice(BaseModel):
    """Record of a paired mobile device."""

    deviceId: str
    deviceName: Optional[str] = None
    pairedAt: str
    revoked: bool = False


class SecurityConfig(BaseModel):
    """Companion authentication, allowlist, and rate-limiting settings."""

    pairingToken: str = Field(default_factory=lambda: secrets.token_urlsafe(24))
    pairedDevices: list[PairedDevice] = Field(default_factory=list)
    scriptsEnabled: bool = False
    allowedScripts: dict[str, list[str]] = Field(default_factory=dict)
    maxActionsPerWindow: int = Field(default=25, ge=1)
    rateWindowSeconds: float = Field(default=5.0, gt=0.0)


class ServerSettings(BaseModel):
    """Network and server runtime preferences."""

    host: str = "0.0.0.0"
    port: int = Field(default=8475, ge=1024, le=65535)
    serverName: str = "MobileDeck Companion"
    autostart: bool = False
    tlsEnabled: bool = False
    relayEnabled: bool = False
    relayUrl: str = ""
    relayRoomId: str = Field(default_factory=lambda: secrets.token_urlsafe(12))
    relaySecret: str = Field(default_factory=lambda: secrets.token_urlsafe(24))


class DeckConfig(BaseModel):
    """Root configuration stored as JSON and treated as the single source of truth."""

    schemaVersion: int = CURRENT_SCHEMA_VERSION
    server: ServerSettings = Field(default_factory=ServerSettings)
    security: SecurityConfig = Field(default_factory=SecurityConfig)
    activeProfileId: str = "default"
    profiles: list[ProfileConfig] = Field(default_factory=list)

    def iter_buttons(self) -> list[ButtonConfig]:
        """Return all buttons across all profiles, pages, and nested folder sub-grids."""
        result: list[ButtonConfig] = []

        def _walk(btns: list[ButtonConfig]) -> None:
            for button in btns:
                result.append(button)
                if button.action.type == "folder":
                    raw_nested = button.action.params.get("buttons", [])
                    if isinstance(raw_nested, list):
                        nested_models: list[ButtonConfig] = []
                        for item in raw_nested:
                            if isinstance(item, ButtonConfig):
                                nested_models.append(item)
                            elif isinstance(item, dict):
                                try:
                                    nested_models.append(ButtonConfig.model_validate(item))
                                except Exception:
                                    continue
                        _walk(nested_models)

        for profile in self.profiles:
            for page in profile.pages:
                _walk(page.buttons)
        return result

    def find_button(self, button_id: str) -> Optional[ButtonConfig]:
        """Locate a button by ID across all profiles and pages."""
        for button in self.iter_buttons():
            if button.id == button_id:
                return button
        return None


def create_default_config() -> DeckConfig:
    """Create a clean blank deck configuration with a single empty 3x6 page."""
    return DeckConfig(
        schemaVersion=CURRENT_SCHEMA_VERSION,
        activeProfileId="default",
        profiles=[
            ProfileConfig(
                id="default",
                name="My Deck",
                pages=[
                    PageConfig(
                        id="page-main",
                        name="Main",
                        rows=3,
                        cols=6,
                        buttons=[],
                    )
                ],
            )
        ],
    )


def migrate_config_dict(raw: dict[str, Any]) -> dict[str, Any]:
    """Migrate older config schema dicts forward to CURRENT_SCHEMA_VERSION."""
    version = int(raw.get("schemaVersion", 1))
    if version > CURRENT_SCHEMA_VERSION:
        raise ValueError(
            f"Config schemaVersion {version} is newer than supported {CURRENT_SCHEMA_VERSION}"
        )

    # Clear untouched v1..v6 starter presets so existing installs start with a clean canvas
    if version <= 6:
        profiles = raw.get("profiles", [])
        profile_ids = {p.get("id") for p in profiles if isinstance(p, dict)}
        if profiles and profile_ids.issubset({"default", "coding"}):
            btn_ids = {
                b.get("id")
                for p in profiles
                for page in p.get("pages", [])
                for b in page.get("buttons", [])
                if isinstance(b, dict)
            }
            known_starter_ids = {
                "btn-app-chrome", "btn-app-vscode", "btn-app-spotify", "btn-app-finder",
                "btn-app-explorer", "btn-app-files", "btn-lock", "btn-copy", "btn-paste",
                "btn-undo", "btn-screenshot", "btn-mic-mute", "btn-dnd",
                "btn-vol-slider", "btn-play-pause", "btn-next", "btn-vol-down",
                "btn-vol-up", "btn-vol-mute", "btn-dark-mode", "btn-macro-standup",
                "btn-folder-utils", "btn-live-clock", "btn-live-cpu", "btn-live-ram",
                "btn-code-palette", "btn-code-save", "btn-code-comment",
                "btn-code-finder", "btn-code-back-profile",
            }
            if btn_ids.issubset(known_starter_ids):
                fresh = create_default_config().model_dump()
                raw["profiles"] = fresh["profiles"]
                raw["activeProfileId"] = fresh["activeProfileId"]

    # Upgrade empty 3x5 blank pages from v7 to 3x6 (6 items per row)
    if version <= 7:
        for profile in raw.get("profiles", []):
            if not isinstance(profile, dict):
                continue
            for page in profile.get("pages", []):
                if (
                    isinstance(page, dict)
                    and page.get("rows") == 3
                    and page.get("cols") == 5
                    and not page.get("buttons")
                ):
                    page["cols"] = 6

    raw["schemaVersion"] = CURRENT_SCHEMA_VERSION
    return raw


class ConfigStore:
    """Thread/async-safe JSON persistence wrapper around DeckConfig."""

    def __init__(
        self,
        path: Optional[Path] = None,
        *,
        initial_config: Optional[DeckConfig] = None,
    ) -> None:
        self.path = path or (get_app_data_dir() / "config.json")
        self._initial_config = initial_config
        self.config: DeckConfig = self.load_or_create()

    def load_or_create(self) -> DeckConfig:
        """Load config from disk or persist a freshly generated default config."""
        if not self.path.exists():
            cfg = self._initial_config or create_default_config()
            self.save(cfg)
            return cfg

        raw = json.loads(self.path.read_text(encoding="utf-8"))
        prev_version = int(raw.get("schemaVersion", 1))
        migrated = migrate_config_dict(raw)
        cfg = DeckConfig.model_validate(migrated)
        if prev_version < CURRENT_SCHEMA_VERSION:
            self.save(cfg)
        return cfg

    def save(self, config: Optional[DeckConfig] = None) -> None:
        """Persist the configuration atomically to disk."""
        target = config or self.config
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.path.with_suffix(".json.tmp")
        tmp_path.write_text(
            target.model_dump_json(indent=2),
            encoding="utf-8",
        )
        tmp_path.replace(self.path)
        self.config = target

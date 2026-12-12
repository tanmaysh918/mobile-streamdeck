"""Typed WebSocket protocol models shared with the mobile client."""

from __future__ import annotations

import time
from typing import Annotated, Any, Literal, Optional, Union

from pydantic import BaseModel, Field, TypeAdapter

PROTOCOL_VERSION = "1.0"


def now_ms() -> int:
    """Return current UTC timestamp in milliseconds."""
    return int(time.time() * 1000)


class HelloMessage(BaseModel):
    type: Literal["hello"] = "hello"
    id: Optional[str] = None
    protocolVersion: str = PROTOCOL_VERSION
    serverName: str
    platform: Literal["macos", "windows", "linux"]
    requiresAuth: bool = True


class AuthMessage(BaseModel):
    type: Literal["auth"] = "auth"
    id: Optional[str] = None
    token: str = Field(min_length=1)
    deviceId: str = Field(min_length=1)
    deviceName: Optional[str] = None


class AuthOkMessage(BaseModel):
    type: Literal["auth_ok"] = "auth_ok"
    id: Optional[str] = None
    deviceId: str
    serverVersion: str


class AuthFailMessage(BaseModel):
    type: Literal["auth_fail"] = "auth_fail"
    id: Optional[str] = None
    reason: str


class PingMessage(BaseModel):
    type: Literal["ping"] = "ping"
    id: Optional[str] = None
    clientTime: Optional[int] = None


class PongMessage(BaseModel):
    type: Literal["pong"] = "pong"
    id: Optional[str] = None
    clientTime: Optional[int] = None
    serverTime: int = Field(default_factory=now_ms)


class GetConfigMessage(BaseModel):
    type: Literal["get_config"] = "get_config"
    id: Optional[str] = None


class ConfigMessage(BaseModel):
    type: Literal["config"] = "config"
    id: Optional[str] = None
    config: dict[str, Any]
    appIcons: dict[str, str] = Field(default_factory=dict)
    runningAppIds: list[str] = Field(default_factory=list)


class UpdateConfigMessage(BaseModel):
    type: Literal["update_config"] = "update_config"
    id: Optional[str] = None
    config: dict[str, Any]


class RunActionMessage(BaseModel):
    type: Literal["run_action"] = "run_action"
    id: Optional[str] = None
    buttonId: str = Field(min_length=1)
    trigger: Literal["tap", "long_press"] = "tap"
    paramsOverride: Optional[dict[str, Any]] = None


class ActionResultMessage(BaseModel):
    type: Literal["action_result"] = "action_result"
    id: Optional[str] = None
    buttonId: str
    ok: bool
    error: Optional[str] = None


class StateUpdateMessage(BaseModel):
    type: Literal["state_update"] = "state_update"
    id: Optional[str] = None
    buttonId: str
    state: dict[str, Any]


class ForegroundAppMessage(BaseModel):
    type: Literal["foreground_app"] = "foreground_app"
    id: Optional[str] = None
    appId: str
    title: str


class ListAppsMessage(BaseModel):
    type: Literal["list_apps"] = "list_apps"
    id: Optional[str] = None


class AppsMessage(BaseModel):
    type: Literal["apps"] = "apps"
    id: Optional[str] = None
    apps: list[dict[str, Any]]


class ErrorMessage(BaseModel):
    type: Literal["error"] = "error"
    id: Optional[str] = None
    code: str
    message: str


ClientMessage = Annotated[
    Union[
        AuthMessage,
        PingMessage,
        GetConfigMessage,
        UpdateConfigMessage,
        RunActionMessage,
        ListAppsMessage,
    ],
    Field(discriminator="type"),
]

CLIENT_MESSAGE_ADAPTER: TypeAdapter[ClientMessage] = TypeAdapter(ClientMessage)


def parse_client_message(raw_text: str) -> ClientMessage:
    """Validate and parse an incoming JSON WebSocket frame from a client."""
    return CLIENT_MESSAGE_ADAPTER.validate_json(raw_text)


def sanitize_config_for_client(config_dict: dict[str, Any]) -> dict[str, Any]:
    """Strip sensitive companion-only secrets before sending config to a client."""
    sanitized = dict(config_dict)
    security = dict(sanitized.get("security", {}))
    security.pop("pairingToken", None)
    security.pop("allowedScripts", None)
    sanitized["security"] = security
    server = dict(sanitized.get("server", {}))
    server.pop("relaySecret", None)
    sanitized["server"] = server
    return sanitized

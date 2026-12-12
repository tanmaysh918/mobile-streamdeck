"""Base abstractions for Mobile Stream Deck action handlers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, ClassVar

from ..config import ActionSpec, ConfigStore
from ..platform.base import PlatformAdapter


@dataclass(frozen=True)
class ActionContext:
    """Execution context supplied to every action handler."""

    platform: PlatformAdapter
    store: ConfigStore
    device_id: str
    button_id: str
    params_override: dict[str, Any] | None = None
    macro_depth: int = 0
    registry: Any = None


@dataclass(frozen=True)
class ActionOutcome:
    """Result returned after executing an action."""

    ok: bool
    error: str | None = None


class ActionHandler(ABC):
    """Base class for all registered deck actions."""

    action_type: ClassVar[str]

    @abstractmethod
    async def execute(self, spec: ActionSpec, ctx: ActionContext) -> ActionOutcome:
        """Execute the action described by spec within ctx."""

    def validate_params(self, params: dict[str, Any]) -> None:
        """Optional hook to validate action parameters before execution."""
        return None

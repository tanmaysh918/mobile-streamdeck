"""Folder button action handler (navigation handled client-side)."""

from __future__ import annotations

from typing import Any

from ..config import ActionSpec
from .base import ActionContext, ActionHandler, ActionOutcome
from .registry import register_action


@register_action
class FolderAction(ActionHandler):
    """Represents a folder sub-grid button; mobile opens params.buttons locally."""

    action_type = "folder"

    def validate_params(self, params: dict[str, Any]) -> None:
        buttons = params.get("buttons", [])
        if not isinstance(buttons, list):
            raise ValueError("folder 'buttons' must be a list")

    async def execute(self, spec: ActionSpec, ctx: ActionContext) -> ActionOutcome:
        return ActionOutcome(ok=True)

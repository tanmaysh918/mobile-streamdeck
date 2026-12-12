"""Type text or paste snippet action handler."""

from __future__ import annotations

import asyncio
from typing import Any

from ..config import ActionSpec
from .base import ActionContext, ActionHandler, ActionOutcome
from .registry import register_action


@register_action
class TypeTextAction(ActionHandler):
    """Types literal text or pastes a snippet into the active application."""

    action_type = "type_text"

    def validate_params(self, params: dict[str, Any]) -> None:
        text = params.get("text")
        if not isinstance(text, str) or not text:
            raise ValueError("type_text requires a non-empty 'text' string")

    async def execute(self, spec: ActionSpec, ctx: ActionContext) -> ActionOutcome:
        text = str(spec.params["text"])
        paste = bool(spec.params.get("paste", False))
        await asyncio.to_thread(ctx.platform.type_text, text, paste=paste)
        return ActionOutcome(ok=True)

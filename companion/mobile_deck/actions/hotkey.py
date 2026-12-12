"""Hotkey action handler."""

from __future__ import annotations

import asyncio
from typing import Any

from ..config import ActionSpec
from .base import ActionContext, ActionHandler, ActionOutcome
from .registry import register_action


@register_action
class HotkeyAction(ActionHandler):
    """Sends a keyboard shortcut combination to the host OS."""

    action_type = "hotkey"

    def validate_params(self, params: dict[str, Any]) -> None:
        keys = params.get("keys")
        if not isinstance(keys, list) or not keys or not all(isinstance(k, str) and k.strip() for k in keys):
            raise ValueError("Hotkey action requires a non-empty 'keys' list of strings")

    async def execute(self, spec: ActionSpec, ctx: ActionContext) -> ActionOutcome:
        keys: list[str] = [k.strip() for k in spec.params["keys"]]
        await asyncio.to_thread(ctx.platform.send_hotkey, keys)
        return ActionOutcome(ok=True)

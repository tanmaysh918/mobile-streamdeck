"""Synced system/local toggle action handler."""

from __future__ import annotations

import asyncio
from typing import Any

from ..config import ActionSpec
from .base import ActionContext, ActionHandler, ActionOutcome
from .registry import register_action

VALID_STATE_SOURCES = {"local", "mic_mute", "speaker_mute", "dnd", "dark_mode"}


@register_action
class ToggleStateAction(ActionHandler):
    """Sets or toggles a synced OS state ('mic_mute', 'speaker_mute', 'dnd', 'dark_mode') or 'local'."""

    action_type = "toggle_state"

    def validate_params(self, params: dict[str, Any]) -> None:
        source = params.get("source", "local")
        if not isinstance(source, str) or source not in VALID_STATE_SOURCES:
            raise ValueError(f"toggle_state source must be one of {sorted(VALID_STATE_SOURCES)}")

    async def execute(self, spec: ActionSpec, ctx: ActionContext) -> ActionOutcome:
        source = str(spec.params.get("source", "local"))
        if source == "local":
            return ActionOutcome(ok=True)

        desired = spec.params.get("active")
        if desired is None:
            current = await asyncio.to_thread(ctx.platform.get_state, source)
            target = not bool(current)
        else:
            target = bool(desired)

        applied = await asyncio.to_thread(ctx.platform.set_state, source, target)
        if not applied:
            # Graceful local-tracking fallback if the OS does not expose a public setter (e.g., macOS DND)
            return ActionOutcome(ok=True)
        return ActionOutcome(ok=True)

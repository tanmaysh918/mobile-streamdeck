"""Media playback and volume control action handler."""

from __future__ import annotations

import asyncio
from typing import Any

from ..config import ActionSpec
from ..live_info import invalidate_audio_hud_cache
from .base import ActionContext, ActionHandler, ActionOutcome
from .registry import register_action

VALID_MEDIA_COMMANDS = {
    "play_pause",
    "next",
    "previous",
    "volume_up",
    "volume_down",
    "volume_mute",
    "set_volume",
}


@register_action
class MediaAction(ActionHandler):
    """Control playback (play/pause, next, prev) and system volume."""

    action_type = "media"

    def validate_params(self, params: dict[str, Any]) -> None:
        cmd = params.get("command")
        if not isinstance(cmd, str) or cmd not in VALID_MEDIA_COMMANDS:
            raise ValueError(f"media command must be one of {sorted(VALID_MEDIA_COMMANDS)}")

    async def execute(self, spec: ActionSpec, ctx: ActionContext) -> ActionOutcome:
        command = str(spec.params["command"])
        step = int(spec.params.get("step", 6))

        level = spec.params.get("level")
        if (
            command == "set_volume"
            and ctx.params_override is not None
            and "level" in ctx.params_override
        ):
            level = ctx.params_override["level"]

        parsed_level = int(level) if level is not None else None
        await asyncio.to_thread(
            ctx.platform.media_control,
            command,
            step=step,
            level=parsed_level,
        )
        if command in {"set_volume", "volume_up", "volume_down", "volume_mute"}:
            invalidate_audio_hud_cache()
        return ActionOutcome(ok=True)

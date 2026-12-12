"""System action handler (lock screen, sleep, screenshot, show desktop, mic, Wi-Fi)."""

from __future__ import annotations

import asyncio
from typing import Any

from ..config import ActionSpec
from .base import ActionContext, ActionHandler, ActionOutcome
from .registry import register_action

VALID_SYSTEM_COMMANDS = {
    "lock_screen",
    "sleep",
    "screenshot",
    "show_desktop",
    "toggle_mic",
    "toggle_wifi",
}


@register_action
class SystemAction(ActionHandler):
    """Executes an OS-level system command."""

    action_type = "system"

    def validate_params(self, params: dict[str, Any]) -> None:
        cmd = params.get("command")
        if not isinstance(cmd, str) or cmd not in VALID_SYSTEM_COMMANDS:
            raise ValueError(f"system command must be one of {sorted(VALID_SYSTEM_COMMANDS)}")

    async def execute(self, spec: ActionSpec, ctx: ActionContext) -> ActionOutcome:
        command = str(spec.params["command"])
        await asyncio.to_thread(ctx.platform.system_action, command)
        return ActionOutcome(ok=True)

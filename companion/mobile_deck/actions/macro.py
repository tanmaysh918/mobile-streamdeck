"""Multi-action / sequential macro handler."""

from __future__ import annotations

import asyncio
from typing import Any

from ..config import ActionSpec
from .base import ActionContext, ActionHandler, ActionOutcome
from .registry import default_registry, register_action

MAX_MACRO_DEPTH = 3
MAX_DELAY_MS = 30_000


@register_action
class MacroAction(ActionHandler):
    """Executes an ordered sequence of actions with optional millisecond delays."""

    action_type = "macro"

    def validate_params(self, params: dict[str, Any]) -> None:
        steps = params.get("steps")
        if not isinstance(steps, list) or not steps:
            raise ValueError("macro action requires a non-empty 'steps' list")

    async def execute(self, spec: ActionSpec, ctx: ActionContext) -> ActionOutcome:
        if ctx.macro_depth >= MAX_MACRO_DEPTH:
            return ActionOutcome(ok=False, error="Maximum macro nesting depth exceeded")

        registry = ctx.registry or default_registry
        steps: list[dict[str, Any]] = spec.params["steps"]

        for idx, raw_step in enumerate(steps):
            if not isinstance(raw_step, dict):
                return ActionOutcome(ok=False, error=f"Macro step {idx + 1} must be an object")

            # Format A: {"type": "delay", "ms": 500}
            if raw_step.get("type") == "delay":
                delay_ms = max(0, min(MAX_DELAY_MS, int(raw_step.get("ms", 0))))
                if delay_ms > 0:
                    await asyncio.sleep(delay_ms / 1000.0)
                continue

            # Format B: {"action": {"type": "...", "params": {...}}, "delayMs": 500}
            # or inline {"type": "...", "params": {...}, "delayMs": 500}
            action_data = raw_step.get("action") if isinstance(raw_step.get("action"), dict) else raw_step
            action_spec = ActionSpec.model_validate(action_data)

            step_ctx = ActionContext(
                platform=ctx.platform,
                store=ctx.store,
                device_id=ctx.device_id,
                button_id=ctx.button_id,
                macro_depth=ctx.macro_depth + 1,
                registry=registry,
            )
            outcome = await registry.dispatch(action_spec, step_ctx)
            if not outcome.ok:
                return ActionOutcome(
                    ok=False,
                    error=f"Macro step {idx + 1} ({action_spec.type}) failed: {outcome.error}",
                )

            delay_ms = max(0, min(MAX_DELAY_MS, int(raw_step.get("delayMs", 0))))
            if delay_ms > 0:
                await asyncio.sleep(delay_ms / 1000.0)

        return ActionOutcome(ok=True)

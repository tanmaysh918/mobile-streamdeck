"""Live-info button & Apple-widget action handler."""

from __future__ import annotations

import asyncio
from typing import Any

from ..config import ActionSpec
from ..live_info import interact_live_widget, invalidate_audio_hud_cache, read_live_metric
from .base import ActionContext, ActionHandler, ActionOutcome
from .registry import register_action

VALID_METRICS = {
    "clock",
    "calendar",
    "world_clock",
    "pomodoro",
    "stopwatch",
    "counter",
    "cpu",
    "ram",
    "storage",
    "network",
    "battery",
    "uptime",
    "audio_hud",
    "weather",
    "system_vitals",
    "now_playing",
}

INTERACTIVE_METRICS = {"pomodoro", "stopwatch", "counter"}


@register_action
class LiveInfoAction(ActionHandler):
    """Refreshes a live metric/widget or runs its companion tap/reset interaction."""

    action_type = "live_info"

    def validate_params(self, params: dict[str, Any]) -> None:
        metric = params.get("metric", "clock")
        if not isinstance(metric, str) or metric not in VALID_METRICS:
            raise ValueError(f"live_info metric must be one of {sorted(VALID_METRICS)}")

    async def execute(self, spec: ActionSpec, ctx: ActionContext) -> ActionOutcome:
        metric = str(spec.params.get("metric", "clock"))
        op = str(
            (ctx.params_override or {}).get("op")
            or spec.params.get("op")
            or "toggle"
        )
        if metric == "now_playing" and spec.params.get("tapTogglePlay", True):
            await asyncio.to_thread(ctx.platform.media_control, "play_pause")
            return ActionOutcome(ok=True)
        if metric == "audio_hud":
            cmd = "toggle_mic" if op == "toggle_mic" else "mute"
            if cmd == "toggle_mic":
                await asyncio.to_thread(ctx.platform.system_action, "toggle_mic")
            else:
                await asyncio.to_thread(ctx.platform.media_control, "mute")
            invalidate_audio_hud_cache()
            return ActionOutcome(ok=True)
        if metric in INTERACTIVE_METRICS:
            await asyncio.to_thread(
                interact_live_widget,
                metric,
                ctx.button_id,
                op=op,
                params=spec.params,
            )
            return ActionOutcome(ok=True)
        await asyncio.to_thread(read_live_metric, metric, button_id=ctx.button_id, params=spec.params)
        return ActionOutcome(ok=True)

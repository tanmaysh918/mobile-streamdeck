"""Switch or launch application action handler."""

from __future__ import annotations

import asyncio
from typing import Any

from ..config import ActionSpec
from .base import ActionContext, ActionHandler, ActionOutcome
from .registry import register_action


@register_action
class SwitchAppAction(ActionHandler):
    """Bring a running app to the foreground, or launch it if not running."""

    action_type = "switch_app"

    def validate_params(self, params: dict[str, Any]) -> None:
        app_id = params.get("appId")
        if not isinstance(app_id, str) or not app_id.strip():
            raise ValueError("switch_app requires a non-empty 'appId' string")

    async def execute(self, spec: ActionSpec, ctx: ActionContext) -> ActionOutcome:
        app_id = str(spec.params["appId"]).strip()
        name = spec.params.get("name")
        app_name = str(name).strip() if isinstance(name, str) and name.strip() else None
        await asyncio.to_thread(ctx.platform.switch_or_launch_app, app_id, app_name)
        return ActionOutcome(ok=True)

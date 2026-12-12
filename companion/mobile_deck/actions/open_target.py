"""Open URL, file, or folder action handler."""

from __future__ import annotations

import asyncio
from typing import Any

from ..config import ActionSpec
from .base import ActionContext, ActionHandler, ActionOutcome
from .registry import register_action


@register_action
class OpenTargetAction(ActionHandler):
    """Opens a URL (reusing open browser tabs when allowed), file path, or directory."""

    action_type = "open_target"

    def validate_params(self, params: dict[str, Any]) -> None:
        target = params.get("target")
        if not isinstance(target, str) or not target.strip():
            raise ValueError("open_target requires a non-empty 'target' string")

    async def execute(self, spec: ActionSpec, ctx: ActionContext) -> ActionOutcome:
        target = str(spec.params["target"]).strip()
        raw_browser = spec.params.get("browser")
        browser = str(raw_browser).strip() if isinstance(raw_browser, str) and raw_browser.strip() else None
        reuse_tab = bool(spec.params.get("reuseTab", True))

        if browser is not None or not reuse_tab:
            try:
                await asyncio.to_thread(
                    ctx.platform.open_target, target, browser=browser, reuse_tab=reuse_tab  # type: ignore[call-arg]
                )
            except TypeError:
                await asyncio.to_thread(ctx.platform.open_target, target)
        else:
            await asyncio.to_thread(ctx.platform.open_target, target)
        return ActionOutcome(ok=True)

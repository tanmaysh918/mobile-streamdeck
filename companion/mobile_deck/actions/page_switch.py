"""Page switch button action handler (navigation handled client-side)."""

from __future__ import annotations

from typing import Any

from ..config import ActionSpec
from .base import ActionContext, ActionHandler, ActionOutcome
from .registry import register_action


@register_action
class PageSwitchAction(ActionHandler):
    """Switches pages or profiles on the mobile deck UI."""

    action_type = "page_switch"

    def validate_params(self, params: dict[str, Any]) -> None:
        target = params.get("direction") or params.get("pageId") or params.get("profileId")
        if target is not None and not isinstance(target, str):
            raise ValueError("page_switch target must be a string")

    async def execute(self, spec: ActionSpec, ctx: ActionContext) -> ActionOutcome:
        return ActionOutcome(ok=True)

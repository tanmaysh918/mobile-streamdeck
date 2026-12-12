"""Allowlisted local script/command runner (OFF by default)."""

from __future__ import annotations

import asyncio
from typing import Any

from ..config import ActionSpec
from .base import ActionContext, ActionHandler, ActionOutcome
from .registry import register_action

SCRIPT_TIMEOUT_SECONDS = 15.0


@register_action
class RunScriptAction(ActionHandler):
    """Execute a pre-approved command from companion security.allowedScripts."""

    action_type = "run_script"

    def validate_params(self, params: dict[str, Any]) -> None:
        script_id = params.get("scriptId")
        if not isinstance(script_id, str) or not script_id.strip():
            raise ValueError("run_script requires a non-empty 'scriptId' key")

    async def execute(self, spec: ActionSpec, ctx: ActionContext) -> ActionOutcome:
        sec = ctx.store.config.security
        if not sec.scriptsEnabled:
            return ActionOutcome(
                ok=False,
                error="Script execution is disabled (set security.scriptsEnabled=true in companion config.json)",
            )

        script_id = str(spec.params["scriptId"]).strip()
        argv = sec.allowedScripts.get(script_id)
        if not argv or not isinstance(argv, list) or not all(isinstance(a, str) and a for a in argv):
            return ActionOutcome(
                ok=False,
                error=f"Script {script_id!r} is not on the companion allowlist",
            )

        try:
            proc = await asyncio.create_subprocess_exec(
                *argv,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            _stdout, stderr = await asyncio.wait_for(
                proc.communicate(),
                timeout=SCRIPT_TIMEOUT_SECONDS,
            )
        except asyncio.TimeoutError:
            return ActionOutcome(ok=False, error=f"Script {script_id!r} timed out")
        except Exception as exc:
            return ActionOutcome(ok=False, error=f"Failed to run script {script_id!r}: {exc}")

        if proc.returncode != 0:
            err_msg = stderr.decode("utf-8", errors="ignore").strip()
            return ActionOutcome(
                ok=False,
                error=err_msg or f"Script {script_id!r} exited with code {proc.returncode}",
            )
        return ActionOutcome(ok=True)

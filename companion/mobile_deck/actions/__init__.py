"""Action package exporting the auto-discovered default_registry."""

from __future__ import annotations

from .base import ActionContext, ActionHandler, ActionOutcome
from .registry import ActionRegistry, default_registry, register_action

default_registry.discover(__name__)

__all__ = [
    "ActionContext",
    "ActionHandler",
    "ActionOutcome",
    "ActionRegistry",
    "default_registry",
    "register_action",
]

"""Auto-discovering ActionRegistry so adding an action requires only one file."""

from __future__ import annotations

import importlib
import pkgutil
import sys
from typing import Type

from ..config import ActionSpec
from .base import ActionContext, ActionHandler, ActionOutcome

BUILTIN_ACTION_MODULES = (
    "folder",
    "hotkey",
    "live_info",
    "macro",
    "media",
    "open_target",
    "page_switch",
    "run_script",
    "switch_app",
    "system",
    "toggle",
    "type_text",
)


class ActionRegistry:
    """Maps action type names to ActionHandler instances."""

    def __init__(self) -> None:
        self._handlers: dict[str, ActionHandler] = {}

    def register(self, handler_cls: Type[ActionHandler]) -> Type[ActionHandler]:
        """Register an ActionHandler subclass under its action_type."""
        action_type = getattr(handler_cls, "action_type", "").strip()
        if not action_type:
            raise ValueError(f"{handler_cls.__name__} must define a non-empty action_type")
        self._handlers[action_type] = handler_cls()
        return handler_cls

    def get(self, action_type: str) -> ActionHandler | None:
        return self._handlers.get(action_type)

    def registered_types(self) -> list[str]:
        return sorted(self._handlers.keys())

    async def dispatch(self, spec: ActionSpec, ctx: ActionContext) -> ActionOutcome:
        """Look up and execute an action, turning exceptions into ActionOutcome."""
        handler = self._handlers.get(spec.type)
        if handler is None:
            return ActionOutcome(ok=False, error=f"Unknown action type: {spec.type}")

        try:
            handler.validate_params(spec.params)
            return await handler.execute(spec, ctx)
        except Exception as exc:
            return ActionOutcome(ok=False, error=str(exc))

    def discover(self, package_name: str = "mobile_deck.actions") -> None:
        """Import all sibling modules in mobile_deck.actions to trigger @register_action."""
        pkg = importlib.import_module(package_name)
        pkg_path = getattr(pkg, "__path__", None)
        discovered_names: set[str] = set()
        if pkg_path:
            for module_info in pkgutil.iter_modules(pkg_path):
                if module_info.name in {"base", "registry", "__init__"} or module_info.name.startswith("_"):
                    continue
                discovered_names.add(module_info.name)
                importlib.import_module(f"{package_name}.{module_info.name}")

        # Inside frozen bundles (e.g. PyInstaller PYZ), pkgutil.iter_modules can return empty.
        if package_name == "mobile_deck.actions" and (getattr(sys, "frozen", False) or not discovered_names):
            for mod_name in BUILTIN_ACTION_MODULES:
                importlib.import_module(f"{package_name}.{mod_name}")


default_registry = ActionRegistry()


def register_action(cls: Type[ActionHandler]) -> Type[ActionHandler]:
    """Class decorator that registers an ActionHandler with the default registry."""
    return default_registry.register(cls)

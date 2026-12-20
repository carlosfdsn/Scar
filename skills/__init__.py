"""Decorator-based slash command registry. Drop a .py file here to add a skill."""
from __future__ import annotations

import importlib
import pkgutil
from collections.abc import Callable

ROUTES: dict[str, Callable] = {}


def skill(name: str):
    def register(handler: Callable):
        key = name.lower().lstrip("/")
        if key in ROUTES:
            raise ValueError(f"Duplicate skill: /{key}")
        ROUTES[key] = handler
        return handler
    return register


def load_skills() -> None:
    for module in pkgutil.iter_modules(__path__):
        if not module.name.startswith("_"):
            importlib.import_module(f"{__name__}.{module.name}")


def route(command: str, engine) -> dict:
    name, _, query = command[1:].partition(" ")
    handler = ROUTES.get(name.lower())
    if handler is None:
        raise ValueError(f"Unknown skill /{name}. Available: " + ", ".join("/" + key for key in sorted(ROUTES)))
    return handler(query.strip(), engine)

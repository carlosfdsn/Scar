"""Request-scoped UI language for deterministic skills."""
from contextvars import ContextVar

language = ContextVar("cater_language", default="pt")

def current_language() -> str:
    return language.get()

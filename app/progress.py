"""Short-lived progress for an active local command."""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from threading import RLock

_current: ContextVar[str | None] = ContextVar("cater_progress_id", default=None)
_lock = RLock()
_active: dict[str, dict[str, str]] = {}


@contextmanager
def track(progress_id: str | None):
    if not progress_id:
        yield
        return
    with _lock:
        _active[progress_id] = {"stage": "command", "detail": ""}
    token = _current.set(progress_id)
    try:
        yield
    finally:
        _current.reset(token)
        with _lock:
            _active.pop(progress_id, None)


def report(stage: str, detail: str = "") -> None:
    progress_id = _current.get()
    if progress_id:
        with _lock:
            if progress_id in _active:
                _active[progress_id] = {"stage": stage, "detail": detail[:120]}


def current(progress_id: str) -> dict[str, str] | None:
    with _lock:
        value = _active.get(progress_id)
        return value.copy() if value else None

from __future__ import annotations

from datetime import datetime, timezone
from time import monotonic
from threading import RLock
from uuid import uuid4

from .config import STATE_FILE, load_json, save_json


class State:
    def __init__(self) -> None:
        self.lock = RLock()
        self.data = load_json(STATE_FILE, {"history": [], "notes": [], "clipboard": []})
        self.pending: dict[str, tuple[str, dict]] = {}
        self.events: list[dict] = []
        self.mascot = "idle"

    def persist(self) -> None:
        save_json(STATE_FILE, self.data)

    def record(self, command: str, result: dict) -> None:
        with self.lock:
            self.data["history"] = ([{"command": command, "at": now(), "ok": result.get("ok", False)}]
                                    + self.data["history"])[:100]
            self.persist()

    def event(self, kind: str, message: str, **details) -> None:
        with self.lock:
            self.events.insert(0, {"id": uuid4().hex, "kind": kind, "message": message,
                                   "at": now(), **details})
            self.events = self.events[:30]
            if kind in {"download", "timer"}:
                self.mascot = "idea"

    def confirm(self, label: str, action: dict) -> dict:
        token = uuid4().hex
        with self.lock:
            now = monotonic()
            self.pending = {key: item for key, item in self.pending.items() if item[1].get("_expires_at", 0) > now}
            self.pending[token] = (label, {**action, "_expires_at": now + 300})
        return {"ok": True, "message": label, "confirm": token, "state": "thinking"}

    def consume(self, token: str) -> dict:
        with self.lock:
            item = self.pending.pop(token, None)
        if not item or item[1].get("_expires_at", 0) <= monotonic():
            raise ValueError("Confirmation expired or was already used.")
        return item[1]


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

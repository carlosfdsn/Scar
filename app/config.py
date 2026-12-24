from __future__ import annotations

import json
import os
from pathlib import Path
from threading import RLock

from .hotkey import DEFAULT_HOTKEY, parse_hotkey


HOME = Path.home()
DATA_DIR = Path(os.environ.get("SCAR_DATA_DIR", HOME / ".scar")).expanduser()
SETTINGS_FILE = DATA_DIR / "settings.json"
STATE_FILE = DATA_DIR / "state.json"


def defaults() -> dict:
    return {
        "directories": {
            "downloads": str(HOME / "Downloads"),
            "documents": str(HOME / "Documents"),
            "desktop": str(HOME / "Desktop"),
            "projects": str(HOME / "Projects"),
            "backups": str(HOME / "Backups"),
        },
        "watched": [],
        "aliases": {"github": "gh", "youtube": "yt"},
        "editor": "code",
        "alerts_paused": False,
        "quickbar_hotkey": DEFAULT_HOTKEY,
    }


def save_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    temporary.replace(path)


def load_json(path: Path, default: dict) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return default


class Settings:
    def __init__(self) -> None:
        self._lock = RLock()
        self.index = None
        self.data = defaults()
        stored = load_json(SETTINGS_FILE, {})
        for key in ("directories", "aliases"):
            if isinstance(stored.get(key), dict):
                self.data[key].update(stored[key])
        for key in ("watched", "editor"):
            if key in stored:
                self.data[key] = stored[key]
        if isinstance(stored.get("alerts_paused"), bool):
            self.data["alerts_paused"] = stored["alerts_paused"]
        if isinstance(stored.get("quickbar_hotkey"), str):
            try:
                self.data["quickbar_hotkey"] = parse_hotkey(stored["quickbar_hotkey"]).label
            except ValueError:
                pass

    def save(self) -> None:
        with self._lock:
            save_json(SETTINGS_FILE, self.data)

    @property
    def alerts_paused(self) -> bool:
        with self._lock:
            return self.data["alerts_paused"]

    def set_alerts_paused(self, paused: bool) -> None:
        with self._lock:
            self.data["alerts_paused"] = paused
            self.save()

    @property
    def quickbar_hotkey(self) -> str:
        with self._lock:
            return self.data["quickbar_hotkey"]

    def set_quickbar_hotkey(self, shortcut: str) -> None:
        with self._lock:
            self.data["quickbar_hotkey"] = parse_hotkey(shortcut).label
            self.save()

    @property
    def roots(self) -> list[Path]:
        values = list(self.data["directories"].values()) + self.data["watched"]
        return [Path(value).expanduser().resolve() for value in values]

    def allowed(self, path: Path) -> Path:
        resolved = path.expanduser().resolve()
        if not any(resolved == root or root in resolved.parents for root in self.roots):
            raise ValueError("Path is outside configured folders. Add a folder with watch first.")
        return resolved

    def find(self, query: str, *, kind: str = "any") -> list[Path]:
        query = query.strip().strip('"').strip("'")
        if not query.strip():
            raise ValueError("A file or folder name is required.")
        candidate = Path(query).expanduser()
        if candidate.is_absolute():
            path = self.allowed(candidate)
            return [path] if path.exists() else []
        if ".." in candidate.parts:
            raise ValueError("Parent path segments are not allowed.")
        if self.index is not None:
            return self.index.search(query, kind=kind)
        matches: list[Path] = []
        needle = query.casefold()
        for root in self.roots:
            if not root.is_dir():
                continue
            direct = root / candidate
            if direct.exists():
                matches.append(self.allowed(direct))
            try:
                for item in root.iterdir():
                    if item.name.casefold() == needle or needle in item.name.casefold():
                        allowed = self.allowed(item)
                        if allowed not in matches:
                            matches.append(allowed)
            except PermissionError:
                continue
        if kind == "dir":
            matches = [item for item in matches if item.is_dir()]
        elif kind == "file":
            matches = [item for item in matches if item.is_file()]
        return matches[:30]

"""Local, persistent execution audit with data minimization."""
from __future__ import annotations
import sqlite3
import time
from threading import RLock
from pathlib import Path
from contextlib import closing
from datetime import datetime, timezone


class Timeline:
    def __init__(self, path):
        self.path = Path(path)
        self.lock = RLock()
        self.last_files = {}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS activity (id INTEGER PRIMARY KEY, at TEXT, kind TEXT, project TEXT, ok INTEGER)")
            if "detail" not in {row[1] for row in db.execute("PRAGMA table_info(activity)")}:
                db.execute("ALTER TABLE activity ADD COLUMN detail TEXT NOT NULL DEFAULT ''")

    def record(self, kind, project, ok, detail=""):
        with closing(sqlite3.connect(self.path, timeout=10)) as db, db:
            db.execute("INSERT INTO activity(at,kind,project,ok,detail) VALUES(?,?,?,?,?)",
                       (datetime.now(timezone.utc).isoformat(timespec="seconds"), kind[:80], project[:100], bool(ok), detail[:1024]))

    def file_event(self, kind, path, settings, projects):
        raw=Path(path)
        if raw.is_symlink() or any(part.startswith(".") or part.casefold() in {"node_modules","venv","__pycache__","build","dist"} for part in raw.parts):
            return
        if raw.suffix.lower() in {".sqlite3",".db",".tmp",".pyc"} or any(word in raw.name.lower() for word in ("secret","credential","password","token","private_key")):
            return
        try:
            path=settings.allowed(raw)
        except (OSError,ValueError):
            return
        with projects.lock:
            matches=[item for item in projects.projects if Path(item["path"]) in path.parents]
        project=max(matches,key=lambda item:len(Path(item["path"]).parts))["name"] if matches else ""
        now=time.monotonic()
        with self.lock:
            event_key=(kind,str(path))
            if now-self.last_files.get(event_key,-1000)<3:
                return
            self.last_files[event_key]=now
            if len(self.last_files)>10000:
                self.last_files={key:stamp for key,stamp in self.last_files.items() if now-stamp<60}
            self.record(kind,project,True,str(path))

    def recent(self, limit=30, query=""):
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            return [dict(row) for row in db.execute("SELECT at,kind,project,ok,detail FROM activity WHERE instr(lower(kind || ' ' || project || ' ' || detail),lower(?))>0 OR ?='' ORDER BY id DESC LIMIT ?", (query,query,min(limit,100)))]

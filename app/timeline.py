"""Local, persistent execution audit with data minimization."""
from __future__ import annotations
import sqlite3
import time
from threading import RLock
from pathlib import Path
from contextlib import closing
from datetime import datetime, timezone


def permitted_activity_path(path: Path) -> bool:
    """Exclude generated, hidden and commonly sensitive paths from activity metadata."""
    excluded = {"node_modules","venv","__pycache__","build","dist"}
    sensitive = ("secret","credential","password","token","private_key","id_rsa","id_ed25519")
    return (not path.is_symlink()
            and not any(part.startswith(".") or part.casefold() in excluded for part in path.parts)
            and path.suffix.lower() not in {".sqlite3",".db",".tmp",".pyc",".pem",".key"}
            and not any(word in path.name.casefold() for word in sensitive))


class Timeline:
    def __init__(self, path):
        self.path = Path(path)
        self.lock = RLock()
        self.last_files = {}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS activity (id INTEGER PRIMARY KEY, at TEXT, kind TEXT, project TEXT, ok INTEGER)")
            columns = {row[1] for row in db.execute("PRAGMA table_info(activity)")}
            if "detail" not in columns:
                db.execute("ALTER TABLE activity ADD COLUMN detail TEXT NOT NULL DEFAULT ''")
            if "project_id" not in columns:
                db.execute("ALTER TABLE activity ADD COLUMN project_id TEXT")
            if "outcome" not in columns:
                db.execute("ALTER TABLE activity ADD COLUMN outcome TEXT NOT NULL DEFAULT ''")
            if "context_visible" not in columns:
                db.execute("ALTER TABLE activity ADD COLUMN context_visible INTEGER NOT NULL DEFAULT 1")
            db.execute("CREATE TABLE IF NOT EXISTS context_preferences (id INTEGER PRIMARY KEY CHECK(id=1), enabled INTEGER NOT NULL DEFAULT 1, after_id INTEGER NOT NULL DEFAULT 0)")
            db.execute("INSERT OR IGNORE INTO context_preferences(id) VALUES (1)")
            db.execute("CREATE INDEX IF NOT EXISTS context_activity_at ON activity(at,id)")
            db.execute("CREATE INDEX IF NOT EXISTS context_activity_project ON activity(project_id,id)")

    def record(self, kind, project, ok, detail="", *, project_id="", outcome=None):
        with closing(sqlite3.connect(self.path, timeout=10)) as db, db:
            cursor = db.execute("""INSERT INTO activity(at,kind,project,ok,detail,project_id,outcome,context_visible)
                          VALUES(?,?,?,?,?,?,?,(SELECT enabled FROM context_preferences WHERE id=1))""",
                       (datetime.now(timezone.utc).isoformat(timespec="seconds"), kind[:80], project[:100],
                        bool(ok), detail[:1024], project_id, outcome or ("ok" if ok else "failed")))
            return cursor.lastrowid

    def finish(self, identifier, ok):
        with closing(sqlite3.connect(self.path, timeout=10)) as db, db:
            db.execute("UPDATE activity SET ok=?,outcome=? WHERE id=? AND outcome='pending'",
                       (bool(ok), "ok" if ok else "failed", identifier))

    def file_event(self, kind, path, settings, projects):
        raw=Path(path)
        if not permitted_activity_path(raw):
            return
        try:
            path=settings.allowed(raw)
        except (OSError,ValueError):
            return
        if not permitted_activity_path(path):
            return
        with projects.lock:
            matches=[item for item in projects.projects if Path(item["path"]) in path.parents]
        project=max(matches,key=lambda item:len(Path(item["path"]).parts)) if matches else {}
        now=time.monotonic()
        with self.lock:
            event_key=(kind,str(path))
            if now-self.last_files.get(event_key,-1000)<3:
                return
            self.last_files[event_key]=now
            if len(self.last_files)>10000:
                self.last_files={key:stamp for key,stamp in self.last_files.items() if now-stamp<60}
                if len(self.last_files)>10000:
                    self.last_files=dict(list(self.last_files.items())[-5000:])
            self.record(kind,project.get("name",""),True,str(path),project_id=project.get("id",""))

    def recent(self, limit=30, query=""):
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            return [dict(row) for row in db.execute("SELECT id,at,kind,project,ok,detail,project_id FROM activity WHERE instr(lower(kind || ' ' || project || ' ' || detail),lower(?))>0 OR ?='' ORDER BY id DESC LIMIT ?", (query,query,min(limit,100)))]

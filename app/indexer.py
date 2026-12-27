"""SQLite file map, maintained by watchdog and periodic reconciliation scans."""
from __future__ import annotations

import os
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from itertools import chain
from pathlib import Path

from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

from .actions import DOWNLOAD_TYPES
from .config import DATA_DIR, Settings
from .state import State


class FileIndex:
    def __init__(self, settings: Settings, state: State, interval: int = 300) -> None:
        self.settings, self.state, self.interval = settings, state, interval
        self.automations = None
        self.content_index = None
        self.event_bus = None
        self.db_path = DATA_DIR / "files.sqlite3"
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.stop_event = threading.Event()
        self.observer: Observer | None = None
        self.thread: threading.Thread | None = None
        self.ready = False
        self.scanning = False
        self.generation = 0
        self.wake = threading.Event()
        self.last_scan: str | None = None
        self._init_db()

    @contextmanager
    def _connect(self):
        connection = sqlite3.connect(self.db_path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout=10000")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _init_db(self):
        with self._connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("""CREATE TABLE IF NOT EXISTS files (
                path TEXT PRIMARY KEY, root TEXT NOT NULL, name TEXT NOT NULL,
                name_lower TEXT NOT NULL, extension TEXT NOT NULL, type TEXT NOT NULL,
                size INTEGER NOT NULL, modified REAL NOT NULL, parent TEXT NOT NULL,
                generation INTEGER NOT NULL DEFAULT 0
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS files_name ON files(name_lower)")
            db.execute("CREATE INDEX IF NOT EXISTS files_root ON files(root)")

    def _root_for(self, path: Path) -> Path | None:
        resolved = path.resolve()
        for root in self.settings.roots:
            if resolved == root or root in resolved.parents:
                return root
        return None

    def _row(self, path: Path, root: Path, generation: int):
        if path.is_symlink():
            return None
        try:
            stat = path.stat()
        except OSError:
            return None
        kind = "folder" if path.is_dir() else "archive" if path.name.lower().endswith((".zip", ".tar", ".tar.gz", ".tgz", ".rar", ".7z")) else "file"
        extension = ".tar.gz" if path.name.lower().endswith(".tar.gz") else path.suffix.lower()
        return (str(path), str(root), path.name, path.name.casefold(), extension,
                kind, stat.st_size if kind != "folder" else 0, stat.st_mtime, str(path.parent), generation)

    def upsert(self, path: Path) -> None:
        root = self._root_for(path)
        if root is None or not path.exists() or path.is_symlink():
            return
        with self.lock, self._connect() as db:
            row = self._row(path, root, self.generation)
            if row:
                db.execute("""INSERT INTO files VALUES (?,?,?,?,?,?,?,?,?,?)
                    ON CONFLICT(path) DO UPDATE SET name=excluded.name, name_lower=excluded.name_lower,
                    extension=excluded.extension, type=excluded.type, size=excluded.size,
                    modified=excluded.modified, parent=excluded.parent,
                    generation=excluded.generation""", row)
        if self.content_index:
            self.content_index.upsert(path)

    def remove(self, path: Path) -> None:
        with self.lock, self._connect() as db:
            prefix = str(path) + os.sep
            db.execute("DELETE FROM files WHERE path=? OR substr(path,1,length(?))=?", (str(path), prefix, prefix))
        if self.content_index:
            self.content_index.remove(path)

    def scan(self) -> None:
        self.scanning = True
        self.state.mascot = "thinking"
        generation = int(datetime.now().timestamp() * 1000)
        self.generation = generation
        try:
            roots = list(dict.fromkeys(self.settings.roots))
            for root in roots:
                if self.stop_event.is_set():
                    return
                if not root.is_dir():
                    with self.lock, self._connect() as db:
                        db.execute("DELETE FROM files WHERE root=?", (str(root),))
                    continue
                batch = []
                for current, dirs, files in os.walk(root, followlinks=False):
                    if self.stop_event.is_set():
                        return
                    folder = Path(current)
                    dirs[:] = [name for name in dirs if not (folder / name).is_symlink()]
                    for name in chain(dirs, files):
                        row = self._row(folder / name, root, generation)
                        if row:
                            batch.append(row)
                            if len(batch) >= 500:
                                self._write_batch(batch)
                                batch.clear()
                if batch:
                    self._write_batch(batch)
                with self.lock, self._connect() as db:
                    db.execute("DELETE FROM files WHERE root=? AND generation != ?", (str(root), generation))
            if self.content_index and not self.stop_event.is_set():
                self.content_index.refresh_all()
            self.last_scan = datetime.now(timezone.utc).isoformat(timespec="seconds")
            self.ready = True
            if self.event_bus:
                self.event_bus.publish("index.refreshed",None)
        finally:
            self.scanning = False
            if self.state.mascot == "thinking":
                self.state.mascot = "sleeping"

    def _write_batch(self, rows: list[tuple]):
        with self.lock, self._connect() as db:
            db.executemany("""INSERT INTO files VALUES (?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(path) DO UPDATE SET root=excluded.root, name=excluded.name,
                name_lower=excluded.name_lower, extension=excluded.extension, type=excluded.type,
                size=excluded.size, modified=excluded.modified, parent=excluded.parent,
                generation=excluded.generation""", rows)

    def search(self, query: str, kind: str = "any", fuzzy: bool = False) -> list[Path]:
        needle = Path(query).name.casefold()
        type_filter = "AND type = 'folder'" if kind == "dir" else "AND type != 'folder'" if kind == "file" else ""
        # Exact names first, then bounded substring matches. All values are parameterized.
        escaped = needle.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        with self.lock, self._connect() as db:
            rows = db.execute(f"""SELECT path FROM files WHERE name_lower LIKE ? ESCAPE '\\'
                {type_filter} ORDER BY CASE WHEN name_lower = ? THEN 0 ELSE 1 END,
                LENGTH(path), modified DESC LIMIT 30""", (f"%{escaped}%", needle)).fetchall()
        if fuzzy and not rows and len(needle) >= 3:
            from difflib import SequenceMatcher
            with self.lock, self._connect() as db:
                candidates = db.execute(f"SELECT path,name_lower FROM files WHERE 1=1 {type_filter} ORDER BY modified DESC LIMIT 3000").fetchall()
            ranked = [(SequenceMatcher(None, needle, row["name_lower"]).ratio(), row) for row in candidates]
            rows = [row for score,row in sorted(ranked,key=lambda pair:pair[0],reverse=True)[:30] if score >= .72]
        found = []
        for row in rows:
            path = Path(row["path"])
            try:
                allowed = self.settings.allowed(path)
                if allowed.exists():
                    found.append(allowed)
            except ValueError:
                continue
        return found

    def search_content(self, query: str) -> list[dict]:
        # Opt-in, bounded text search. No file contents are kept in the database.
        query = query.strip().casefold()
        if self.content_index and self.content_index.roots():
            return self.content_index.search(query)
        if len(query) < 2 or len(query) > 200:
            raise ValueError("Enter 2–200 characters.")
        extensions = (".txt", ".md", ".py", ".go", ".rs", ".js", ".ts", ".html", ".css", ".json", ".csv")
        with self.lock, self._connect() as db:
            rows = db.execute("SELECT path FROM files WHERE type='file' AND size<=131072 AND extension IN ("+
                              ",".join("?" for _ in extensions)+") ORDER BY modified DESC LIMIT 1000", extensions).fetchall()
        found = []
        for row in rows:
            raw = Path(row["path"])
            if raw.is_symlink() or any(part.startswith(".") or part.casefold() in {"node_modules","venv","__pycache__"} for part in raw.parts):
                continue
            if any(word in raw.name.casefold() for word in ("secret","credential","password","token","private_key")):
                continue
            try:
                path = self.settings.allowed(raw)
                with path.open("rb") as file:
                    data = file.read(131073)
                if len(data) > 131072:
                    continue
                text = data.decode("utf-8-sig")
                if query in text.casefold():
                    found.append({"path": str(path)})
                    if len(found) == 30:
                        break
            except (OSError, ValueError, UnicodeError):
                continue
        return found

    def recent_archive(self, root: Path) -> Path | None:
        with self.lock, self._connect() as db:
            rows = db.execute("SELECT path FROM files WHERE root=? AND type='archive' ORDER BY modified DESC LIMIT 10", (str(root.resolve()),)).fetchall()
        for row in rows:
            path = Path(row["path"])
            if path.is_file() and path.name.lower().endswith((".zip", ".tar", ".tar.gz", ".tgz")):
                return path
        return None

    def largest(self, folder: Path) -> list[dict]:
        prefix = str(folder.resolve()) + os.sep
        with self.lock, self._connect() as db:
            rows = db.execute("""SELECT path,size FROM files WHERE type!='folder'
                AND substr(path,1,length(?))=? ORDER BY size DESC LIMIT 10""", (prefix, prefix)).fetchall()
        return [{"path": row["path"], "bytes": row["size"]} for row in rows]

    def status(self) -> dict:
        with self.lock, self._connect() as db:
            count = db.execute("SELECT COUNT(*) FROM files").fetchone()[0]
        return {"ready": self.ready, "scanning": self.scanning, "files": count, "last_scan": self.last_scan}

    def start(self) -> None:
        handler = _Handler(self)
        self.observer = Observer()
        for root in dict.fromkeys(self.settings.roots):
            if root.is_dir():
                self.observer.schedule(handler, str(root), recursive=True)
        self.observer.start()
        self.thread = threading.Thread(target=self._loop, name="scar-indexer", daemon=True)
        self.thread.start()

    def _loop(self):
        while not self.stop_event.is_set():
            try:
                self.scan()
            except (OSError, sqlite3.Error) as exc:
                self.state.event("index_error", f"Indexer error: {exc}")
            self.wake.wait(self.interval)
            self.wake.clear()

    def add_root(self, path: Path):
        if self.observer and path.is_dir():
            self.observer.schedule(_Handler(self), str(path), recursive=True)
        self.wake.set()

    def stop(self):
        self.stop_event.set()
        self.wake.set()
        if self.observer:
            self.observer.stop()
            self.observer.join(timeout=3)
        if self.thread:
            self.thread.join(timeout=3)


class _Handler(FileSystemEventHandler):
    def __init__(self, index: FileIndex):
        self.index = index

    def publish(self, topic, path):
        if self.index.event_bus:
            self.index.event_bus.publish(topic,path)

    def on_created(self, event):
        path = Path(event.src_path)
        self.index.upsert(path)
        if not event.is_directory:
            self.publish("file.created",path)
            if self.index.automations and not self.index.event_bus:
                self.index.automations.file_created(path)
        if not event.is_directory and (path.suffix.lower() in DOWNLOAD_TYPES or path.name.lower().endswith(".tar.gz")):
            self.index.state.event("download", f"New file: {path.name}", path=str(path))

    def on_modified(self, event):
        self.index.upsert(Path(event.src_path))
        if not event.is_directory:
            self.publish("file.modified",Path(event.src_path))

    def on_deleted(self, event):
        self.index.remove(Path(event.src_path))
        if not event.is_directory:
            self.publish("file.deleted",Path(event.src_path))

    def on_moved(self, event):
        self.index.remove(Path(event.src_path))
        destination = Path(event.dest_path)
        self.index.upsert(destination)
        if not event.is_directory:
            self.publish("file.deleted",Path(event.src_path))
            self.publish("file.moved",destination)
            if self.index.automations and not self.index.event_bus:
                self.index.automations.file_created(destination)
        if event.is_directory:
            for current, dirs, files in os.walk(destination, followlinks=False):
                folder = Path(current)
                dirs[:] = [name for name in dirs if not (folder / name).is_symlink()]
                for name in [*dirs, *files]:
                    self.index.upsert(folder / name)

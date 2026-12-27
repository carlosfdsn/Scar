"""A reversible journal of file moves. Never deletes or overwrites during undo."""
from __future__ import annotations
import hashlib
import sqlite3
import threading
from pathlib import Path
from contextlib import closing


def fingerprint(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024*1024), b""):
            h.update(block)
    return h.hexdigest()


class MoveJournal:
    def __init__(self, path, settings):
        self.path, self.settings = Path(path), settings
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS moves(id INTEGER PRIMARY KEY, batch TEXT,
                source TEXT, destination TEXT, hash TEXT, status TEXT)""")

    def move(self, source, destination, batch):
        with self.lock, closing(sqlite3.connect(self.path)) as db:
            source, destination = Path(source), Path(destination)
            if source.is_symlink() or destination.is_symlink():
                raise ValueError("Symlink moves are not supported.")
            source, destination = self.settings.allowed(source), self.settings.allowed(destination)
            if not source.is_file() or destination.exists():
                raise ValueError("Source is invalid or destination exists.")
            digest = fingerprint(source)
            with db:
                row = db.execute("INSERT INTO moves(batch,source,destination,hash,status) VALUES(?,?,?,?,'prepared')",
                                 (batch,str(source),str(destination),digest)).lastrowid
            # Both moves are within the same folder tree. No overwrite on Windows.
            source.rename(destination)
            with db:
                db.execute("UPDATE moves SET status='moved' WHERE id=?", (row,))

    def latest(self):
        with self.lock, closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT batch FROM moves WHERE status IN ('moved','prepared') ORDER BY id DESC LIMIT 1").fetchone()
            return row[0] if row else None

    def undo(self, batch=None):
        with self.lock, closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            batch = batch or self.latest()
            if not batch:
                return {"ok": True, "message": "No reversible moves.", "state": "idle"}
            rows = db.execute("SELECT * FROM moves WHERE batch=? AND status IN ('moved','prepared') ORDER BY id DESC", (batch,)).fetchall()
            restored, skipped = 0, []
            for row in rows:
                try:
                    source, dest = Path(row["source"]), Path(row["destination"])
                    if source.is_symlink() or dest.is_symlink():
                        raise ValueError("Symbolic link.")
                    source, dest = self.settings.allowed(source), self.settings.allowed(dest)
                    if row["status"] == "prepared" and source.is_file() and not dest.exists():
                        with db:
                            db.execute("UPDATE moves SET status='cancelled' WHERE id=?", (row["id"],))
                        continue
                    if source.exists() or not dest.is_file() or fingerprint(dest) != row["hash"]:
                        raise ValueError("File changed, missing, or original path occupied.")
                    if not source.parent.is_dir():
                        raise ValueError("Original folder missing.")
                    dest.rename(source)
                    with db:
                        db.execute("UPDATE moves SET status='undone' WHERE id=?", (row["id"],))
                    restored += 1
                except (OSError, ValueError) as exc:
                    skipped.append(str(row["destination"]) + ": " + str(exc))
            return {"ok": not skipped, "message": f"Restored {restored} file(s); skipped {len(skipped)}.", "items": skipped, "state": "idle"}

"""Transactional records; no third-party dependencies."""
import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path


def stamp():
    return datetime.now(timezone.utc).isoformat()


def identity():
    return "py-" + uuid.uuid4().hex


class Store:
    def __init__(self, directory):
        self.directory = Path(directory).resolve()
        self.directory.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.directory / "core.sqlite3")
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("CREATE TABLE IF NOT EXISTS records(kind TEXT, id TEXT PRIMARY KEY, data TEXT NOT NULL)")
        self.db.commit()

    def all(self, kind):
        return [json.loads(r[0]) for r in self.db.execute("SELECT data FROM records WHERE kind=? ORDER BY rowid DESC", (kind,))]

    def get(self, key):
        row = self.db.execute("SELECT data FROM records WHERE id=?", (key,)).fetchone()
        if not row:
            raise ValueError("Registro não encontrado.")
        return json.loads(row[0])

    def put(self, kind, item):
        item.setdefault("id", identity())
        item.setdefault("created", stamp())
        item["updated"] = stamp()
        self.db.execute("INSERT INTO records VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data", (kind, item["id"], json.dumps(item, ensure_ascii=False)))
        self.db.commit()
        return item

    def delete(self, key):
        self.db.execute("DELETE FROM records WHERE id=?", (key,))
        self.db.commit()

    def close(self):
        self.db.close()

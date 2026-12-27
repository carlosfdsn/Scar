"""Persistent local conversation threads."""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from .config import DATA_DIR


class Conversations:
    def __init__(self, path: Path | None = None):
        self.path = path or DATA_DIR / "conversations.sqlite3"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("CREATE TABLE IF NOT EXISTS conversations (id TEXT PRIMARY KEY, title TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY AUTOINCREMENT, conversation_id TEXT NOT NULL, role TEXT NOT NULL, content TEXT NOT NULL, created_at TEXT NOT NULL, FOREIGN KEY(conversation_id) REFERENCES conversations(id))")
            db.execute("CREATE INDEX IF NOT EXISTS messages_thread ON messages(conversation_id, id)")

    @contextmanager
    def _db(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def create(self) -> dict:
        stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
        item = {"id": uuid4().hex, "title": "Nova conversa", "created_at": stamp, "updated_at": stamp}
        with self._db() as db:
            db.execute("INSERT INTO conversations VALUES (:id,:title,:created_at,:updated_at)", item)
        return item

    def exists(self, thread_id: str) -> bool:
        with self._db() as db:
            return db.execute("SELECT 1 FROM conversations WHERE id=?", (thread_id,)).fetchone() is not None

    def list(self) -> list[dict]:
        with self._db() as db:
            return [dict(row) for row in db.execute("SELECT * FROM conversations ORDER BY updated_at DESC, rowid DESC LIMIT 100")]

    def messages(self, thread_id: str) -> list[dict]:
        with self._db() as db:
            rows = db.execute("SELECT role,content,created_at FROM messages WHERE conversation_id=? ORDER BY id LIMIT 300", (thread_id,)).fetchall()
        return [{"role": row["role"], "content": json.loads(row["content"]), "created_at": row["created_at"]} for row in rows]

    def delete(self, thread_id: str) -> bool:
        with self._db() as db:
            if db.execute("SELECT 1 FROM conversations WHERE id=?", (thread_id,)).fetchone() is None:
                return False
            db.execute("DELETE FROM messages WHERE conversation_id=?", (thread_id,))
            db.execute("DELETE FROM conversations WHERE id=?", (thread_id,))
        return True

    def clear(self) -> int:
        """Remove every conversation and message in one SQLite transaction."""
        with self._db() as db:
            count = db.execute("SELECT COUNT(*) FROM conversations").fetchone()[0]
            db.execute("DELETE FROM messages")
            db.execute("DELETE FROM conversations")
        return count

    def add(self, thread_id: str, role: str, content) -> None:
        if role not in {"user", "assistant"}:
            raise ValueError("Invalid message role")
        stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self._db() as db:
            db.execute("INSERT INTO messages(conversation_id,role,content,created_at) VALUES(?,?,?,?)", (thread_id, role, json.dumps(content, ensure_ascii=False), stamp))
            row = db.execute("SELECT title FROM conversations WHERE id=?", (thread_id,)).fetchone()
            if row is None: raise ValueError("Conversation not found")
            title = str(content).strip()[:54] if role == "user" and row["title"] == "Nova conversa" else row["title"]
            db.execute("UPDATE conversations SET title=?,updated_at=? WHERE id=?", (title or "Nova conversa", stamp, thread_id))

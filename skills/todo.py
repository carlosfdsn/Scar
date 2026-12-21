"""Persistent, deterministic task list."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from app.actions import result
from app.config import DATA_DIR
from app.locale import current_language
from . import skill


class TodoStore:
    def __init__(self, path: Path | None = None):
        self.path = path or DATA_DIR / "todos.sqlite3"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.execute("CREATE TABLE IF NOT EXISTS todos (id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")

    def _db(self):
        return sqlite3.connect(self.path, timeout=10)

    def add(self, text: str) -> int:
        with self._db() as db:
            return db.execute("INSERT INTO todos(text) VALUES(?)", (text,)).lastrowid

    def list(self) -> list[dict]:
        with self._db() as db:
            return [{"id": row[0], "text": row[1]} for row in db.execute("SELECT id,text FROM todos ORDER BY id")]

    def remove(self, query: str) -> tuple[str, list[dict]]:
        with self._db() as db:
            if query.isdecimal():
                row = db.execute("SELECT id,text FROM todos WHERE id=?", (int(query),)).fetchone()
                matches = [row] if row else []
            else:
                matches = db.execute("SELECT id,text FROM todos WHERE text=? COLLATE NOCASE ORDER BY id", (query,)).fetchall()
            if len(matches) == 1:
                db.execute("DELETE FROM todos WHERE id=?", (matches[0][0],))
                return "removed", [{"id": matches[0][0], "text": matches[0][1]}]
            return ("ambiguous" if matches else "missing"), [{"id": row[0], "text": row[1]} for row in matches]


@skill("todo")
def todo(query: str, engine) -> dict:
    store = getattr(engine, "todos", None)
    if store is None:
        store = engine.todos = TodoStore()
    pt = current_language() == "pt"
    query = query.strip()
    if not query:
        items = store.list()
        return result(("Tarefas" if pt else "Tasks") if items else ("Nenhuma tarefa." if pt else "No tasks."), items=items, item_style="todo")
    if query.casefold() == "rem":
        raise ValueError("Use /todo rem <id|texto>." if pt else "Use /todo rem <id|text>.")
    if query.casefold().startswith("rem "):
        target = query[4:].strip()
        if not target:
            raise ValueError("Use /todo rem <id|texto>." if pt else "Use /todo rem <id|text>.")
        outcome, matches = store.remove(target)
        if outcome == "ambiguous":
            return result("Há tarefas iguais. Informe o ID." if pt else "Several tasks have this text. Use an ID.", items=matches, item_style="todo")
        if outcome == "missing":
            raise ValueError("Tarefa não encontrada." if pt else "Task not found.")
        return result(("Tarefa removida" if pt else "Task removed") + f": #{matches[0]['id']} {matches[0]['text']}")
    if len(query) > 500:
        raise ValueError("Tarefa muito longa." if pt else "Task is too long.")
    task_id = store.add(query)
    return result(("Tarefa adicionada" if pt else "Task added") + f": #{task_id} {query}")

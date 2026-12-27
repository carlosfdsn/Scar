"""Persistent, deterministic task list."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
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
            db.execute("""CREATE TABLE IF NOT EXISTS todos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                text TEXT NOT NULL,
                completed INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""")
            columns = {row[1] for row in db.execute("PRAGMA table_info(todos)")}
            if "project_id" not in columns:
                db.execute("ALTER TABLE todos ADD COLUMN project_id TEXT NOT NULL DEFAULT ''")
            if "completed" not in columns:
                db.execute("ALTER TABLE todos ADD COLUMN completed INTEGER NOT NULL DEFAULT 0")
            if "updated_at" not in columns:
                db.execute("ALTER TABLE todos ADD COLUMN updated_at TEXT NOT NULL DEFAULT ''")
                db.execute("UPDATE todos SET updated_at=created_at WHERE updated_at='' ")
            db.execute("""CREATE TABLE IF NOT EXISTS todo_reminders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                todo_id INTEGER NOT NULL REFERENCES todos(id) ON DELETE CASCADE,
                remind_at TEXT NOT NULL,
                notified INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(todo_id, remind_at)
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS push_subscriptions (
                endpoint TEXT PRIMARY KEY,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""")

    @contextmanager
    def _db(self):
        db = sqlite3.connect(self.path, timeout=10)
        try:
            db.execute("PRAGMA foreign_keys=ON")
            with db:
                yield db
        finally:
            db.close()

    def add(self, text: str, reminders: list[str] | None = None, project_id: str = "") -> int:
        with self._db() as db:
            task_id = db.execute("INSERT INTO todos(text,project_id) VALUES(?,?)", (text, project_id)).lastrowid
            self._replace_reminders(db, task_id, reminders or [])
            return task_id

    def list(self, limit: int | None = None) -> list[dict]:
        with self._db() as db:
            query = "SELECT id,text,completed,created_at,updated_at,project_id FROM todos ORDER BY completed,id DESC"
            rows = db.execute(query if limit is None else query + " LIMIT ?",
                              () if limit is None else (max(0, limit),)).fetchall()
            return [self._item(db, row) for row in rows]

    def context_tasks(self, project_id: str, limit: int = 20) -> list[dict]:
        with self._db() as db:
            return [dict(id=row[0], text=row[1], completed=bool(row[2]), updated_at=row[3])
                    for row in db.execute("SELECT id,substr(text,1,500),completed,updated_at FROM todos "
                                          "WHERE project_id=? ORDER BY completed,updated_at DESC,id DESC LIMIT ?",
                                          (project_id, limit))]

    def pending_count(self) -> int:
        with self._db() as db:
            return db.execute("SELECT count(*) FROM todos WHERE completed=0").fetchone()[0]

    def get(self, task_id: int) -> dict | None:
        with self._db() as db:
            row = db.execute("SELECT id,text,completed,created_at,updated_at,project_id FROM todos WHERE id=?", (task_id,)).fetchone()
            return self._item(db, row) if row else None

    def update(self, task_id: int, *, text: str | None = None, completed: bool | None = None,
               reminders: list[str] | None = None) -> dict | None:
        with self._db() as db:
            if not db.execute("SELECT 1 FROM todos WHERE id=?", (task_id,)).fetchone():
                return None
            if text is not None:
                db.execute("UPDATE todos SET text=?,updated_at=CURRENT_TIMESTAMP WHERE id=?", (text, task_id))
            if completed is not None:
                db.execute("UPDATE todos SET completed=?,updated_at=CURRENT_TIMESTAMP WHERE id=?", (int(completed), task_id))
            if reminders is not None:
                self._replace_reminders(db, task_id, reminders)
            row = db.execute("SELECT id,text,completed,created_at,updated_at,project_id FROM todos WHERE id=?", (task_id,)).fetchone()
            return self._item(db, row)

    def delete(self, task_id: int) -> bool:
        with self._db() as db:
            return db.execute("DELETE FROM todos WHERE id=?", (task_id,)).rowcount == 1

    @staticmethod
    def _replace_reminders(db, task_id: int, reminders: list[str]):
        db.execute("DELETE FROM todo_reminders WHERE todo_id=?", (task_id,))
        db.executemany("INSERT OR IGNORE INTO todo_reminders(todo_id,remind_at) VALUES(?,?)",
                       [(task_id, value) for value in reminders])

    @staticmethod
    def _item(db, row) -> dict:
        reminders = [{"id": item[0], "remind_at": item[1], "notified": bool(item[2])}
                     for item in db.execute("SELECT id,remind_at,notified FROM todo_reminders WHERE todo_id=? ORDER BY remind_at", (row[0],))]
        return {"id": row[0], "text": row[1], "completed": bool(row[2]),
                "created_at": row[3], "updated_at": row[4], "project_id":row[5], "reminders": reminders}

    def due_reminders(self, now: str | None = None) -> list[dict]:
        now = now or datetime.now(timezone.utc).isoformat()
        with self._db() as db:
            rows = db.execute("""SELECT r.id,r.todo_id,r.remind_at,t.text
                FROM todo_reminders r JOIN todos t ON t.id=r.todo_id
                WHERE r.notified=0 AND t.completed=0 AND r.remind_at<=? ORDER BY r.remind_at""", (now,)).fetchall()
            return [{"id": row[0], "todo_id": row[1], "remind_at": row[2], "text": row[3]} for row in rows]

    def mark_notified(self, reminder_id: int):
        with self._db() as db:
            db.execute("UPDATE todo_reminders SET notified=1 WHERE id=?", (reminder_id,))

    def save_subscription(self, endpoint: str, payload: str):
        with self._db() as db:
            db.execute("INSERT INTO push_subscriptions(endpoint,payload) VALUES(?,?) ON CONFLICT(endpoint) DO UPDATE SET payload=excluded.payload", (endpoint, payload))

    def subscriptions(self) -> list[str]:
        with self._db() as db:
            return [row[0] for row in db.execute("SELECT payload FROM push_subscriptions")]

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
    for action, completed in (("done ", True), ("undo ", False), ("toggle ", None)):
        if query.casefold().startswith(action):
            target = query[len(action):].strip()
            if not target.isdecimal() or not store.get(int(target)):
                raise ValueError("Tarefa não encontrada." if pt else "Task not found.")
            task = store.get(int(target))
            value = (not task["completed"]) if completed is None else completed
            updated = store.update(int(target), completed=value)
            return result(("Tarefa atualizada" if pt else "Task updated") + f": #{updated['id']} {updated['text']}")
    if query.casefold().startswith("edit "):
        parts = query.split(maxsplit=2)
        if len(parts) < 3 or not parts[1].isdecimal() or not parts[2].strip():
            raise ValueError("Use /todo edit <id> <texto>." if pt else "Use /todo edit <id> <text>.")
        updated = store.update(int(parts[1]), text=parts[2].strip())
        if not updated:
            raise ValueError("Tarefa não encontrada." if pt else "Task not found.")
        return result(("Tarefa atualizada" if pt else "Task updated") + f": #{updated['id']} {updated['text']}")
    if len(query) > 500:
        raise ValueError("Tarefa muito longa." if pt else "Task is too long.")
    scope = ""
    if query.casefold().startswith("project "):
        scope = engine.projects.active_id
        if not scope:
            raise ValueError("Select a project first.")
        query = query[8:].strip()
        if not query:
            raise ValueError("Task text is required.")
    task_id = store.add(query, project_id=scope)
    return result(("Tarefa adicionada" if pt else "Task added") + f": #{task_id} {query}")

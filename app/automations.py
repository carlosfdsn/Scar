"""Persistent, opt-in local automation scheduler. No arbitrary command execution."""
from __future__ import annotations

import sqlite3
import threading
import time
from .script_runner import prepare as prepare_script, execute as execute_script
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path


ACTIONS = {"notify", "status", "backup", "unzip", "organize", "script"}
TRIGGERS = {"manual", "interval", "daily", "once", "file"}


def next_daily(value: str, now: float) -> float:
    hour, minute = map(int, value.split(":"))
    if not (0 <= hour < 24 and 0 <= minute < 60):
        raise ValueError("Invalid daily time.")
    current = datetime.fromtimestamp(now)
    candidate = current.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if candidate.timestamp() <= now:
        candidate += timedelta(days=1)
    return candidate.timestamp()


class AutomationStore:
    def __init__(self, path: Path, settings, actions, state):
        self.path, self.settings, self.actions, self.state = path, settings, actions, state
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.stop_event = threading.Event()
        self.wake = threading.Event()
        self.thread = None
        self.notify = lambda text: self.state.event("timer",text)
        self.lock = threading.Lock()
        with self.db() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("""CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY, name TEXT NOT NULL, action TEXT NOT NULL,
                argument TEXT NOT NULL, trigger TEXT NOT NULL, schedule TEXT NOT NULL,
                enabled INTEGER NOT NULL DEFAULT 0, next_run REAL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS runs (
                id INTEGER PRIMARY KEY, job_id INTEGER NOT NULL, name TEXT NOT NULL,
                status TEXT NOT NULL, created REAL NOT NULL, finished REAL,
                detail TEXT NOT NULL DEFAULT '', file_path TEXT NOT NULL DEFAULT '')""")
            db.execute("CREATE INDEX IF NOT EXISTS runs_queue ON runs(status,created)")
            db.execute("UPDATE runs SET status='interrupted', finished=? WHERE status='running'", (time.time(),))

    @contextmanager
    def db(self):
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _schedule(self, trigger, value, now):
        if trigger == "interval":
            minutes = int(value)
            if not 1 <= minutes <= 525600:
                raise ValueError("Interval must be 1–525600 minutes.")
            return now + minutes * 60
        if trigger == "daily":
            return next_daily(value, now)
        if trigger == "once":
            return float(value)
        return None

    def _validate(self, name, action, argument, trigger, schedule):
        name, argument, schedule = name.strip(), argument.strip(), schedule.strip()
        if not name or len(name) > 100 or len(argument) > 2048:
            raise ValueError("Invalid name or argument.")
        if action not in ACTIONS or trigger not in TRIGGERS:
            raise ValueError("Unsupported action or trigger.")
        if action == "organize" and trigger == "file":
            raise ValueError("Use manual or scheduled organization.")
        if action == "notify" and not argument:
            raise ValueError("Enter a notification message.")
        if action in {"backup", "unzip"} and not (trigger == "file" and action == "unzip"):
            path = Path(argument).expanduser()
            if not path.is_absolute():
                raise ValueError("Enter an absolute path.")
            path = self.settings.allowed(path)
            if not (path.is_dir() if action == "backup" else path.is_file()):
                raise ValueError("Path is not an existing file or directory.")
            argument = str(path)
        if trigger == "file":
            path = Path(schedule).expanduser()
            if not path.is_absolute():
                raise ValueError("Enter an absolute watched folder path.")
            path = self.settings.allowed(path)
            if not path.is_dir():
                raise ValueError("Watched folder does not exist.")
            schedule = str(path)
        if trigger == "once" and not time.time() < float(schedule) <= time.time() + 366*86400:
            raise ValueError("Invalid future execution time.")
        self._schedule(trigger, schedule, time.time())
        return name, argument, schedule

    def save(self, name, action, argument, trigger, schedule, enabled=False, job_id=None, approve_script=False):
        name, argument, schedule = self._validate(name, action, argument, trigger, schedule)
        if action == "script":
            if not approve_script:
                raise ValueError("Review and explicitly approve this script before saving.")
            argument = prepare_script(argument, self.settings)
        next_run = self._schedule(trigger, schedule, time.time()) if enabled else None
        with self.db() as db:
            values = (name, action, argument, trigger, schedule, int(enabled), next_run)
            if job_id is None:
                job_id = db.execute("INSERT INTO jobs(name,action,argument,trigger,schedule,enabled,next_run) VALUES(?,?,?,?,?,?,?)", values).lastrowid
            else:
                if not db.execute("UPDATE jobs SET name=?,action=?,argument=?,trigger=?,schedule=?,enabled=?,next_run=? WHERE id=?", (*values, job_id)).rowcount:
                    raise KeyError("Automation not found.")
                db.execute("UPDATE runs SET status='cancelled',finished=? WHERE job_id=? AND status='queued'", (time.time(), job_id))
        self.wake.set()
        return job_id

    def list(self):
        with self.db() as db:
            return {"jobs": [dict(row) for row in db.execute("SELECT * FROM jobs ORDER BY id DESC")],
                    "runs": [dict(row) for row in db.execute("SELECT * FROM runs ORDER BY id DESC LIMIT 100")]}

    def delete(self, job_id):
        with self.db() as db:
            if not db.execute("DELETE FROM jobs WHERE id=?", (job_id,)).rowcount:
                raise KeyError("Automation not found.")
            db.execute("UPDATE runs SET status='cancelled',finished=? WHERE job_id=? AND status='queued'", (time.time(), job_id))

    def _enqueue(self, db, job, file_path="", now=None):
        now = time.time() if now is None else now
        if db.execute("SELECT 1 FROM runs WHERE job_id=? AND status IN ('queued','running') AND file_path=?", (job["id"], file_path)).fetchone():
            return
        db.execute("INSERT INTO runs(job_id,name,status,created,file_path) VALUES(?,?,'queued',?,?)",
                   (job["id"], job["name"], now, file_path))

    def run_now(self, job_id):
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            job = db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
            if not job:
                raise KeyError("Automation not found.")
            if job["trigger"] == "once":
                raise ValueError("One-time reminders cannot be manually replayed.")
            if job["trigger"] == "file" and job["action"] == "unzip":
                raise ValueError("This automation requires a file event.")
            self._enqueue(db, job)
        self.wake.set()

    def file_created(self, path):
        try:
            path = Path(path)
            if path.is_symlink():
                return
            path = self.settings.allowed(path)
            if not path.is_file():
                return
        except (OSError, ValueError):
            return
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            for job in db.execute("SELECT * FROM jobs WHERE enabled=1 AND trigger='file'").fetchall():
                root = Path(job["schedule"])
                if root != path.parent:  # top-level only; avoids re-trigger on extracted subdirectories
                    continue
                if job["action"] == "unzip" and not path.name.lower().endswith((".zip", ".tar", ".tar.gz", ".tgz")):
                    continue
                self._enqueue(db, job, str(path))
        self.wake.set()

    def _execute(self, job, file_path):
        action, arg = job["action"], job["argument"]
        if action == "script":
            return execute_script(arg, self.settings, file_path or None)
        if action == "notify":
            self.notify(arg)
            return {"ok": True, "message": "Notification delivered."}
        if action == "status":
            return self.actions.status()
        if action == "organize":
            if not getattr(self.actions, "move_journal", None):
                raise ValueError("Reversible move journal unavailable.")
            return self.actions.organize(confirmed=True)
        if action == "backup":
            return self.actions.zip(arg, backup=True)
        if action == "unzip":
            path = self.settings.allowed(Path(file_path if job["trigger"] == "file" else arg))
            response = self.actions.extract(path)
            if response.get("confirm"):
                # Never approve an overwrite unattended.
                with self.state.lock:
                    self.state.pending.pop(response["confirm"], None)
                return {"ok": False, "message": "Destination exists. Use manual unzip to confirm replacement."}
            return response
        raise ValueError("Unsupported automation action.")

    def tick(self, now=None):
        now = time.time() if now is None else now
        with self.lock:
            with self.db() as db:
                db.execute("BEGIN IMMEDIATE")
                due = db.execute("SELECT * FROM jobs WHERE enabled=1 AND next_run<=?", (now,)).fetchall()
                for job in due:
                    self._enqueue(db, job, now=now)
                    next_run = None if job["trigger"] == "once" else self._schedule(job["trigger"], job["schedule"], now)
                    db.execute("UPDATE jobs SET next_run=?,enabled=? WHERE id=?", (next_run, int(next_run is not None), job["id"]))
                run = db.execute("""SELECT r.*,j.action,j.argument,j.trigger,j.schedule FROM runs r
                    JOIN jobs j ON j.id=r.job_id WHERE r.status='queued' AND
                    (r.file_path='' OR r.created<=?) AND (j.action!='notify' OR ?=0) ORDER BY r.id LIMIT 1""", (now-5,int(getattr(self.settings,"alerts_paused",False)))).fetchone()
                if not run:
                    return False
                db.execute("UPDATE runs SET status='running' WHERE id=?", (run["id"],))
            try:
                output = self._execute(run, run["file_path"])
                success = output.get("ok") and not output.get("options") and not output.get("confirm")
                detail = str(output.get("message", ""))[:500]
                status = "ok" if success else "failed"
            except Exception as exc:
                status, detail = "failed", str(exc)[:500]
            with self.db() as db:
                db.execute("UPDATE runs SET status=?,detail=?,finished=? WHERE id=?", (status, detail, time.time(), run["id"]))
            return True

    def start(self):
        if self.thread and self.thread.is_alive():
            return
        self.stop_event.clear()
        self.thread = threading.Thread(target=self._loop, daemon=True, name="scar-automations")
        self.thread.start()

    def _loop(self):
        while not self.stop_event.is_set():
            try:
                if self.tick():
                    continue
            except (OSError, sqlite3.Error, ValueError) as exc:
                self.state.event("automation", f"Automation service: {exc}")
            self.wake.wait(2)
            self.wake.clear()

    def stop(self):
        self.stop_event.set()
        self.wake.set()
        if self.thread:
            self.thread.join(timeout=3)

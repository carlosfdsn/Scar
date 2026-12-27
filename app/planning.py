"""Small deterministic HTN planner with persistent primitive checkpoints.

Only registered goal decompositions are executable; arbitrary instructions do not
become shell commands. Retrying a failed read/verify is safe, but an interrupted
write is never automatically replayed.
"""
from __future__ import annotations
import json
import sqlite3
import threading
import time
from contextlib import closing
from pathlib import Path

METHODS = {
    "backup": ("validate", "inspect", "backup", "verify_backup"),
    "review": ("validate", "inspect", "git_status"),
    "prepare": ("validate", "inspect", "git_status", "backup", "verify_backup"),
}
ALIASES = {"backup": "backup", "backup project": "backup", "fazer backup": "backup",
           "review": "review", "review project": "review", "revisar projeto": "review",
           "prepare": "prepare", "prepare project": "prepare", "preparar projeto": "prepare"}


class Planner:
    def __init__(self, path, settings, actions):
        self.path, self.settings, self.actions = Path(path), settings, actions
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS plans(id INTEGER PRIMARY KEY, goal TEXT, target TEXT, steps TEXT, cursor INTEGER, status TEXT, history TEXT, created REAL)")
            db.execute("UPDATE plans SET status='interrupted' WHERE status='running'")

    def create(self, goal, target):
        goal = ALIASES.get(goal.strip().casefold())
        if not goal:
            raise ValueError("Supported goals: backup, review, prepare.")
        raw = Path(target).expanduser()
        if not raw.is_absolute():
            raise ValueError("Use an absolute project path.")
        target = self.settings.allowed(raw)
        if not target.is_dir():
            raise ValueError("Project folder not found.")
        with closing(sqlite3.connect(self.path)) as db, db:
            identifier = db.execute("INSERT INTO plans(goal,target,steps,cursor,status,history,created) VALUES(?,?,?,0,'ready','[]',?)",
                                    (goal,str(target),json.dumps(METHODS[goal]),time.time())).lastrowid
        return self.get(identifier)

    def _view(self,row):
        item = dict(row)
        item["steps"], item["history"] = json.loads(item["steps"]), json.loads(item["history"])
        return item

    def get(self, identifier):
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            row = db.execute("SELECT * FROM plans WHERE id=?", (identifier,)).fetchone()
            if row is None:
                raise ValueError("Plan not found.")
            return self._view(row)

    def list(self):
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            return [self._view(row) for row in db.execute("SELECT * FROM plans ORDER BY id DESC LIMIT 40")]

    def context_plans(self, project: Path):
        root = str(project.resolve())
        import os
        prefix = root.rstrip(os.sep) + os.sep
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute("SELECT id,goal,target,cursor,status FROM plans WHERE status!='done' "
                              "AND (target=? OR substr(target,1,length(?))=?) ORDER BY id DESC LIMIT 12",
                              (root,prefix,prefix)).fetchall()
            return [dict(row) for row in rows]

    def _checkpoint(self, identifier, cursor, status, history):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE plans SET cursor=?,status=?,history=? WHERE id=?", (cursor,status,json.dumps(history,ensure_ascii=False),identifier))

    def _primitive(self, step, path, history):
        path = self.settings.allowed(path)
        if step == "validate":
            if not path.is_dir():
                raise ValueError("Project folder no longer exists.")
            return {"message":"Project path validated."}
        if step == "inspect":
            from itertools import islice
            names = list(islice((entry.name for entry in path.iterdir() if not entry.name.startswith(".")),100))
            return {"message": f"{len(names)} top-level visible entries.", "items":names}
        if step == "git_status":
            from .projects import git_status
            from .actions import run
            ok, reason = git_status(path)
            if not ok:
                return {"message":"Not a valid Git root: "+reason}
            output = run(["git","status","--porcelain","--branch"],cwd=path,timeout=10)
            return {"message":output[:1500] or "Clean repository."}
        if step == "backup":
            out = self.actions.zip(str(path), backup=True)
            if not out.get("ok") or out.get("options") or not out.get("path"):
                raise ValueError("Backup could not be created.")
            return out
        if step == "verify_backup":
            import zipfile
            backup = next((item.get("path") for item in reversed(history) if item["step"] == "backup"),None)
            if not backup:
                raise ValueError("Backup artifact missing.")
            artifact = self.settings.allowed(Path(backup))
            with zipfile.ZipFile(artifact) as archive:
                if archive.testzip() is not None:
                    raise ValueError("Backup failed CRC verification.")
            return {"message":"Backup ZIP CRC verified.", "path":str(artifact)}
        raise ValueError("Unknown plan primitive.")

    def execute(self, identifier):
        with self.lock:
            item = self.get(identifier)
            if item["status"] == "done":
                return item
            cursor, steps, history = item["cursor"],item["steps"],item["history"]
            if item["status"] in {"interrupted","failed"} and cursor < len(steps) and steps[cursor] == "backup":
                raise ValueError("Backup was interrupted or failed. Review the output folder and create a fresh plan.")
            for index in range(cursor,len(steps)):
                step = steps[index]
                self._checkpoint(identifier,index,"running",history)
                try:
                    out = self._primitive(step,Path(item["target"]),history)
                except Exception as exc:
                    history.append({"step":step,"message":str(exc)[:500],"ok":False})
                    self._checkpoint(identifier,index,"failed",history)
                    return self.get(identifier)
                history.append({"step":step,"message":str(out.get("message",""))[:1600],"path":out.get("path"),"ok":True})
                self._checkpoint(identifier,index+1,"ready",history)
            self._checkpoint(identifier,len(steps),"done",history)
            return self.get(identifier)

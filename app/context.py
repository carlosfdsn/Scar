"""Local context inference over the existing SQLite activity log and project records.

No polling thread, content capture, LLM, or command replay. Observed filesystem
changes are evidence, not proof that the user personally edited a file.
"""
from __future__ import annotations

from collections import Counter
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3
import re

from .knowledge import key
from .timeline import permitted_activity_path

CONTEXT_COMMANDS = {"context", "recent", "resume", "suggest", "habits"}
HABIT_KINDS = {
    "git status", "git diff", "git log", "dev status", "dev deps", "dev test",
    "find", "open", "status", "sys", "/todo", "backup", "unzip", "note",
}
WINDOW_DAYS = 30
VISIBLE = "context_visible=1 AND id>(SELECT after_id FROM context_preferences WHERE id=1) AND at>=?"


def snapshot(projects, todos, timeline):
    """Compatibility projection for callers without the context service."""
    with projects.lock:
        active = next((item for item in projects.projects if item["id"] == projects.active_id), None)
    recent = Counter(entry["project"] for entry in timeline.recent(100) if entry["project"])
    pending = todos.pending_count()
    return {"active_project": active, "pending_tasks": pending, "recent_projects": dict(recent),
            "suggestions": ["Review /todo."] if pending else []}


class ContextStore:
    def __init__(self, timeline, projects, todos, memory, settings, planner=None):
        self.timeline, self.projects, self.todos, self.memory, self.settings = timeline, projects, todos, memory, settings
        self.planner = planner
        # Associate legacy events once, without guessing links to future projects.
        with closing(self._db()) as db, db:
            with projects.lock:
                registered = list(projects.projects)
            for project in registered:
                db.execute("UPDATE activity SET project_id=? WHERE project_id IS NULL AND project=?",
                           (project["id"], project["name"]))
            db.execute("UPDATE activity SET project_id='' WHERE project_id IS NULL")

    def _db(self):
        db = sqlite3.connect(self.timeline.path, timeout=10)
        db.row_factory = sqlite3.Row
        return db

    @staticmethod
    def _cutoff():
        return (datetime.now(timezone.utc) - timedelta(days=WINDOW_DAYS)).isoformat(timespec="seconds")

    def settings_view(self):
        with closing(self._db()) as db:
            return {"enabled": bool(db.execute("SELECT enabled FROM context_preferences WHERE id=1").fetchone()[0]),
                    "window_days": WINDOW_DAYS}

    def configure(self, enabled: bool):
        with closing(self._db()) as db, db:
            db.execute("UPDATE context_preferences SET enabled=? WHERE id=1", (bool(enabled),))
        return self.settings_view()

    def clear(self):
        # Keep the independent audit log. The watermark permanently excludes past events.
        with closing(self._db()) as db, db:
            db.execute("UPDATE context_preferences SET after_id=(SELECT coalesce(max(id),0) FROM activity) WHERE id=1")
        return self.settings_view()

    def _registry(self):
        with self.projects.lock:
            return {p["id"]: dict(p) for p in self.projects.projects}, self.projects.active_id

    def record_project(self, item, kind="project.selected"):
        try:
            self.timeline.record(kind, item["name"], True, project_id=item["id"])
        except (OSError,sqlite3.Error):
            pass  # A transient audit error must not undo the project selection.

    def recent(self, limit=30):
        registered, _ = self._registry()
        with closing(self._db()) as db:
            rows = db.execute(f"SELECT id,at,kind,project_id,ok,outcome,detail FROM activity WHERE {VISIBLE} ORDER BY id DESC LIMIT ?",
                              (self._cutoff(), max(1, min(100, limit)))).fetchall()
        output = []
        for row in rows:
            item = dict(row)
            item["project"] = registered.get(item["project_id"], {}).get("name", "")
            item["outcome"] = item["outcome"] or ("ok" if item["ok"] else "unknown")
            # File paths must still be allowed; no other free-form audit details are exposed.
            item["detail"] = self._safe_file(item["detail"], registered.get(item["project_id"])) if item["kind"].startswith("file.") else ""
            if item["kind"].startswith("file.") and not item["detail"]:
                continue
            output.append(item)
        return output

    def _safe_file(self, value, project=None, *, exists=False):
        if not value:
            return ""
        raw = Path(value)
        if not raw.is_absolute() or not permitted_activity_path(raw):
            return ""
        try:
            path = self.settings.allowed(raw)
            if not permitted_activity_path(path):
                return ""
            if project and Path(project["path"]).resolve() not in path.parents:
                return ""
            if exists and not path.is_file():
                return ""
            return str(path)
        except (OSError, ValueError):
            return ""

    def recent_projects(self):
        registered, _ = self._registry()
        with closing(self._db()) as db:
            rows = db.execute(f"""SELECT project_id,max(at) AS last_at,count(*) AS events,
                max(CASE WHEN kind NOT LIKE 'file.%' THEN at END) AS last_explicit
                FROM activity WHERE {VISIBLE} AND project_id!='' GROUP BY project_id
                ORDER BY coalesce(last_explicit,last_at) DESC,last_at DESC LIMIT 100""", (self._cutoff(),)).fetchall()
        return [{**registered[row["project_id"]], "last_at": row["last_at"], "events": row["events"],
                 "last_explicit": row["last_explicit"]} for row in rows if row["project_id"] in registered][:12]

    def habits(self):
        registered, _ = self._registry()
        kinds = sorted(HABIT_KINDS)
        placeholders = ",".join("?" for _ in kinds)
        with closing(self._db()) as db:
            rows = db.execute(f"""SELECT kind,project_id,count(*) AS count,
                count(DISTINCT date(at,'localtime')) AS days
                FROM activity WHERE {VISIBLE} AND ok=1 AND kind IN ({placeholders})
                GROUP BY kind,project_id HAVING count(*)>=3 AND days>=2
                ORDER BY count DESC,kind LIMIT 20""", (self._cutoff(), *kinds)).fetchall()
        return [{**dict(row), "project": registered.get(row["project_id"], {}).get("name","")}
                for row in rows if not row["project_id"] or row["project_id"] in registered]

    def project_context(self, project_id):
        registered, _ = self._registry()
        if project_id not in registered:
            raise KeyError("Project not registered.")
        project = registered[project_id]
        with closing(self._db()) as db:
            rows = db.execute(f"""SELECT detail,max(at) AS at FROM activity WHERE {VISIBLE}
                AND project_id=? AND kind LIKE 'file.%' AND kind!='file.deleted' AND detail!=''
                GROUP BY detail ORDER BY at DESC LIMIT 40""", (self._cutoff(), project_id)).fetchall()
            last = db.execute(f"""SELECT at,kind,ok,outcome FROM activity WHERE {VISIBLE}
                AND project_id=? AND kind NOT LIKE 'file.%' AND kind NOT LIKE 'project.%' ORDER BY id DESC LIMIT 1""",
                (self._cutoff(), project_id)).fetchone()
        files = []
        for row in rows:
            path = self._safe_file(row["detail"], project, exists=True)
            if path:
                files.append({"path":path, "name":Path(path).name, "at":row["at"]})
            if len(files) == 12:
                break
        tasks = self.todos.context_tasks(project_id)
        notes = self.memory.context_notes(project_id) if self.memory else []
        plans = self.planner.context_plans(Path(project["path"])) if self.planner else []
        nodes = [{"id": "project:"+project_id, "type":"project", "label":project["name"], "detail":project["path"]}]
        edges = []
        for kind, records, identifier, title, detail in (
            ("file", files, "path","name","path"), ("task", tasks,"id","text","text"),
            ("note",notes,"id","title","content")):
            for item in records:
                node_id = key(kind,item[identifier])
                nodes.append({"id":node_id,"type":kind,"label":str(item[title])[:120],"detail":str(item[detail])[:500]})
                edges.append({"source":nodes[0]["id"],"target":node_id,"relation":"project_"+kind})
        # Explicit filename references provide explainable cross-links, not guessed semantics.
        for file in files:
            pattern = re.compile(r"(?<![\w.-])"+re.escape(file["name"])+r"(?![\w.-])",re.I)
            for record in tasks:
                if pattern.search(record["text"]):
                    edges.append({"source":key("task",record["id"]),"target":key("file",file["path"]),"relation":"mentions_filename"})
            for record in notes:
                if pattern.search(record["content"]):
                    edges.append({"source":key("note",record["id"]),"target":key("file",file["path"]),"relation":"mentions_filename"})
        return {"project":project,"last_activity":dict(last) if last else None,"files":files,"plans":plans,
                "tasks":tasks,"notes":notes,"graph":{"nodes":nodes,"edges":edges}}

    def resume(self, project_id=None):
        registered, active = self._registry()
        candidates = self.recent_projects()
        target = project_id or (candidates[0]["id"] if candidates else active)
        if not target or target not in registered:
            raise ValueError("No recent registered project. Select one in Projects first.")
        # Explicit resume selects the repository; it never opens a file or replays a command.
        item = self.projects.activate(target)
        self.record_project(item,"project.resumed")
        data = self.project_context(target)
        from .project_summary import summary
        data["summary"] = summary(item["path"])
        return data

    def dashboard(self, language="pt", project_id=None):
        registered, active = self._registry()
        recent = self.recent_projects()
        habits = self.habits()
        target = project_id or active or (recent[0]["id"] if recent else None)
        if project_id is not None and project_id not in registered:
            raise KeyError("Project not registered.")
        focus = self.project_context(target) if target in registered else None
        pending = self.todos.pending_count()
        pt = language == "pt"
        suggestions = []
        if focus:
            name = focus["project"]["name"]
            count = sum(not task["completed"] for task in focus["tasks"])
            if count:
                suggestions.append(f"{name}: {count} tarefa(s) pendente(s) na lista contextual." if pt else f"{name}: {count} pending task(s) in context.")
            if focus["plans"]:
                suggestions.append((f"{name}: revise o plano #{focus['plans'][0]['id']} antes de prosseguir." if pt
                                    else f"{name}: review plan #{focus['plans'][0]['id']} before continuing."))
            if focus["last_activity"] and focus["last_activity"]["outcome"] in {"failed","pending"}:
                suggestions.append((f"{name}: a última ação não terminou com sucesso; revise antes de repetir." if pt
                                    else f"{name}: the last action did not complete successfully; review before retrying."))
            if focus["files"]:
                suggestions.append(f"{name}: revise os arquivos recentes antes de continuar." if pt else f"{name}: review recent files before continuing.")
        if recent and recent[0]["id"] != active:
            suggestions.append(("Retome o projeto recente: " if pt else "Resume recent project: ")+recent[0]["name"]+".")
        if habits:
            h = habits[0]
            suggestions.append((f"Você usou {h['kind']} {h['count']} vezes em {h['days']} dias. Considere um atalho." if pt
                                else f"You used {h['kind']} {h['count']} times on {h['days']} days. Consider a shortcut."))
        if pending and not suggestions:
            suggestions.append(f"Revise as {pending} tarefas pendentes." if pt else f"Review {pending} pending tasks.")
        if not suggestions:
            suggestions.append("Use projetos, tarefas e notas para construir contexto." if pt else "Use projects, tasks and notes to build context.")
        return {**self.settings_view(),"active_project":registered.get(active),"pending_tasks":pending,
                "recent_projects":recent,"habits":habits,"suggestions":suggestions,"focus":focus,"recent":self.recent()}

"""Scar Context persistence, inference, resume, privacy and HTTP integration."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
import sqlite3
import subprocess

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.context import ContextStore
from app.engine import Engine
from app.memory import MemoryStore
from app.planning import Planner
from app.projects import ProjectStore
from app.timeline import Timeline
from skills.todo import TodoStore


@pytest.fixture
def workspace(tmp_path):
    root = tmp_path.resolve() / "work"
    root.mkdir()
    settings = Settings()
    settings.data["directories"] = {"projects": str(root)}
    settings.data["watched"] = []
    projects = ProjectStore(tmp_path / "projects.json")
    for name in ("Alpha", "Beta"):
        path = root / name
        path.mkdir()
        subprocess.run(["git","init","-q",str(path)],check=True)
        projects.add(name,str(path))
    alpha, beta = projects.projects
    timeline = Timeline(tmp_path / "timeline.db")
    todos = TodoStore(tmp_path / "todo.db")
    memory = MemoryStore(tmp_path / "memory.db")
    planner = Planner(tmp_path / "plans.db",settings,SimpleNamespace())
    context = ContextStore(timeline,projects,todos,memory,settings,planner)
    return SimpleNamespace(root=root,settings=settings,projects=projects,alpha=alpha,beta=beta,
                           timeline=timeline,todos=todos,memory=memory,planner=planner,context=context)


def record(w, item, kind, days=0, ok=True, outcome=None):
    identifier=w.timeline.record(kind,item["name"],ok,project_id=item["id"],outcome=outcome)
    at=(datetime.now(timezone.utc)-timedelta(days=days)).isoformat(timespec="seconds")
    with sqlite3.connect(w.timeline.path) as db:
        db.execute("UPDATE activity SET at=? WHERE id=?",(at,identifier))
    return identifier


def test_graph_relates_only_scoped_tasks_notes_and_permitted_files(workspace):
    w=workspace
    alpha=w.alpha; beta=w.beta
    file=Path(alpha["path"])/"main.py";file.write_text("pass")
    other=Path(beta["path"])/"main.py";other.write_text("pass")
    secret=Path(alpha["path"])/"token.txt";secret.write_text("private")
    for path in (file,other,secret):
        w.timeline.file_event("file.modified",path,w.settings,w.projects)
    task=w.todos.add("Review main.py",project_id=alpha["id"])
    w.todos.add("Other task",project_id=beta["id"])
    w.todos.add("Personal task")
    w.memory.save("note","alpha","main.py","main.py needs tests",project_id=alpha["id"])
    w.memory.save("note","beta","other","other note",project_id=beta["id"])
    w.memory.save("note","personal","private memo","private")
    data=w.context.project_context(alpha["id"])
    assert [f["path"] for f in data["files"]]==[str(file.resolve())]
    assert [t["id"] for t in data["tasks"]]==[task]
    assert [n["title"] for n in data["notes"]]==["main.py"]
    assert {n["type"] for n in data["graph"]["nodes"]}=={"project","file","task","note"}
    assert sum(e["relation"]=="mentions_filename" for e in data["graph"]["edges"])==2
    assert not any("token.txt" in e["detail"] for e in w.context.recent())
    file.unlink()
    assert w.context.project_context(alpha["id"])["files"]==[]


def test_resume_persists_and_tracks_project_id_across_rename(workspace):
    w=workspace
    record(w,w.alpha,"git status",days=2)
    record(w,w.beta,"dev test",ok=False,outcome="pending")
    assert w.context.recent_projects()[0]["id"]==w.beta["id"]
    w.projects.update(w.beta["id"],"Renamed",w.beta["path"])
    reopened=ContextStore(Timeline(w.timeline.path),ProjectStore(w.projects.path),w.todos,w.memory,w.settings,w.planner)
    resumed=reopened.resume()
    assert resumed["project"]["name"]=="Renamed"
    assert reopened.projects.active_id==w.beta["id"]
    assert resumed["last_activity"]["kind"]=="dev test"
    assert resumed["last_activity"]["outcome"]=="pending"
    assert any("última ação" in s for s in reopened.dashboard()["suggestions"])
    reopened.projects.delete(w.beta["id"])
    assert all(p["id"]!=w.beta["id"] for p in reopened.recent_projects())
    with pytest.raises(ValueError):
        reopened.resume(w.beta["id"])


def test_habits_require_three_successes_on_two_days_and_expire(workspace):
    w=workspace
    for day in (0,0,2):
        record(w,w.alpha,"git status",days=day)
    for _ in range(4):
        record(w,w.beta,"backup")
    record(w,w.alpha,"git status",ok=False)
    record(w,w.alpha,"git status",days=45)
    for day in (0,1,2):
        record(w,w.alpha,"context",days=day)
    habits=w.context.habits()
    assert len(habits)==1
    assert habits[0]["kind"]=="git status" and habits[0]["count"]==3 and habits[0]["days"]==2
    assert "3 vezes em 2 dias" in " ".join(w.context.dashboard()["suggestions"])


def test_pause_and_clear_do_not_erase_timeline_or_explicit_records(workspace):
    w=workspace
    record(w,w.alpha,"git status")
    assert w.context.recent()
    w.context.configure(False)
    record(w,w.beta,"git log")
    reopened=ContextStore(Timeline(w.timeline.path),w.projects,w.todos,w.memory,w.settings)
    assert not reopened.settings_view()["enabled"]
    assert {r["kind"] for r in reopened.recent()}=={"git status"}
    reopened.clear()
    assert reopened.recent()==[] and reopened.recent_projects()==[]
    assert len(w.timeline.recent())==2
    w.todos.add("Keep",project_id=w.alpha["id"])
    assert reopened.project_context(w.alpha["id"])["tasks"]
    reopened.configure(True)
    record(w,w.alpha,"git diff")
    assert [r["kind"] for r in reopened.recent()]==["git diff"]


def test_legacy_schema_migrates_without_losing_audit(tmp_path,workspace):
    w=workspace
    path=tmp_path/"legacy.db"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE activity(id INTEGER PRIMARY KEY,at TEXT,kind TEXT,project TEXT,ok INTEGER)")
        db.execute("INSERT INTO activity VALUES(1,?,?,?,1)",(datetime.now(timezone.utc).isoformat(),"find","Alpha"))
    timeline=Timeline(path)
    service=ContextStore(timeline,w.projects,w.todos,w.memory,w.settings)
    assert service.recent_projects()[0]["id"]==w.alpha["id"]
    assert timeline.recent()[0]["kind"]=="find"


def test_context_recovers_plan_checkpoint_without_executing(workspace):
    w=workspace
    plan=w.planner.create("review",w.alpha["path"])
    w.projects.activate(w.alpha["id"])
    data=w.context.dashboard()
    assert data["focus"]["plans"][0]["id"]==plan["id"]
    assert w.context.resume(w.alpha["id"])["plans"][0]["status"]=="ready"
    assert w.planner.get(plan["id"])["cursor"]==0


def test_context_commands_and_confirmation_outcome(workspace,tmp_path,monkeypatch):
    from app.state import State
    import app.state as state_module
    w=workspace
    monkeypatch.setattr(state_module,"STATE_FILE",tmp_path/"state.json")
    engine=Engine(w.settings,State(),w.memory)
    engine.projects=w.projects;engine.actions.projects=w.projects
    engine.timeline=w.timeline;engine.context=w.context;engine.todos=w.todos
    w.projects.activate(w.alpha["id"])
    engine.actions.status=lambda: {"ok":True,"message":"status"}
    engine.execute("status && status")
    assert len([r for r in w.context.recent() if r["kind"]=="status"])==2
    # Sensitive arguments never enter the context audit.
    engine._record_activity("find SECRET-ARGUMENT",{"ok":True})
    assert "SECRET-ARGUMENT" not in repr(w.context.recent())
    pending=engine.state.confirm("Approve?",{"op":"test"})
    engine._record_activity("dev test",pending)
    action=engine.state.consume(pending["confirm"])
    assert w.context.recent()[0]["outcome"]=="pending"
    engine.finish_activity(action,True)
    assert w.context.recent()[0]["outcome"]=="ok"
    for command in ("/context","/recent","/suggest","/habits","context"):
        assert engine.execute(command)["ok"],command
    assert not any(r["kind"] in {"/context","/recent","/suggest","/habits","context"} for r in w.context.recent())
    assert engine.execute("/resume Beta")["ok"]
    assert w.projects.active_id==w.beta["id"]


def test_context_api_and_panel(workspace,monkeypatch):
    import main
    w=workspace
    monkeypatch.setattr(main.engine,"context",w.context)
    monkeypatch.setattr(main,"projects",w.projects)
    monkeypatch.setattr(main,"todos",w.todos)
    client=TestClient(main.app,base_url="http://127.0.0.1:8765")
    p=w.alpha["id"]
    assert client.put(f"/api/projects/{p}/active").status_code==200
    response=client.post("/api/todos",json={"text":"Context task","active_project":True})
    assert response.status_code==201 and response.json()["project_id"]==p
    dashboard=client.get("/api/context?language=en").json()
    assert dashboard["focus"]["project"]["id"]==p
    assert dashboard["focus"]["tasks"][0]["text"]=="Context task"
    assert client.get("/api/context?project_id=missing").status_code==404
    assert client.post("/api/context/resume/missing").status_code==400
    assert client.post(f"/api/context/resume/{w.beta['id']}").status_code==200
    assert client.patch("/api/context",json={"enabled":False}).json()["enabled"] is False
    assert client.get("/api/context/hint").json()["message"]==""
    assert client.delete("/api/context").status_code==200
    assert client.get("/api/context").json()["recent"]==[]
    assert 'id="context-panel"' in client.get("/").text

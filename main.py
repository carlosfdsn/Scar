from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
from typing import Literal

from app.automations import AutomationStore
from app.command_help import command_help, TOPICS, topic_for
from app.config import DATA_DIR, Settings
from app.conversations import Conversations
from app.desktop import set_startup, startup_enabled, windows_available
from app.engine import Engine, HELP
from app.indexer import FileIndex
from app.locale import language as request_language
from app.hotkey import parse_hotkey
from app.memory import MemoryStore
from app.progress import current as current_progress
from app.push import PushService
from app.state import State
from app.undo import MoveJournal
from app.timeline import Timeline
from app.content_search import ContentSearch
from app.planning import Planner
from app.extensions import Extensions
from app.knowledge import Knowledge
from app.context import ContextStore
from app.developer import Servers
from app.events import EventBus
from app import file_edit
from skills import catalog
from skills.todo import TodoStore


settings = Settings()
state = State()
file_index = FileIndex(settings, state)
settings.index = file_index
file_index.content_index = ContentSearch(DATA_DIR / "content.sqlite3", settings)
memory = MemoryStore()
memory.import_notes(state.data.get("notes", []))
engine = Engine(settings, state, memory)
projects = engine.projects
conversations = Conversations()
todos = TodoStore()
engine.todos = todos
automations = AutomationStore(DATA_DIR / 'automations.sqlite3', settings, engine.actions, state)
engine.actions.automations = automations
engine.actions.move_journal = MoveJournal(DATA_DIR / 'moves.sqlite3', settings)
engine.timeline = Timeline(DATA_DIR / 'timeline.sqlite3')
engine.planner = Planner(DATA_DIR / 'plans.sqlite3', settings, engine.actions)
engine.actions.planner = engine.planner
engine.context = ContextStore(engine.timeline, projects, todos, memory, settings, engine.planner)
engine.actions.servers = Servers()
engine.extensions = Extensions(DATA_DIR / 'extensions.sqlite3', settings, engine.actions, state)
engine.knowledge = Knowledge(DATA_DIR / 'knowledge.sqlite3', projects, memory, todos, file_index, engine.timeline)
file_index.automations = automations
events = EventBus(lambda topic, exc: state.event("automation", f"{topic}: {exc}"))
file_index.event_bus = events
for topic in ("file.created","file.modified","file.deleted","file.moved"):
    events.subscribe(topic, lambda path, kind=topic: engine.timeline.file_event(kind,path,settings,projects))
events.subscribe("file.created",automations.file_created)
events.subscribe("file.moved",automations.file_created)
events.subscribe("index.refreshed",lambda _: engine.knowledge.refresh(return_graph=False))
push_service = PushService(todos, state, settings=settings)
automations.notify = push_service.notify
hotkey_service = None
STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    file_index.start()
    push_service.start()
    automations.start()
    try:
        yield
    finally:
        automations.stop()
        engine.actions.servers.close()
        push_service.stop()
        file_index.stop()


app = FastAPI(title="Scar", version="0.2.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.middleware("http")
async def local_only(request: Request, call_next):
    host_header = request.headers.get("host", "")
    host = host_header.split(":")[0].strip("[]").lower()
    origin = request.headers.get("origin")
    if host not in {"localhost", "127.0.0.1", "::1"}:
        return JSONResponse({"detail": "Local access only."}, status_code=403)
    if origin and urlparse(origin).netloc.lower() != host_header.lower():
        return JSONResponse({"detail": "Invalid origin."}, status_code=403)
    return await call_next(request)



class AutomationPayload(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    action: Literal["notify", "status", "backup", "unzip", "organize", "script"]
    argument: str = Field(default="", max_length=2048)
    trigger: Literal["manual", "interval", "daily", "file"]
    schedule: str = Field(default="", max_length=2048)
    enabled: bool = False
    approve_script: bool = False


@app.get("/api/automations")
def list_automations():
    return automations.list()


@app.post("/api/automations", status_code=201)
def create_automation(payload: AutomationPayload):
    try:
        return {"id": automations.save(**payload.model_dump())}
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.put("/api/automations/{job_id}")
def update_automation(job_id: int, payload: AutomationPayload):
    try:
        return {"id": automations.save(**payload.model_dump(), job_id=job_id)}
    except (ValueError, KeyError) as exc:
        raise HTTPException(400 if isinstance(exc, ValueError) else 404, str(exc)) from exc


@app.delete("/api/automations/{job_id}")
def delete_automation(job_id: int):
    try:
        automations.delete(job_id)
        return {"ok": True}
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc


@app.post("/api/automations/{job_id}/run")
def run_automation(job_id: int):
    try:
        automations.run_now(job_id)
        return {"ok": True}
    except (ValueError, KeyError) as exc:
        raise HTTPException(400 if isinstance(exc, ValueError) else 404, str(exc)) from exc



class ExtensionCreate(BaseModel):
    manifest: dict | None = None
    github_url: str | None = Field(default=None, max_length=2048)


class ExtensionApproval(BaseModel):
    permissions: list[str] = Field(max_length=10)
    enabled: bool


@app.get("/api/extensions")
def list_extensions():
    return {"extensions": engine.extensions.list()}


@app.post("/api/extensions", status_code=201)
def create_extension(payload: ExtensionCreate):
    try:
        if (payload.manifest is None) == (payload.github_url is None):
            raise ValueError("Supply one manifest or GitHub URL.")
        return engine.extensions.create(payload.manifest) if payload.manifest is not None else engine.extensions.import_github(payload.github_url)
    except (ValueError, OSError) as exc:
        raise HTTPException(400, str(exc)) from exc


@app.put("/api/extensions/{name}")
def approve_extension(name: str, payload: ExtensionApproval):
    try:
        return engine.extensions.approve(name, payload.permissions, payload.enabled)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.delete("/api/extensions/{name}")
def delete_extension(name: str):
    try:
        engine.extensions.delete(name)
        return {"ok": True}
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc


@app.get("/api/center/plans")
def center_plans():
    return {"items": engine.planner.list()}


@app.get("/api/center/timeline")
def center_timeline():
    return {"items": engine.timeline.recent(50)}


@app.get("/api/center/commands")
def center_commands():
    return {"items": HELP}


@app.get("/api/center/privacy")
def center_privacy():
    return engine.context.settings_view()


@app.get("/api/knowledge")
def get_knowledge():
    return engine.knowledge.refresh()


@app.get("/api/context")
def get_context(language: Literal["pt","en"]="pt", project_id: str | None=None):
    try:
        return engine.context.dashboard(language, project_id)
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc


@app.get("/api/context/hint")
def context_hint(language: Literal["pt","en"]="pt"):
    if not engine.context.settings_view()["enabled"]:
        return {"message":""}
    recent = engine.context.recent_projects()
    active = engine.context.projects.active_id
    if recent and recent[0]["id"] != active:
        return {"message":("Retomar: " if language=="pt" else "Resume: ")+recent[0]["name"]}
    habits = engine.context.habits()
    if habits:
        top = habits[0]
        return {"message":(f"{top['kind']}: {top['count']} usos recentes" if language=="pt"
                           else f"{top['kind']}: {top['count']} recent uses")}
    return {"message":""}


class ContextPreferences(BaseModel):
    enabled: bool


@app.patch("/api/context")
def configure_context(payload: ContextPreferences):
    return engine.context.configure(payload.enabled)


@app.delete("/api/context")
def clear_context():
    return engine.context.clear()


@app.post("/api/context/resume/{project_id}")
def resume_context(project_id: str):
    try:
        return engine.context.resume(project_id)
    except (KeyError, ValueError) as exc:
        raise HTTPException(400, str(exc)) from exc


class Command(BaseModel):
    command: str = Field(max_length=2048)
    conversation_id: str | None = None
    language: Literal["pt", "en"] = "pt"
    progress_id: str | None = Field(default=None, pattern=r"^[0-9a-f-]{36}$")
    mode: Literal["auto", "low", "medium", "high"] = "auto"


class Confirmation(BaseModel):
    token: str
    conversation_id: str | None = None


class DesktopSettingsUpdate(BaseModel):
    alerts_paused: bool | None = None
    start_with_windows: bool | None = None
    quickbar_hotkey: str | None = None


class TodoCreate(BaseModel):
    active_project: bool = False
    text: str = Field(min_length=1, max_length=500)
    reminders: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("text")
    @classmethod
    def clean_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Task text is required")
        return value.strip()

    @field_validator("reminders")
    @classmethod
    def normalize_reminders(cls, values: list[str]) -> list[str]:
        return normalize_reminders(values)


class TodoUpdate(BaseModel):
    text: str | None = Field(default=None, min_length=1, max_length=500)
    completed: bool | None = None
    reminders: list[str] | None = Field(default=None, max_length=20)

    @field_validator("text")
    @classmethod
    def clean_text(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("Task text is required")
        return value.strip() if value is not None else None

    @field_validator("reminders")
    @classmethod
    def normalize_reminders(cls, values: list[str] | None) -> list[str] | None:
        return normalize_reminders(values) if values is not None else None


def normalize_reminders(values: list[str]) -> list[str]:
    normalized = []
    for value in values:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            raise ValueError("Reminder time must include a timezone")
        normalized.append(parsed.astimezone(timezone.utc).isoformat())
    return list(dict.fromkeys(normalized))


class PushSubscription(BaseModel):
    endpoint: str
    expirationTime: int | None = None
    keys: dict[str, str]


class ProjectPayload(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    path: str = Field(min_length=1, max_length=2048)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/sw.js", include_in_schema=False)
def service_worker():
    return FileResponse(STATIC / "sw.js", media_type="application/javascript")


@app.get("/api/todos")
def list_todos():
    return {"todos": todos.list()}


@app.get("/api/projects")
def list_projects():
    return projects.list()


@app.post("/api/projects", status_code=201)
def create_project(payload: ProjectPayload):
    try:
        return projects.add(payload.name, payload.path)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error


@app.put("/api/projects/{project_id}")
def update_project(project_id: str, payload: ProjectPayload):
    try:
        return projects.update(project_id, payload.name, payload.path)
    except KeyError as error:
        raise HTTPException(404, str(error)) from error
    except ValueError as error:
        raise HTTPException(400, str(error)) from error


@app.delete("/api/projects/{project_id}")
def delete_project(project_id: str):
    try:
        projects.delete(project_id)
    except KeyError as error:
        raise HTTPException(404, str(error)) from error
    return {"ok": True}


@app.put("/api/projects/{project_id}/active")
def activate_project(project_id: str):
    try:
        item = projects.activate(project_id)
        engine.context.record_project(item)
        return item
    except KeyError as error:
        raise HTTPException(404, str(error)) from error
    except ValueError as error:
        raise HTTPException(400, str(error)) from error


@app.delete("/api/projects/{project_id}/active")
def deactivate_project(project_id: str):
    try:
        projects.deactivate(project_id)
    except KeyError as error:
        raise HTTPException(404, str(error)) from error
    except ValueError as error:
        raise HTTPException(409, str(error)) from error
    return {"ok": True}


@app.post("/api/todos", status_code=201)
def create_todo(payload: TodoCreate):
    scope = projects.active_id if payload.active_project else ""
    if payload.active_project and not scope:
        raise HTTPException(400, "Select a project first.")
    task_id = todos.add(payload.text, payload.reminders, project_id=scope)
    return todos.get(task_id)


@app.patch("/api/todos/{task_id}")
def update_todo(task_id: int, payload: TodoUpdate):
    values = payload.model_dump(exclude_unset=True)
    item = todos.update(task_id, **values)
    if not item:
        raise HTTPException(404, "Task not found")
    return item


@app.delete("/api/todos/{task_id}")
def delete_todo(task_id: int):
    if not todos.delete(task_id):
        raise HTTPException(404, "Task not found")
    return {"ok": True}


@app.get("/api/push/public-key")
def push_public_key():
    return {"public_key": push_service.public_key}


@app.post("/api/push/subscribe", status_code=201)
def subscribe_push(payload: PushSubscription):
    push_service.subscribe(payload.model_dump())
    return {"ok": True}


@app.get("/api/desktop")
def desktop_settings():
    hotkey_status = hotkey_service.status() if hotkey_service else {"active": False, "error": None}
    return {"alerts_paused": settings.alerts_paused,
            "start_with_windows": startup_enabled(),
            "windows_available": windows_available(),
            "quickbar_hotkey": settings.quickbar_hotkey,
            "quickbar_available": hotkey_service is not None,
            "quickbar_active": hotkey_status["active"],
            "quickbar_error": hotkey_status["error"]}


@app.patch("/api/desktop")
def update_desktop_settings(payload: DesktopSettingsUpdate):
    if payload.quickbar_hotkey is not None:
        if hotkey_service is None:
            raise HTTPException(503, "Start Scar from the tray launcher to configure the quick bar.")
        try:
            shortcut = parse_hotkey(payload.quickbar_hotkey).label
            hotkey_service.change(shortcut)
            settings.set_quickbar_hotkey(shortcut)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        except (OSError, RuntimeError) as error:
            raise HTTPException(409, str(error)) from error
    if payload.start_with_windows is not None:
        if not windows_available():
            raise HTTPException(501, "Windows startup is only available on Windows.")
        try:
            set_startup(payload.start_with_windows)
        except OSError as error:
            raise HTTPException(500, f"Could not change Windows startup: {error.strerror or error}") from error
    if payload.alerts_paused is not None:
        settings.set_alerts_paused(payload.alerts_paused)
    return desktop_settings()


@app.get("/api/quick-search")
def quick_search(q: str = ""):
    query = q.strip()
    if len(query) > 100:
        raise HTTPException(400, "Search term is too long.")
    if not query:
        return {"results": []}
    return {"results": [{"name": path.name, "path": str(path),
                         "folder": str(path.parent), "kind": "folder" if path.is_dir() else "file"}
                        for path in file_index.search(query,fuzzy=True)]}


@app.get("/api/state")
def get_state():
    return {"history": state.data["history"], "notes": state.data["notes"],
            "events": [] if settings.alerts_paused else state.events,
            "mascot": state.mascot, "index": file_index.status(),
            "active_project": next((p for p in projects.list()["projects"] if p["active"]), None)}


@app.get("/api/conversations")
def list_conversations():
    return {"conversations": conversations.list()}


@app.get("/api/memory/graph")
def memory_graph():
    return memory.graph()


@app.get("/api/memory/search")
def memory_search(q: str = ""):
    return {"results": memory.search(q)}


@app.get("/api/skills")
def list_skills(language: Literal["pt", "en"] = "pt"):
    return {"skills": catalog(language)}


@app.get("/api/system")
def system_snapshot(language: Literal["pt", "en"] = "pt"):
    """One monitoring sample. Clients poll it, so nothing keeps running server-side."""
    token = request_language.set(language)
    try:
        return engine.actions.system_info()
    finally:
        request_language.reset(token)


@app.get("/api/help-index")
def help_index(language: Literal["pt", "en"] = "pt"):
    entries = [{"name": item, "description": TOPICS.get(topic_for(item), ("Comando local", "", "Local command", ""))[0 if language == "pt" else 2], "category": "Comandos"} for item in HELP if not item.startswith("Português:")]
    entries += [{"name": "/" + item["name"], "description": item["summary"], "category": "Skills"} for item in catalog(language)]
    return {"entries": entries}


@app.get("/api/command-help")
def get_command_help(command: str, language: Literal["pt", "en"] = "pt"):
    token = request_language.set(language)
    try:
        info = command_help(command[:200], engine)
    finally:
        request_language.reset(token)
    if info is None:
        raise HTTPException(404, "No help for this command")
    return info


@app.get("/api/progress/{progress_id}")
def get_progress(progress_id: str):
    return {"progress": current_progress(progress_id)}


@app.post("/api/conversations")
def create_conversation():
    return conversations.create()


@app.get("/api/conversations/{thread_id}")
def get_conversation(thread_id: str):
    if not conversations.exists(thread_id):
        raise HTTPException(404, "Conversation not found")
    return {"id": thread_id, "messages": conversations.messages(thread_id)}


@app.delete("/api/conversations")
def clear_conversations():
    deleted = conversations.clear()
    with state.lock:
        state.data["history"] = []
        state.persist()
    return {"ok": True, "deleted": deleted}


@app.delete("/api/conversations/{thread_id}")
def delete_conversation(thread_id: str):
    if not conversations.delete(thread_id):
        raise HTTPException(404, "Conversation not found")
    return {"ok": True}


class EditPreview(BaseModel):
    path: str = Field(max_length=2048)
    content: str = Field(max_length=400_000)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


@app.get("/api/edit/browse")
def edit_browse(path: str = ""):
    try:
        return file_edit.browse(engine, path)
    except (ValueError, OSError) as exc:
        raise HTTPException(400, str(exc)) from exc


@app.get("/api/edit/file")
def edit_file(path: str):
    try:
        return file_edit.read(engine, path)
    except (ValueError, OSError) as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/api/edit/preview")
def edit_preview(payload: EditPreview):
    try:
        return file_edit.preview(engine, payload.path, payload.content, payload.sha256)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/api/command")
def command(payload: Command):
    thread_id = payload.conversation_id or conversations.create()["id"]
    if not conversations.exists(thread_id):
        raise HTTPException(404, "Conversation not found")
    conversations.add(thread_id, "user", payload.command)
    prior = tuple(conversations.messages(thread_id)[-7:-1])
    output = engine.execute(payload.command, payload.language, payload.progress_id, payload.mode, prior)
    conversations.add(thread_id, "assistant", output)
    return {**output, "conversation_id": thread_id}


@app.post("/api/confirm")
def confirm(payload: Confirmation):
    action = None
    try:
        action = state.consume(payload.token)
        if payload.conversation_id and conversations.exists(payload.conversation_id):
            conversations.add(payload.conversation_id, "user", "Confirmar")
        output = engine.actions.execute_confirmed(action)
        engine.finish_activity(action,output.get("ok",False))
        if output.get("ok") and action.get("then"):
            next_output = engine.execute(action["then"])
            output = {**next_output, "steps": [output, next_output]}
        state.mascot = output.get("state", "idle")
        if payload.conversation_id and conversations.exists(payload.conversation_id):
            conversations.add(payload.conversation_id, "assistant", output)
        return output
    except Exception as exc:
        if action:
            engine.finish_activity(action,False)
        return {"ok": False, "message": str(exc), "state": "idle"}


@app.post("/api/events/{event_id}/ignore")
def ignore_event(event_id: str):
    state.events = [event for event in state.events if event["id"] != event_id]
    if not state.events and state.mascot == "idea":
        state.mascot = "sleeping"
    return {"ok": True}


@app.get("/api/graphs/{filename}")
def download_graph(filename: str):
    if Path(filename).suffix not in {".md", ".zip"} or filename != Path(filename).name:
        return JSONResponse({"detail": "Invalid graph name"}, status_code=400)
    path = DATA_DIR / "graphs" / filename
    if not path.is_file():
        return JSONResponse({"detail": "Graph not found"}, status_code=404)
    media_type = "application/zip" if path.suffix == ".zip" else "text/markdown; charset=utf-8"
    return FileResponse(path, media_type=media_type, filename=filename)

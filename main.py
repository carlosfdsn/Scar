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

from app.command_help import command_help
from app.config import DATA_DIR, Settings
from app.conversations import Conversations
from app.desktop import set_startup, startup_enabled, windows_available
from app.engine import Engine
from app.indexer import FileIndex
from app.locale import language as request_language
from app.hotkey import parse_hotkey
from app.memory import MemoryStore
from app.progress import current as current_progress
from app.push import PushService
from app.state import State
from skills import catalog
from skills.todo import TodoStore


settings = Settings()
state = State()
file_index = FileIndex(settings, state)
settings.index = file_index
memory = MemoryStore()
memory.import_notes(state.data.get("notes", []))
engine = Engine(settings, state, memory)
projects = engine.projects
conversations = Conversations()
todos = TodoStore()
engine.todos = todos
push_service = PushService(todos, state, settings=settings)
hotkey_service = None
STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    file_index.start()
    push_service.start()
    try:
        yield
    finally:
        push_service.stop()
        file_index.stop()


app = FastAPI(title="Scar", lifespan=lifespan)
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


class Command(BaseModel):
    command: str = Field(max_length=2048)
    conversation_id: str | None = None
    language: Literal["pt", "en"] = "pt"
    progress_id: str | None = Field(default=None, pattern=r"^[0-9a-f-]{36}$")


class Confirmation(BaseModel):
    token: str
    conversation_id: str | None = None


class DesktopSettingsUpdate(BaseModel):
    alerts_paused: bool | None = None
    start_with_windows: bool | None = None
    quickbar_hotkey: str | None = None


class TodoCreate(BaseModel):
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
        return projects.activate(project_id)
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
    task_id = todos.add(payload.text, payload.reminders)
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
                        for path in file_index.search(query)]}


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


@app.delete("/api/conversations/{thread_id}")
def delete_conversation(thread_id: str):
    if not conversations.delete(thread_id):
        raise HTTPException(404, "Conversation not found")
    return {"ok": True}


@app.post("/api/command")
def command(payload: Command):
    thread_id = payload.conversation_id or conversations.create()["id"]
    if not conversations.exists(thread_id):
        raise HTTPException(404, "Conversation not found")
    conversations.add(thread_id, "user", payload.command)
    output = engine.execute(payload.command, payload.language, payload.progress_id)
    conversations.add(thread_id, "assistant", output)
    return {**output, "conversation_id": thread_id}


@app.post("/api/confirm")
def confirm(payload: Confirmation):
    try:
        action = state.consume(payload.token)
        if payload.conversation_id and conversations.exists(payload.conversation_id):
            conversations.add(payload.conversation_id, "user", "Confirmar")
        output = engine.actions.execute_confirmed(action)
        if output.get("ok") and action.get("then"):
            next_output = engine.execute(action["then"])
            output = {**next_output, "steps": [output, next_output]}
        state.mascot = output.get("state", "idle")
        if payload.conversation_id and conversations.exists(payload.conversation_id):
            conversations.add(payload.conversation_id, "assistant", output)
        return output
    except Exception as exc:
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

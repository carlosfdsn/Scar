from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from typing import Literal

from app.config import DATA_DIR, Settings
from app.conversations import Conversations
from app.engine import Engine
from app.indexer import FileIndex
from app.memory import MemoryStore
from app.progress import current as current_progress
from app.state import State
from skills import catalog


settings = Settings()
state = State()
file_index = FileIndex(settings, state)
settings.index = file_index
memory = MemoryStore()
memory.import_notes(state.data.get("notes", []))
engine = Engine(settings, state, memory)
conversations = Conversations()
STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    file_index.start()
    try:
        yield
    finally:
        file_index.stop()


app = FastAPI(title="Cater", lifespan=lifespan)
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


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def get_state():
    return {"history": state.data["history"], "notes": state.data["notes"],
            "events": state.events, "mascot": state.mascot, "index": file_index.status()}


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

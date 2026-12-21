import os
import threading
from pathlib import Path
from unittest.mock import patch

import pytest

from app.config import Settings
from app.conversations import Conversations
from app.engine import Engine
from app.memory import MemoryStore
from app.progress import current as current_progress, report
from app.push import PushService
from app.state import State
from skills import catalog
from skills.todo import TodoStore
from skills.web import search_plan, subject_of, topic_hint, facets_of


@pytest.fixture
def engine(tmp_path, monkeypatch):
    monkeypatch.setattr("app.state.STATE_FILE", tmp_path / "state.json")
    instance = Engine(Settings(), State())
    instance.todos = TodoStore(tmp_path / "todos.sqlite3")
    return instance


def test_system_aliases_and_process_ranking(engine):
    for command in ("sys", "sistema", "pc"):
        answer = engine.execute(command, "pt")
        assert answer["ok"]
        assert "CPU:" in answer["message"]
        assert "RAM:" in answer["message"]
        assert "Disco:" in answer["message"]
        assert len(answer["items"]) <= 5


@pytest.mark.skipif(os.name != "nt", reason="Windows Recycle Bin")
def test_empty_trash_requires_confirmation(engine):
    for command in ("empty trash", "esvaziar lixeira", "limpar lixeira"):
        with patch.object(engine.actions, "_empty_trash", return_value={"ok": True, "message": "done"}) as empty:
            pending = engine.execute(command)
            assert pending["confirm"]
            empty.assert_not_called()
            assert engine.actions.execute_confirmed(engine.state.consume(pending["confirm"]))["ok"]
            empty.assert_called_once()


def test_todo_add_list_remove_and_persist(engine, tmp_path):
    assert engine.execute("/todo comprar leite")["ok"]
    assert engine.execute("/todo comprar leite")["ok"]
    listed = engine.execute("/todo")
    assert listed["item_style"] == "todo"
    assert [item["text"] for item in listed["items"]] == ["comprar leite"] * 2
    duplicate = engine.execute("/todo rem comprar leite")
    assert "ID" in duplicate["message"]
    assert len(duplicate["items"]) == 2
    assert len(TodoStore(tmp_path / "todos.sqlite3").list()) == 2
    assert engine.execute(f"/todo rem {listed['items'][0]['id']}")["ok"]
    assert len(engine.execute("/todo")["items"]) == 1
    assert engine.execute("/todo rem comprar leite", "en")["ok"]
    assert engine.execute("/todo", "en")["items"] == []


def test_todo_full_crud_completion_and_multiple_reminders(tmp_path):
    store = TodoStore(tmp_path / "todos.sqlite3")
    reminders = ["2099-01-01T10:00:00+00:00", "2099-01-02T11:30:00+00:00"]
    task_id = store.add("estudar", reminders)
    created = store.get(task_id)
    assert created["text"] == "estudar"
    assert not created["completed"]
    assert [item["remind_at"] for item in created["reminders"]] == reminders
    updated = store.update(task_id, text="estudar Python", completed=True,
                           reminders=["2099-02-01T12:00:00+00:00"])
    assert updated["text"] == "estudar Python"
    assert updated["completed"]
    assert len(updated["reminders"]) == 1
    assert store.delete(task_id)
    assert store.get(task_id) is None


def test_due_todo_sends_browser_push_and_marks_reminder(tmp_path, monkeypatch):
    store = TodoStore(tmp_path / "todos.sqlite3")
    store.add("reunião", ["2000-01-01T10:00:00+00:00"])
    store.save_subscription("https://push.example/1", '{"endpoint":"https://push.example/1","keys":{"p256dh":"x","auth":"y"}}')
    events, pushes = [], []
    state = type("StateStub", (), {"event": lambda self, kind, text: events.append((kind, text))})()
    monkeypatch.setattr("pywebpush.webpush", lambda **kwargs: pushes.append(kwargs))
    service = PushService(store, state, tmp_path)
    service.deliver_due()
    assert events == [("timer", "reunião")]
    assert len(pushes) == 1
    assert pushes[0]["vapid_private_key"] == str(tmp_path / "web-push-private.pem")
    assert store.due_reminders() == []


def test_menu_and_skills_are_separate(engine):
    help_items = engine.execute("ajuda")["items"]
    assert engine.execute("menu")["items"] == help_items
    assert all(not item.startswith("/") for item in help_items)
    skills = engine.execute("skills", "en")
    assert skills["ok"]
    assert "/todo" in skills["items"]
    assert "/web" in skills["items"]
    assert "sys" not in skills["items"]


def test_skill_catalog_has_details_and_examples():
    entries = catalog("pt")
    names = {entry["name"] for entry in entries}
    assert {"web", "browser", "create-graph", "todo", "compare", "inspect"} <= names
    assert "sys" not in names
    assert all(entry["detail"] and entry["examples"] for entry in entries)
    assert "/navegador" in next(entry for entry in entries if entry["name"] == "browser")["aliases"]


def test_active_command_reports_real_progress(engine):
    started, release = threading.Event(), threading.Event()
    def slow_command(_):
        report("reading_source", "example.com")
        started.set()
        assert release.wait(5)
        return {"ok": True, "message": "done", "state": "idle"}
    with patch.object(engine, "one", side_effect=slow_command):
        thread = threading.Thread(target=lambda: engine.execute("help", progress_id="test-progress"))
        thread.start()
        assert started.wait(5)
        assert current_progress("test-progress") == {"stage": "reading_source", "detail": "example.com"}
        release.set()
        thread.join(5)
    assert current_progress("test-progress") is None


def test_memory_graph_ignores_generic_body_words(tmp_path):
    memory = MemoryStore(tmp_path / "memory.sqlite3")
    memory.save("note", "1", "Python tem alto desempenho", "Python tem alto desempenho em alguns cenários")
    memory.save("note", "2", "Nvidia tem alto desempenho", "Nvidia tem alto desempenho em alguns cenários")
    graph = memory.graph()
    assert graph["edges"] == []
    memory.save("note", "3", "Python biblioteca", "Uma biblioteca para Python")
    graph = memory.graph()
    assert any(node["label"] == "python" for node in graph["nodes"])
    assert all(node["label"] != "alto" for node in graph["nodes"])


def test_conversation_delete_removes_messages(tmp_path):
    store = Conversations(tmp_path / "conversations.sqlite3")
    item = store.create()
    store.add(item["id"], "user", "hello")
    store.add(item["id"], "assistant", {"message": "hi"})
    assert store.delete(item["id"])
    assert not store.exists(item["id"])
    assert store.messages(item["id"]) == []
    assert not store.delete(item["id"])


def test_web_combines_distinct_sources(engine):
    hits = [
        {"title": "Python language", "href": "https://docs.python.org/about", "body": "Python is a programming language with readable syntax."},
        {"title": "Python packages", "href": "https://pypi.org/help", "body": "Python packages are used to extend applications with reusable modules."},
    ]
    with patch("skills.web.DDGS") as search, patch("skills.web.page_paragraphs", return_value=[]), patch("skills.web.detect", return_value="en"):
        search.return_value.text.return_value = hits
        answer = engine.execute("/web what is Python and what is it used for?", language="en")
    assert answer["ok"]
    assert len(answer["sources"]) == 2
    assert "[1]" in answer["message"] and "[2]" in answer["message"]
    assert "programming language" in answer["message"]
    assert "packages" in answer["message"]


def test_search_plan_expands_product_code():
    subject = subject_of("rx7600")
    canonical, official = topic_hint(subject)
    searches = search_plan("rx7600", subject, canonical, official, facets_of("rx7600"))
    assert "AMD Radeon RX 7600" in searches
    assert any("site:amd.com" in item for item in searches)


def test_web_prefers_definition_over_repository(engine):
    hits = [
        {"title": "Go programming language repository", "href": "https://github.com/golang/go", "body": "Our canonical Git repository is mirrored on GitHub for the Go language."},
        {"title": "The Go Programming Language", "href": "https://go.dev/learn", "body": "Go is an open source programming language designed for building reliable software."},
        {"title": "Go on Grokipedia", "href": "https://grokipedia.com/page/Go", "body": "Go is a programming language."},
    ]
    with patch("skills.web.DDGS") as search, patch("skills.web.page_paragraphs", return_value=[]), patch("skills.web.detect", return_value="en"):
        search.return_value.text.return_value = hits
        answer = engine.execute("/web golang", language="en")
    assert answer["ok"]
    assert "programming language" in answer["message"]
    assert "repository" not in answer["message"].lower()
    assert answer["sources"][0]["url"].startswith("https://go.dev/")
    assert all("grokipedia" not in source["url"] for source in answer["sources"])


def test_web_answers_requested_definition_and_features(engine):
    hits = [{"title": "FastAPI features", "href": "https://fastapi.tiangolo.com/", "body": "FastAPI is a modern web framework for building APIs with Python."}]
    passages = ["FastAPI is a modern web framework for building APIs with Python.",
                "FastAPI provides automatic data validation and interactive documentation for APIs."]
    with patch("skills.web.DDGS") as search, patch("skills.web.page_paragraphs", return_value=passages), patch("skills.web.detect", return_value="en"):
        search.return_value.text.return_value = hits
        answer = engine.execute("/web what is FastAPI and what features does it offer?", language="en")
    assert answer["ok"]
    assert "Definition:" in answer["message"]
    assert "Features:" in answer["message"]
    assert "automatic data validation" in answer["message"]


def test_boa_vista_pe_is_not_treated_as_ambiguous():
    from skills.web import web
    with patch("skills.web.DDGS") as search:
        search.return_value.text.return_value = []
        answer = web("acidente na Boa Vista com morte (PE)", None)
    assert "Você se refere" not in answer["message"]
    assert search.called


def test_compare_and_inspect_skills(engine, tmp_path):
    first = {"ok": True, "message": "Python is a language. [1]", "sources": [{"label": "[1] python.org", "url": "https://python.org", "title": "Python"}]}
    second = {"ok": True, "message": "Go is a language. [1]", "sources": [{"label": "[1] go.dev", "url": "https://go.dev", "title": "Go"}]}
    with patch("skills.compare.web", side_effect=[first, second]):
        answer = engine.execute("/compare Python | Go", language="en")
    assert answer["ok"] and "[2]" in answer["message"]
    assert answer["sources"][1]["label"] == "[2] go.dev"
    engine.settings.data["watched"].append(str(tmp_path))
    file = tmp_path / "sample.py"
    file.write_text("import os\nclass Demo: pass\ndef run(): pass\n", encoding="utf-8")
    inspected = engine.execute(f"/inspect {file}", language="en")
    assert inspected["ok"]
    assert any("Demo" in item for item in inspected["items"])
    assert any("run" in item for item in inspected["items"])

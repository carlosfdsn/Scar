"""Regression checks for the requested local Scar workflows."""
from datetime import date
from unittest.mock import patch

from app.assistant_core import WEEKDAYS, calendar_answer, mode_setting, selected_mode
from app.config import Settings
from app.engine import Engine
from app.file_edit import apply, apply_undo, preview
from app.memory import MemoryStore
from app.project_summary import summary
from app.state import State
from app.web_facts import age_answer


def test_calendar_uses_system_date():
    answer = calendar_answer("que dia é hoje?")
    assert answer["ok"] and str(date.today().year) in answer["message"]
    assert WEEKDAYS[date(2027, 1, 14).weekday()] in calendar_answer("que dia é 14 de janeiro de 2027?")["message"]
    assert not calendar_answer("que dia é 31 de fevereiro de 2027?")["ok"]


def test_greeting_and_low_mode_do_not_search(tmp_path, monkeypatch):
    monkeypatch.setattr("app.state.STATE_FILE", tmp_path / "state.json")
    engine = Engine(Settings(), State())
    assert "Bom dia" in engine.execute("bom dia")["message"]
    answer = engine.execute("o que é calistenia?", mode="low")
    assert answer["mode"] == "low" and "memória local" in answer["message"]
    assert engine.execute("/help")["item_style"] == "commands"
    assert engine.execute("/skills")["panel"]["type"] == "skills"


def test_fn_auto_and_manual_choice():
    assert selected_mode("bom dia") == "low"
    assert selected_mode("explique passo a passo como programar em Python") == "high"
    token = mode_setting.set("medium")
    try:
        assert selected_mode("bom dia") == "medium"
    finally:
        mode_setting.reset(token)


def test_hotspots_accepts_permitted_folder_without_active_project(tmp_path, monkeypatch):
    monkeypatch.setattr("app.state.STATE_FILE", tmp_path / "state.json")
    settings = Settings()
    settings.data["directories"]["downloads"] = str(tmp_path)
    engine = Engine(settings, State())
    (tmp_path / "example.py").write_text("print('hello')\n", encoding="utf-8")
    assert engine.execute("/hotspots")["item_style"] == "hotspot_folders"
    rows = engine.execute(f"/hotspots {tmp_path}")["panel"]["files"]
    assert rows[0]["path"] == "example.py"


def test_resume_summary_strips_markdown(tmp_path):
    (tmp_path / "README.md").write_text("# Example\n\nExample organizes local notes for developers.\n\n## Motivação\n\nDevelopers lose track of notes across projects.\n\n## Objetivos\n\nIt collects and searches notes locally.\n", encoding="utf-8")
    report = summary(tmp_path)
    assert "organizes local notes" in report["definition"]
    assert "lose track" in report["why"]
    assert "searches notes" in report["purpose"]


def test_edit_preview_confirm_and_undo(tmp_path, monkeypatch):
    monkeypatch.setattr("app.state.STATE_FILE", tmp_path / "state.json")
    monkeypatch.setattr("app.file_edit.DATA_DIR", tmp_path / "data")
    settings = Settings()
    settings.data["directories"]["downloads"] = str(tmp_path)
    engine = Engine(settings, State())
    path = tmp_path / "sample.py"
    path.write_text("print(1)\n", encoding="utf-8")
    from app.file_edit import read, undo
    original = read(engine, str(path))
    planned = preview(engine, str(path), "print(2)\n", original["sha256"])
    assert "-print(1)" in planned["output"] and path.read_text() == "print(1)\n"
    result = apply(engine, engine.state.consume(planned["confirm"]))
    assert result["ok"] and path.read_text() == "print(2)\n"
    undo_plan = undo(engine)
    apply_undo(engine, engine.state.consume(undo_plan["confirm"]))
    assert path.read_text() == "print(1)\n"


def test_age_extracts_birth_date_from_a_source():
    source = {"title": "Biografia de Ana Silva", "snippet": "Ana Silva nasceu em 2 de janeiro de 1980 e apresenta programas.", "domain": "example.org", "url": "https://example.org/ana"}
    answer = age_answer("Ana Silva tem quantos anos?", "Ana Silva", [source])
    expected = date.today().year - 1980 - ((date.today().month, date.today().day) < (1, 2))
    assert answer["ok"] and f"{expected} anos" in answer["message"] and answer["sources"]


def test_researched_concept_is_kept_in_sqlite_without_duplicate_graph_node(tmp_path):
    memory = MemoryStore(tmp_path / "memory.sqlite3")
    answer = {"ok": True, "message": "Calistenia é treinamento físico com o peso do corpo. [1]", "sources": [{"url": "https://example.org", "label": "[1] example.org"}]}
    memory.save_web("O que é calistenia?", "pt", answer)
    assert memory.cached_web("O que é calistenia?", "pt")
    assert any(item["kind"] == "learned" for item in memory.search("calistenia"))
    assert memory.graph()["count"] == 1


def test_help_index_contains_commands_and_skills():
    from main import help_index
    entries = help_index()["entries"]
    assert any(item["name"] == "/web" and item["category"] == "Skills" for item in entries)
    assert any(item["name"] == "status" and item["description"] != "Comando local" for item in entries)


def test_practical_web_question_collects_sourced_steps():
    from skills.web import web
    hits = [
        {"title": "Guia de calistenia", "href": "https://example.org/guia", "body": "Para começar na calistenia, crie uma rotina curta de movimentos básicos e aumente as repetições gradualmente."},
        {"title": "Prática de calistenia", "href": "https://example.com/pratica", "body": "Na calistenia, selecione exercícios apropriados ao seu nível e registre o progresso a cada semana."},
    ]
    with patch("skills.web.DDGS") as search, patch("skills.web.page_paragraphs", return_value=[]), patch("skills.web.detect", return_value="pt"):
        search.return_value.text.return_value = hits
        result = web("como fazer calistenia passo a passo?", None)
    assert result["ok"] and "Passo 1" in result["message"] and len(result["sources"]) >= 2


def test_web_uses_the_named_person_and_complete_sentence():
    from skills.web import web
    hits = [
        {"title": "Notícia R7", "href": "https://r7.com/noticia", "body": "O ex-ministro de Jair Bolsonaro foi punido por suas falas durante o julgamento..."},
        {"title": "Jair Bolsonaro", "href": "https://example.org/biografia", "body": "Jair Bolsonaro é um político brasileiro e ex-presidente da República do Brasil."},
    ]
    with patch("skills.web.DDGS") as search, patch("skills.web.page_paragraphs", return_value=[]), patch("skills.web.detect", return_value="pt"):
        search.return_value.text.return_value = hits
        answer = web("quem é bolsonaro?", None)
    assert answer["ok"] and "ex-presidente" in answer["message"]
    assert "ex-ministro" not in answer["message"] and "…" not in answer["message"]


def test_web_parent_question_requires_explicit_relation():
    from skills.web import web
    hits = [
        {"title": "Jair Renan Bolsonaro", "href": "https://example.com/filho", "body": "Jair Renan Bolsonaro é filho de Jair Bolsonaro e apareceu em notícias recentes."},
        {"title": "Jair Bolsonaro: família", "href": "https://example.org/pais", "body": "Jair Bolsonaro é filho de Percy Geraldo Bolsonaro e Olinda Bonturi Bolsonaro."},
    ]
    with patch("skills.web.DDGS") as search, patch("skills.web.page_paragraphs", return_value=[]):
        search.return_value.text.return_value = hits
        answer = web("bolsonaro é filho de quem?", None)
    assert answer["ok"] and "Percy Geraldo Bolsonaro" in answer["message"]
    assert answer["sources"][0]["url"] == "https://example.org/pais"


def test_explorer_opens_gitignore_in_allowed_folder(tmp_path, monkeypatch):
    monkeypatch.setattr("app.state.STATE_FILE", tmp_path / "state.json")
    settings = Settings()
    settings.data["directories"]["downloads"] = str(tmp_path)
    engine = Engine(settings, State())
    hidden = tmp_path / ".gitignore"
    hidden.write_text("*.log\n", encoding="utf-8")
    from app.file_edit import browse, read
    listing = browse(engine, str(tmp_path))
    assert any(item["name"] == ".gitignore" for item in listing["files"])
    assert read(engine, str(hidden))["content"].splitlines() == ["*.log"]


def test_clear_all_conversations_and_messages(tmp_path):
    from app.conversations import Conversations
    store = Conversations(tmp_path / "conversations.sqlite3")
    first = store.create()["id"]
    second = store.create()["id"]
    store.add(first, "user", "primeira conversa")
    store.add(second, "assistant", {"ok": True, "message": "segunda"})
    assert store.clear() == 2
    assert store.list() == [] and store.messages(first) == []

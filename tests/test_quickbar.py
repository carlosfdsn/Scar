from __future__ import annotations

import queue
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

import app.config as config
import app.hotkey as hotkey
import app.quickbar as quickbar
import main
from app.config import Settings


def test_default_hotkey_avoids_existing_claude_shortcut():
    assert hotkey.DEFAULT_HOTKEY == "Ctrl+Alt+S"
    assert config.defaults()["quickbar_hotkey"] == "Ctrl+Alt+S"


@pytest.mark.parametrize("typed,expected", [
    ("ctrl + alt + space", "Ctrl+Alt+Space"),
    ("Shift+Ctrl+F12", "Ctrl+Shift+F12"),
    ("alt+shift+7", "Alt+Shift+7"),
])
def test_hotkey_parser_normalizes_supported_combinations(typed, expected):
    assert hotkey.parse_hotkey(typed).label == expected


@pytest.mark.parametrize("typed", ["A", "Ctrl+Space", "Win+Alt+K", "Ctrl+Alt+Delete", "Ctrl+Ctrl+K"])
def test_hotkey_parser_rejects_unsafe_or_unknown_combinations(typed):
    with pytest.raises(ValueError):
        hotkey.parse_hotkey(typed)


def test_hotkey_conflict_keeps_previous_registration(monkeypatch):
    service = hotkey.HotkeyService("Ctrl+Alt+Space", lambda: None)
    registered, removed = [], []

    def register(_window, identifier, modifiers, key):
        registered.append((identifier, modifiers, key))
        return len(registered) == 1

    def unregister(_window, identifier):
        removed.append(identifier)

    monkeypatch.setattr(hotkey.ctypes, "get_last_error", lambda: 1409, raising=False)
    assert service._install(register, unregister, hotkey.parse_hotkey("Ctrl+Alt+Space")) is None
    error = service._install(register, unregister, hotkey.parse_hotkey("Ctrl+Shift+K"))
    assert "1409" in error
    assert service.status()["active"]
    assert service.status()["shortcut"] == "Ctrl+Alt+Space"
    assert removed == []


def test_quickbar_hotkey_persists_only_after_success(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "SETTINGS_FILE", tmp_path / "settings.json")
    settings = Settings()
    monkeypatch.setattr(main, "settings", settings)
    monkeypatch.setattr(main, "startup_enabled", lambda: False)
    service = SimpleNamespace(status=lambda: {"active": True, "error": None},
                              change=lambda value: value)
    monkeypatch.setattr(main, "hotkey_service", service)
    result = main.update_desktop_settings(main.DesktopSettingsUpdate(quickbar_hotkey="shift+ctrl+f8"))
    assert result["quickbar_hotkey"] == "Ctrl+Shift+F8"
    assert Settings().quickbar_hotkey == "Ctrl+Shift+F8"

    service.change = lambda _value: (_ for _ in ()).throw(OSError("already in use"))
    with pytest.raises(HTTPException) as error:
        main.update_desktop_settings(main.DesktopSettingsUpdate(quickbar_hotkey="Ctrl+Alt+K"))
    assert error.value.status_code == 409
    assert Settings().quickbar_hotkey == "Ctrl+Shift+F8"


def test_quick_search_uses_existing_index_and_limits_query(tmp_path, monkeypatch):
    wanted = tmp_path / "report.txt"
    wanted.write_text("example", encoding="utf-8")
    queries = []
    index = SimpleNamespace(search=lambda query, *, fuzzy=False: (queries.append((query,fuzzy)), [wanted])[1])
    monkeypatch.setattr(main, "file_index", index)
    assert main.quick_search(" ") == {"results": []}
    result = main.quick_search("  report  ")
    assert queries == [("report",True)]
    assert result["results"][0] == {"name": "report.txt", "path": str(wanted),
                                     "folder": str(tmp_path), "kind": "file"}
    with pytest.raises(HTTPException):
        main.quick_search("x" * 101)


def test_quickbar_opens_only_containing_folder(tmp_path, monkeypatch):
    opened, hidden = [], []
    bar = quickbar.QuickBar.__new__(quickbar.QuickBar)
    bar.mode = "files"
    bar.rows = [{"path": str(tmp_path / "invoice.pdf.exe"), "folder": str(tmp_path), "kind": "file"}]
    bar.list = SimpleNamespace(currentRow=lambda: 0)
    bar.settings = SimpleNamespace(allowed=lambda path: path)
    bar.hide = lambda: hidden.append(True)
    bar._set_status = lambda _value: None
    monkeypatch.setattr(quickbar.os, "startfile", lambda path: opened.append(path), raising=False)
    bar._open_folder()
    assert opened == [str(tmp_path)]
    assert hidden == [True]


def test_quickbar_requires_explicit_confirmation(monkeypatch):
    calls, buttons = [], []
    bar = quickbar.QuickBar.__new__(quickbar.QuickBar)
    bar.confirm_token = "approval-token"
    bar.conversation_id = "conversation-id"
    bar.command_id = 0
    bar.base_url = "http://127.0.0.1:18765"
    bar.pt = True
    bar._set_status = lambda _value: None
    bar._set_busy = lambda _value: None
    bar.events = queue.Queue()
    bar._set_confirm_buttons = lambda visible: buttons.append(visible)
    monkeypatch.setattr(quickbar, "request_api", lambda url, path, payload:
                        (calls.append((url, path, payload)), {"ok": True, "message": "done"})[1])
    assert not calls
    bar._confirm()
    kind, (identifier, result) = bar.events.get(timeout=2)
    assert (kind, identifier, result["ok"]) == ("command", 1, True)
    assert calls == [("http://127.0.0.1:18765", "/api/confirm",
                      {"token": "approval-token", "conversation_id": "conversation-id"})]
    assert buttons == [False]

from __future__ import annotations

import asyncio
import sys
from types import SimpleNamespace
from uuid import uuid4

import pytest
from starlette.requests import Request
from starlette.responses import JSONResponse

import app.config as config
import app.desktop as desktop
import main
from app.config import Settings
from app.push import PushService
from app.tray import TrayApp
from skills.todo import TodoStore


def test_paused_alerts_persist_and_hold_due_reminders(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "SETTINGS_FILE", tmp_path / "settings.json")
    settings = Settings()
    store = TodoStore(tmp_path / "todos.sqlite3")
    store.add("reunião", ["2000-01-01T10:00:00+00:00"])
    store.save_subscription("https://push.example/1", '{"endpoint":"https://push.example/1"}')
    events, pushes = [], []
    state = SimpleNamespace(event=lambda kind, text: events.append((kind, text)))
    monkeypatch.setattr("pywebpush.webpush", lambda **kwargs: pushes.append(kwargs))
    service = PushService(store, state, tmp_path, settings)

    settings.set_alerts_paused(True)
    assert Settings().alerts_paused
    service.deliver_due()
    assert store.due_reminders()
    assert not events and not pushes

    settings.set_alerts_paused(False)
    service.deliver_due()
    assert events == [("timer", "reunião")]
    assert len(pushes) == 1
    assert not store.due_reminders()


def test_desktop_settings_use_local_api_guards(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "SETTINGS_FILE", tmp_path / "settings.json")
    settings = Settings()
    monkeypatch.setattr(main, "settings", settings)
    startup = {"enabled": False}
    monkeypatch.setattr(main, "windows_available", lambda: True)
    monkeypatch.setattr(main, "startup_enabled", lambda: startup["enabled"])
    monkeypatch.setattr(main, "set_startup", lambda enabled: startup.update(enabled=enabled))
    monkeypatch.setattr(main.state, "events", [])
    monkeypatch.setattr(main.state, "mascot", "idle")
    main.state.event("download", "sample.zip")
    assert main.get_state()["events"]
    def checked_request(headers):
        scope = {"type": "http", "method": "PATCH", "scheme": "http", "path": "/api/desktop",
                 "headers": [(key.encode(), value.encode()) for key, value in headers.items()]}
        async def next_request(_):
            return JSONResponse({"ok": True})

        return asyncio.run(main.local_only(Request(scope), next_request))

    assert checked_request({"host": "example.com"}).status_code == 403
    assert checked_request({"host": "127.0.0.1:8765", "origin": "https://example.com"}).status_code == 403
    assert not startup["enabled"]
    assert checked_request({"host": "127.0.0.1:8765", "origin": "http://127.0.0.1:8765"}).status_code == 200
    response = main.update_desktop_settings(main.DesktopSettingsUpdate(
        start_with_windows=True, alerts_paused=True))
    assert response["start_with_windows"] is True
    assert response["alerts_paused"] is True
    assert response["windows_available"] is True
    assert settings.alerts_paused
    assert main.get_state()["events"] == []
    main.update_desktop_settings(main.DesktopSettingsUpdate(alerts_paused=False))
    assert main.get_state()["events"]


def test_single_instance_mutex_releases_handle(monkeypatch):
    if not desktop.windows_available():
        pytest.skip("Windows mutex test")
    monkeypatch.setattr(desktop, "MUTEX_NAME", rf"Local\ScarTest{uuid4().hex}")
    first, second = desktop.SingleInstance(), desktop.SingleInstance()
    try:
        assert first.acquire()
        assert first.acquire()
        assert not second.acquire()
    finally:
        first.close()
        second.close()
    third = desktop.SingleInstance()
    try:
        assert third.acquire()
    finally:
        third.close()


def test_windows_startup_is_opt_in_and_reversible(monkeypatch):
    values = {}

    class Key:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            pass

    def open_key(*_args):
        if not values:
            raise FileNotFoundError
        return Key()

    registry = SimpleNamespace(
        HKEY_CURRENT_USER=object(), KEY_SET_VALUE=2, REG_SZ=1,
        OpenKey=open_key, CreateKeyEx=lambda *_: Key(),
        QueryValueEx=lambda _key, name: (values[name], 1),
        SetValueEx=lambda _key, name, _reserved, _kind, value: values.update({name: value}),
        DeleteValue=lambda _key, name: values.pop(name),
    )
    monkeypatch.setitem(sys.modules, "winreg", registry)
    monkeypatch.setattr(desktop, "windows_available", lambda: True)
    monkeypatch.setattr(desktop.sys, "frozen", True, raising=False)
    monkeypatch.setattr(desktop.sys, "executable", r"C:\Program Files\Scar\Scar.exe")

    assert not desktop.startup_enabled()
    desktop.set_startup(True)
    assert desktop.startup_enabled()
    assert values[desktop.RUN_VALUE] == r'"C:\Program Files\Scar\Scar.exe" --background'
    desktop.set_startup(False)
    assert not desktop.startup_enabled()


def test_tray_callbacks_pause_and_exit():
    class SettingsStub:
        alerts_paused = False

        def set_alerts_paused(self, value):
            self.alerts_paused = value

    settings = SettingsStub()
    opened, stopped, updated = [], [], []
    tray = TrayApp.__new__(TrayApp)
    tray.settings = settings
    tray.open_browser = lambda: opened.append(True)
    icon = SimpleNamespace(update_menu=lambda: updated.append(True), stop=lambda: stopped.append(True))

    tray._open(icon, None)
    tray._toggle_alerts(icon, None)
    assert settings.alerts_paused
    tray._toggle_alerts(icon, None)
    tray._exit(icon, None)
    assert not settings.alerts_paused
    assert len(opened) == 1 and len(updated) == 2 and len(stopped) == 1

from __future__ import annotations

import psutil
import pytest
from fastapi import HTTPException

import main
from app.command_help import command_help, topic_for
from app.engine import HELP


def test_every_listed_command_has_help():
    for entry in HELP:
        if not entry.startswith("Português:"):
            assert topic_for(entry), entry


def test_system_snapshot_is_live_and_uses_real_totals():
    sample = main.system_snapshot("pt")
    assert sample["live"] == "sys"
    assert f"{psutil.virtual_memory().total / 1024 ** 3:.1f} GiB" in sample["message"]


def test_help_explains_without_running_anything(monkeypatch):
    def forbidden(*_args, **_kwargs):
        raise AssertionError("help must not run commands")

    for name in ("system_info", "status", "ports", "ip", "ping", "kill", "clean", "organize",
                 "password", "clip", "zip", "extract", "new", "note", "watch"):
        monkeypatch.setattr(main.engine.actions, name, forbidden)
    for entry in HELP:
        if not entry.startswith("Português:"):
            info = command_help(entry, main.engine)
            assert info["purpose"] and info["how"], entry
            assert all(e["text"] and not set("<{") & set(e["command"]) for e in info["examples"]), entry


def test_unknown_help_is_404():
    with pytest.raises(HTTPException):
        main.get_command_help("nope", "pt")


def test_every_topic_has_examples():
    from app.command_help import EXAMPLES, TOPICS
    assert set(TOPICS) == set(EXAMPLES)

import socket
import subprocess

import pytest

from app.config import Settings
from app.engine import Engine
from app.projects import ProjectStore
from app.state import State

# Built at runtime so this file does not trigger the scanner itself.
FAKE_KEY = "AKIA" + "ABCDEFGHIJKLMNOP"


@pytest.fixture
def engine(tmp_path, monkeypatch):
    monkeypatch.setattr("app.state.STATE_FILE", tmp_path / "state.json")
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*args):
        subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)

    git("init")
    git("config", "user.email", "dev@test.local")
    git("config", "user.name", "Dev")
    (repo / "app.py").write_text(f'KEY = "{FAKE_KEY}"\n', encoding="utf-8")
    git("add", ".")
    git("commit", "-m", "feat: first")
    built = Engine(Settings(), State())
    built.projects = ProjectStore(tmp_path / "projects.json")
    built.projects.activate(built.projects.add("demo", str(repo))["id"])
    return built


def test_standup(engine):
    assert "demo: feat: first" in engine.execute("/standup", "en")["output"]


def test_leaks_masks_values(engine):
    answer = engine.execute("/leaks", "en")
    assert "app.py:1 · AWS access key" in answer["items"]
    assert FAKE_KEY not in str(answer)


def test_wrapped(engine):
    data = engine.execute("/wrapped", "en")["wrapped"]
    assert data["total"] == 1 and data["streak"] == 1
    assert data["commits"][0]["subject"] == "feat: first"
    assert data["commits"][0]["files"] == ["app.py"]


@pytest.mark.parametrize("command", ["/standup 0", "/wrapped abc"])
def test_invalid_period(engine, command):
    assert not engine.execute(command, "en")["ok"]


def test_health(engine):
    panel = engine.execute("/health", "en")["panel"]
    failed = {check["label"] for check in panel["checks"] if not check["ok"]}
    assert {"README", "License", "Tests", "CI"} <= failed
    assert panel["score"] == sum(c["points"] for c in panel["checks"] if c["ok"])


def test_hotspots(engine):
    files = engine.execute("/hotspots", "en")["panel"]["files"]
    assert files == [{"path": "app.py", "changes": 1, "lines": 1, "score": 1}]


def test_ports(engine):
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen()
        rows = engine.execute("/ports", "en")["panel"]["ports"]
        row = next(r for r in rows if r["port"] == server.getsockname()[1])
    assert row["self"] and not row["exposed"]

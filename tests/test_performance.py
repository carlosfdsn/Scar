"""Regression checks for idle imports and bounded background work."""
import os
import subprocess
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

from app.config import Settings
from app.indexer import FileIndex
from app.push import PushService
from launcher import DeferredQuickBar
from skills.todo import TodoStore


def test_idle_process_does_not_load_optional_packages(tmp_path):
    env = dict(os.environ, SCAR_DATA_DIR=str(tmp_path))
    subprocess.run(
        [sys.executable, "-c", "import sys, main; "
         "from skills import catalog; assert catalog(); "
         "assert not set(('ddgs','deep_translator','langdetect','playwright',"
         "'cryptography','PySide6')).intersection(sys.modules)"],
        cwd=Path(__file__).resolve().parents[1], env=env, check=True, timeout=30,
    )


def test_deferred_quickbar_quits_without_constructing():
    bar = DeferredQuickBar(lambda: (_ for _ in ()).throw(AssertionError("Qt loaded")))
    bar.request_stop()
    bar.run()


def test_deferred_quickbar_reuses_window_and_closes():
    calls = []
    started = threading.Event()
    stopped = threading.Event()

    def run():
        started.set()
        assert stopped.wait(5)

    def factory():
        calls.append("create")
        return SimpleNamespace(
            request_show=lambda: calls.append("show"),
            request_stop=stopped.set, run=run,
            close=lambda: calls.append("close"),
        )

    bar = DeferredQuickBar(factory)
    worker = threading.Thread(target=bar.run)
    worker.start()
    try:
        assert not calls
        bar.request_show()
        assert started.wait(5)
        bar.request_show()
    finally:
        bar.request_stop()
        worker.join(5)
    assert not worker.is_alive()
    assert calls == ["create", "show", "show", "close"]


def test_push_key_is_lazy_and_persistent(tmp_path):
    store = TodoStore(tmp_path / "tasks.db")
    events = []
    state = SimpleNamespace(event=lambda *args: events.append(args))
    service = PushService(store, state, tmp_path)
    service.notify("local")
    assert events == [("timer", "local")]
    assert not service.key_path.exists()
    key = service.public_key
    assert service.key_path.is_file()
    assert PushService(store, state, tmp_path).public_key == key


def test_file_scan_batches_are_bounded_in_wide_directory(tmp_path, monkeypatch):
    import app.indexer as indexer

    root = tmp_path / "files"
    root.mkdir()
    monkeypatch.setattr(indexer, "DATA_DIR", tmp_path)
    settings = Settings()
    settings.data["directories"] = {"downloads": str(root)}
    settings.data["watched"] = []
    index = FileIndex(settings, SimpleNamespace(mascot="idle"))
    monkeypatch.setattr(indexer.os, "walk", lambda *args, **kwargs:
                        iter([(str(root), [], [f"file-{i}.txt" for i in range(1201)])]))
    monkeypatch.setattr(index, "_row", lambda path, root, generation:
                        (str(path), str(root), path.name, path.name, ".txt", "file",
                         0, 0, str(root), generation))
    counts = []
    write = index._write_batch

    def record(rows):
        counts.append(len(rows))
        write(rows)

    monkeypatch.setattr(index, "_write_batch", record)
    index.scan()
    assert counts == [500, 500, 201]
    assert index.status()["files"] == 1201


def test_task_list_limit_preserves_order(tmp_path):
    store = TodoStore(tmp_path / "tasks.db")
    for text in ("one", "two", "three"):
        store.add(text)
    assert store.list(limit=2) == store.list()[:2]
    assert store.list(limit=0) == []

import tempfile
import time
import unittest
from pathlib import Path
from threading import RLock
from types import SimpleNamespace

from app.automations import AutomationStore
from app.config import Settings
from app.undo import MoveJournal
from app.timeline import Timeline


class AutomationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.events = []
        self.settings = Settings()
        self.settings.data["directories"] = {"downloads": str(self.root)}
        self.settings.data["watched"] = []
        self.settings.data["alerts_paused"] = False
        self.state = SimpleNamespace(event=lambda *args: self.events.append(args),
                                     lock=RLock(), pending={})
        self.actions = SimpleNamespace(status=lambda: {"ok": True, "message": "Ready"})
        self.store = AutomationStore(self.root/"automations.db", self.settings, self.actions, self.state)

    def test_configured_root_normalizes_paths_and_rejects_escape(self):
        nested = self.root / "nested"
        nested.mkdir()
        self.settings.data["directories"] = {"downloads": str(nested / "..")}
        file = self.root / "inside.txt"
        file.touch()
        self.assertEqual(self.settings.allowed(nested / ".." / file.name), file.resolve())
        self.assertEqual(self.settings.allowed(self.root), self.root)
        with self.assertRaises(ValueError):
            self.settings.allowed(self.root / ".." / "outside.txt")

    def test_manual_run_and_history(self):
        job = self.store.save("Status", "status", "", "manual", "")
        self.store.run_now(job)
        self.store.run_now(job)
        self.assertTrue(self.store.tick())
        self.assertFalse(self.store.tick())
        self.assertEqual(self.store.list()["runs"][0]["status"], "ok")

    def test_once_persists_and_does_not_repeat(self):
        due = time.time()+60
        self.store.save("Reminder", "notify", "Hello", "once", str(due), True)
        another = AutomationStore(self.root/"automations.db", self.settings, self.actions, self.state)
        self.assertTrue(another.tick(due+1))
        self.assertFalse(another.tick(due+2))
        self.assertEqual(self.events, [("timer", "Hello")])
        self.assertEqual(another.list()["jobs"][0]["enabled"], 0)

    def test_file_trigger_rejects_other_folders(self):
        watched = self.root/"watch"; watched.mkdir()
        self.store.save("Files", "notify", "New file", "file", str(watched), True)
        ignored = self.root/"else.txt"; ignored.touch()
        self.store.file_created(ignored)
        self.assertFalse(self.store.tick(time.time()+10))
        file = watched/"a.txt"; file.touch()
        self.store.file_created(file)
        self.assertTrue(self.store.tick(time.time()+10))
        self.assertEqual(self.events, [("timer", "New file")])

    def test_interval_runs_once_after_downtime(self):
        self.store.save("Status", "status", "", "interval", "1", True)
        now = time.time()+3600
        self.assertTrue(self.store.tick(now))
        self.assertFalse(self.store.tick(now))
        self.assertGreater(self.store.list()["jobs"][0]["next_run"], now)

    def test_unzip_never_approves_overwrite(self):
        file = self.root/"a.zip"; file.touch()
        self.state.pending["token"] = "pending"
        self.actions.extract = lambda path: {"ok":True,"confirm":"token"}
        job = self.store.save("Extract", "unzip", str(file), "manual", "")
        self.store.run_now(job)
        self.store.tick()
        self.assertEqual(self.store.list()["runs"][0]["status"], "failed")
        self.assertNotIn("token", self.state.pending)

    def test_rejects_arbitrary_commands(self):
        with self.assertRaises(ValueError):
            self.store.save("Shell", "shell", "rm", "manual", "")
        with self.assertRaises(ValueError):
            self.store.save("Invalid", "backup", "../", "manual", "")

    def test_timeline_persists(self):
        log = Timeline(self.root/"timeline.db")
        log.record("find", "Test Project", True)
        again = Timeline(self.root/"timeline.db")
        self.assertEqual(again.recent()[0]["kind"], "find")
        self.assertEqual(again.recent()[0]["project"], "Test Project")

    def test_undo_and_conflict(self):
        journal = MoveJournal(self.root/"moves.db", self.settings)
        source = self.root/"a.txt"; source.write_text("hello")
        target = self.root/"b.txt"
        journal.move(source,target,"first")
        self.assertTrue(target.exists())
        self.assertTrue(journal.undo()["ok"])
        self.assertEqual(source.read_text(),"hello")
        journal.move(source,target,"second")
        target.write_text("changed")
        self.assertFalse(journal.undo()["ok"])
        self.assertEqual(target.read_text(),"changed")
        self.assertFalse(source.exists())


if __name__ == "__main__":
    unittest.main()

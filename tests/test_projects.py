import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from app.projects import ProjectStore


@unittest.skipUnless(shutil.which("git"), "Git is required")
class ProjectStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.store = ProjectStore(self.root / "projects.json")
        self.repo = self.root / "repo"
        self.repo.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=self.repo, check=True)

    def test_crud_persistence_and_active_project(self):
        item = self.store.add("Demo", str(self.repo))
        self.assertTrue(item["valid"])
        with self.assertRaisesRegex(ValueError, "already exists"):
            self.store.add("demo", str(self.repo))
        self.store.activate(item["id"])
        self.assertEqual(self.store.active_path(), self.repo.resolve())
        self.store.update(item["id"], "Renamed", str(self.repo))
        reloaded = ProjectStore(self.store.path)
        self.assertEqual(reloaded.list()["projects"][0]["name"], "Renamed")
        self.assertEqual(reloaded.active_path(), self.repo.resolve())
        reloaded.deactivate(item["id"])
        self.assertIsNone(ProjectStore(self.store.path).list()["active_id"])
        self.assertEqual(len(reloaded.list()["projects"]), 1)
        with self.assertRaisesRegex(ValueError, "No active project"):
            reloaded.active_path()
        reloaded.activate(item["id"])
        reloaded.delete(item["id"])
        self.assertIsNone(reloaded.list()["active_id"])

    def test_cannot_deactivate_another_project(self):
        first = self.store.add("Demo", str(self.repo))
        other = self.root / "other"
        other.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=other, check=True)
        second = self.store.add("Other", str(other))
        self.store.activate(first["id"])
        with self.assertRaisesRegex(ValueError, "no longer active"):
            self.store.deactivate(second["id"])
        self.assertEqual(self.store.list()["active_id"], first["id"])

    def test_invalid_path_and_repository_status(self):
        with self.assertRaisesRegex(ValueError, "does not exist"):
            self.store.add("Missing", str(self.root / "missing"))
        folder = self.root / "plain"
        folder.mkdir()
        with self.assertRaisesRegex(ValueError, "No .git"):
            self.store.add("Plain", str(folder))
        item = self.store.add("Demo", str(self.repo))
        self.store.activate(item["id"])
        shutil.rmtree(self.repo / ".git")
        self.assertFalse(self.store.list()["projects"][0]["valid"])
        with self.assertRaisesRegex(ValueError, "invalid"):
            self.store.active_path()


if __name__ == "__main__":
    unittest.main()

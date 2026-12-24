import os
import tempfile
import unittest
import zipfile
import re
import shutil
import subprocess
from pathlib import Path
from unittest.mock import patch

os.environ["SCAR_DATA_DIR"] = str(Path(__file__).resolve().parents[1] / ".tmp" / "scar-test-data")

from app.config import Settings
from app.engine import Engine
from app.indexer import FileIndex, _Handler
from app.memory import MemoryStore
from app.state import State
from app.projects import ProjectStore
from watchdog.events import DirMovedEvent


class ScarCoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1] / ".tmp")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.settings = Settings()
        for key in self.settings.data["directories"]:
            self.settings.data["directories"][key] = str(self.root / key)
            (self.root / key).mkdir()
        self.state = State()
        self.state.data = {"history": [], "notes": [], "clipboard": []}
        self.engine = Engine(self.settings, self.state)
        self.engine.projects = ProjectStore(self.root / "projects.json")
        self.engine.actions.projects = self.engine.projects

    def activate_repo(self, repo):
        project = self.engine.projects.add(repo.name, str(repo))
        self.engine.projects.activate(project["id"])

    def test_archive_extract_and_overwrite_confirmation(self):
        source = self.root / "downloads" / "sample.zip"
        with zipfile.ZipFile(source, "w") as archive:
            archive.writestr("hello.txt", "hi")
        first = self.engine.execute("unzip recent")
        self.assertTrue(first["ok"])
        self.assertEqual((self.root / "downloads" / "sample" / "hello.txt").read_text(), "hi")
        second = self.engine.execute("unzip recent")
        self.assertIn("confirm", second)
        self.assertEqual(self.state.consume(second["confirm"])["op"], "extract")

    def test_archive_traversal_rejected(self):
        source = self.root / "downloads" / "unsafe.zip"
        with zipfile.ZipFile(source, "w") as archive:
            archive.writestr("../escape.txt", "no")
        response = self.engine.execute("unzip recent")
        self.assertFalse(response["ok"])
        self.assertFalse((self.root / "escape.txt").exists())

    def test_alias_chain_and_path_guard(self):
        self.assertTrue(self.engine.execute("alias n = note")["ok"])
        self.assertTrue(self.engine.execute("n first && note second")["ok"])
        self.assertEqual([n["text"] for n in self.state.data["notes"][:2]], ["second", "first"])
        self.assertFalse(self.engine.execute("unzip ../outside.zip")["ok"])

    def test_portuguese_commands(self):
        self.assertTrue(self.engine.execute("estado")["ok"])
        self.assertTrue(self.engine.execute("nota olá && ajuda")["ok"])
        self.assertEqual(self.state.data["notes"][0]["text"], "olá")

    def test_indexed_nested_lookup_and_deletion(self):
        nested = self.root / "projects" / "example" / "src"
        nested.mkdir(parents=True)
        file = nested / "module.py"
        file.write_text("print('hi')")
        index = FileIndex(self.settings, self.state)
        self.settings.index = index
        index.scan()
        self.assertEqual(self.settings.find("module.py", kind="file"), [file])
        self.assertGreater(index.status()["files"], 0)
        file.unlink()
        index.remove(file)
        self.assertEqual(self.settings.find("module.py", kind="file"), [])

    def test_moved_directory_updates_nested_paths(self):
        source = self.root / "projects" / "old"
        source.mkdir()
        (source / "child.py").write_text("pass")
        index = FileIndex(self.settings, self.state)
        self.settings.index = index
        index.scan()
        destination = source.with_name("new")
        source.rename(destination)
        _Handler(index).on_moved(DirMovedEvent(str(source), str(destination)))
        self.assertEqual(self.settings.find("child.py"), [destination / "child.py"])

    def test_web_skill_and_chain(self):
        hits = [{"title": "FastAPI docs", "href": "https://fastapi.tiangolo.com/",
                 "body": "FastAPI is a Python framework for building APIs."}]
        with patch("skills.web.DDGS") as search:
            search.return_value.text.return_value = hits
            response = self.engine.execute("/web FastAPI && note checked", language="en")
        self.assertTrue(response["ok"])
        self.assertEqual(response["steps"][0]["sources"][0]["label"], "[1] fastapi.tiangolo.com")
        self.assertEqual(self.state.data["notes"][0]["text"], "checked")

    def test_web_translation_respects_portuguese_language(self):
        hits = [{"title": "JavaScript", "href": "https://example.com/javascript",
                 "body": "JavaScript is a programming language used on websites."}]
        with patch("skills.web.DDGS") as search, patch("skills.web.page_paragraphs", return_value=[]), \
             patch("skills.web.detect", return_value="en"), patch("skills.web.MyMemoryTranslator") as translator:
            search.return_value.text.return_value = hits
            translator.return_value.translate.return_value = "JavaScript é uma linguagem usada em sites."
            result = self.engine.execute("/web javascript", language="pt")
        self.assertTrue(result["ok"])
        self.assertIn("linguagem usada", result["message"])

    def test_local_memory_links_notes_and_caches_sourced_answers(self):
        memory = MemoryStore(self.root / "memory.sqlite3")
        self.engine.memory = memory
        self.assertTrue(self.engine.execute("nota JavaScript serve para páginas web")["ok"])
        self.assertTrue(self.engine.execute("nota JavaScript também roda no servidor")["ok"])
        results = self.engine.execute("memoria javascript")
        self.assertEqual(len(results["items"]), 2)
        graph = memory.graph()
        self.assertEqual(graph["count"], 2)
        self.assertTrue(any(node["label"] == "javascript" for node in graph["nodes"]))
        answer = {"ok": True, "message": "JavaScript é uma linguagem de programação.", "sources": [{"url": "https://developer.mozilla.org/", "label": "MDN"}]}
        memory.save_web("O que é JavaScript?", "pt", answer)
        self.assertTrue(memory.cached_web("O que é JavaScript?", "pt")["cached"])
        self.assertIsNone(memory.cached_web("O que é JavaScript?", "en"))
        self.assertEqual(memory.graph()["count"], 3)
        with patch("skills.web.DDGS", side_effect=AssertionError("Web search should not run")):
            cached = self.engine.execute("/web O que é JavaScript?", language="pt")
        self.assertTrue(cached["cached"])

    @unittest.skipUnless(shutil.which("git"), "Git is required")
    def test_auto_commit_previews_files_and_excludes_secrets(self):
        repo = self.root / "projects" / "demo"
        repo.mkdir()
        def git(*args):
            return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()
        git("init", "-q")
        git("config", "user.name", "Scar Test")
        git("config", "user.email", "scar@example.invalid")
        (repo / "README.md").write_text("Demo\n", encoding="utf-8")
        git("add", "README.md")
        git("commit", "-qm", "chore: initial commit")
        self.activate_repo(repo)
        (repo / "feature.py").write_text("def show_status():\n    return 'ready'\n", encoding="utf-8")
        (repo / ".env").write_text("TOKEN=secret\n", encoding="utf-8")
        preview = self.engine.execute("git commit")
        self.assertTrue(preview["ok"])
        self.assertIn("confirm", preview)
        self.assertEqual(preview["items"], ["feature.py"])
        self.assertIn(".env", preview["output"])
        self.assertIn("feat:", preview["message"])
        saved = self.state.consume(preview["confirm"])
        committed = self.engine.actions.execute_confirmed(saved)
        self.assertTrue(committed["ok"])
        self.assertIn("feat:", git("log", "-1", "--format=%s"))
        self.assertIn("?? .env", git("status", "--short"))

    @unittest.skipUnless(shutil.which("git"), "Git is required")
    def test_auto_commit_rejects_changed_preview(self):
        repo = self.root / "projects" / "demo"
        repo.mkdir()
        def git(*args):
            return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()
        git("init", "-q")
        git("config", "user.name", "Scar Test")
        git("config", "user.email", "scar@example.invalid")
        (repo / "README.md").write_text("Demo\n", encoding="utf-8")
        git("add", "README.md")
        git("commit", "-qm", "chore: initial commit")
        self.activate_repo(repo)
        (repo / "README.md").write_text("Demo changed\n", encoding="utf-8")
        preview = self.engine.execute("git commit")
        (repo / "README.md").write_text("Demo changed again\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Files changed since the preview"):
            self.engine.actions.execute_confirmed(self.state.consume(preview["confirm"]))
        self.assertEqual(git("log", "-1", "--format=%s"), "chore: initial commit")

    @unittest.skipUnless(shutil.which("git"), "Git is required")
    def test_first_auto_commit_in_active_project(self):
        repo = self.root / "projects" / "fresh"
        repo.mkdir()
        self.assertFalse(self.engine.execute("git status")["ok"])
        subprocess.run(["git", "-C", str(repo), "init"], check=True, capture_output=True)
        self.activate_repo(repo)
        self.assertTrue(self.engine.execute("git status")["ok"])
        subprocess.run(["git", "-C", str(repo), "config", "user.name", "Scar Test"], check=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.email", "scar@example.invalid"], check=True)
        (repo / "main.py").write_text("def greet():\n    return 'hello'\n", encoding="utf-8")
        preview = self.engine.execute("git commit")
        self.assertIn("confirm", preview)
        self.assertTrue(self.engine.actions.execute_confirmed(self.state.consume(preview["confirm"]))["ok"])

    @unittest.skipUnless(shutil.which("git"), "Git is required")
    def test_git_commands_use_only_active_project_and_report_failures(self):
        first = self.root / "projects" / "first"
        second = self.root / "projects" / "second"
        for repo in (first, second):
            repo.mkdir()
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            (repo / "README.md").write_text(repo.name, encoding="utf-8")
        self.activate_repo(first)
        self.assertIn("README.md", self.engine.execute("git status --short")["message"])
        self.assertEqual(Path(self.engine.execute("git rev-parse --show-toplevel")["message"]).resolve(), first)
        self.assertFalse(self.engine.execute("git push")["ok"])
        self.assertFalse(self.engine.execute(f"git -C {second} status")["ok"])
        item = self.engine.projects.add("second", str(second))
        self.engine.projects.activate(item["id"])
        self.assertEqual(Path(self.engine.execute("git rev-parse --show-toplevel")["message"]).resolve(), second)
        self.engine.projects.deactivate(item["id"])
        self.assertIn("No active project", self.engine.execute("git status")["message"])

    def test_everyday_commands(self):
        self.assertEqual(self.engine.execute("calcular 2 + 3 * 4")["message"], "14")
        self.assertFalse(self.engine.execute("calc __import__('os')")["ok"])
        self.engine.execute("nota comprar leite")
        self.assertEqual(self.engine.execute("notas")["items"][0]["text"], "comprar leite")

    def test_web_ambiguous_place_and_mismatched_news(self):
        from skills.web import web
        self.assertIn("Recife", web("acidente na boa vista com morte", None)["message"])
        hits = [
            {"title": "Acidente em Boa Viagem, Recife", "href": "https://example.com/viagem", "body": "Acidente com mortes em Boa Viagem, Recife"},
            {"title": "Crime na Boa Vista, Recife", "href": "https://example.org/vista", "body": "Morte por assassinato na Boa Vista em Recife"},
        ]
        with patch("skills.web.DDGS") as search:
            search.return_value.text.return_value = hits
            result = web("acidente na boa vista em recife com morte", None)
        self.assertFalse(result["ok"])
        self.assertIn("não encontrei", result["message"].lower())

    def test_folder_graph_markdown(self):
        from skills.graph import folder_graph
        project = self.root / "projects" / "demo"
        project.mkdir()
        (project / "README.md").write_text("# Demo\n\nUma aplicação para testar grafos.\n\n```bash\npython main.py\n```", encoding="utf-8")
        (project / "main.py").write_text("print('demo')", encoding="utf-8")
        graph = folder_graph(project)
        self.assertIn("## O que é", graph["markdown"])
        self.assertIn("## Para que é utilizado", graph["markdown"])
        self.assertIn("## Como utilizar", graph["markdown"])
        self.assertIn("```mermaid", graph["markdown"])
        self.assertGreater(len(graph["graph"]["nodes"]), 1)
        from skills.graph import GRAPH_DIR
        archive_path = GRAPH_DIR / graph["download_url"].split("/")[-1]
        with zipfile.ZipFile(archive_path) as archive:
            files = archive.namelist()
            self.assertTrue(any(name.endswith("00 - Comece aqui.md") for name in files))
            self.assertGreaterEqual(len([name for name in files if name.endswith(".md")]), 4)
            stems = {name.rsplit("/", 1)[-1].removesuffix(".md") for name in files}
            for name in files:
                if not name.endswith(".md"): continue
                body = archive.read(name).decode("utf-8")
                for target in re.findall(r"\[\[([^]|]+)", body):
                    self.assertIn(target.rsplit("/", 1)[-1], stems)

    def test_topic_graph_sections(self):
        from skills.graph import topic_graph
        response = {"ok": True, "message": "JavaScript é uma linguagem de programação para páginas web.", "sources": [{"url":"https://developer.mozilla.org/pt-BR/docs/Web/JavaScript", "title":"MDN JavaScript"}]}
        with patch("skills.graph.web", return_value=response):
            graph = topic_graph("javascript", self.engine)
        self.assertEqual(len([n for n in graph["graph"]["nodes"] if n["type"] == "section"]), 3)
        self.assertTrue(Path(graph["download_url"].split('/')[-1]).suffix == ".zip")

    def test_conversation_threads_persist_and_separate_messages(self):
        from app.conversations import Conversations
        db = Conversations(self.root / "conversations.sqlite3")
        first, second = db.create(), db.create()
        db.add(first["id"], "user", "estado")
        db.add(first["id"], "assistant", {"ok": True, "message": "CPU 1%"})
        db.add(second["id"], "user", "ajuda")
        reopened = Conversations(self.root / "conversations.sqlite3")
        self.assertEqual(len(reopened.messages(first["id"])), 2)
        self.assertEqual(len(reopened.messages(second["id"])), 1)
        self.assertEqual(next(item for item in reopened.list() if item["id"] == first["id"])["title"], "estado")

    def test_api_state_exposes_index_status(self):
        import main
        self.assertIn("files", main.get_state()["index"])


if __name__ == "__main__":
    unittest.main()

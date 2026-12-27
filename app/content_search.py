"""Opt-in persistent full-text index for local documents and code."""
from __future__ import annotations
import os
import re
import sqlite3
import threading
import zipfile
from contextlib import closing
from pathlib import Path
from xml.etree import ElementTree

TEXT = {".txt",".md",".py",".go",".rs",".js",".ts",".html",".css",".json",".csv",".toml",".yaml",".yml",".sql",".log"}
DOCUMENTS = {".pdf",".docx",".xlsx"}
EXCLUDED = {"node_modules","venv","__pycache__","dist","build"}
SENSITIVE = ("secret", "credential", "password", "private_key", "token", "id_rsa", "id_ed25519")
MAX_TEXT = 262144
MAX_FILES = 5000


def permitted(path: Path):
    return (not path.is_symlink() and not any(part.startswith(".") or part.casefold() in EXCLUDED for part in path.parts)
            and not any(word in path.name.casefold() for word in SENSITIVE) and path.suffix.lower() in TEXT | DOCUMENTS)


def extract(path: Path):
    suffix = path.suffix.lower()
    if suffix in TEXT:
        with path.open("rb") as stream:
            return stream.read(MAX_TEXT).decode("utf-8-sig", errors="replace")
    if suffix == ".pdf":
        from pypdf import PdfReader
        reader = PdfReader(path)
        if reader.is_encrypted:
            return ""
        return "\n".join((page.extract_text() or "")[:16384] for page in reader.pages[:30])[:MAX_TEXT]
    # Guard compressed office documents against oversized decompression.
    with zipfile.ZipFile(path) as archive:
        if sum(info.file_size for info in archive.infolist()) > 32 * 1024 * 1024:
            return ""
        if suffix == ".docx":
            xml = archive.read("word/document.xml")
            return " ".join(ElementTree.fromstring(xml).itertext())[:MAX_TEXT]
    if suffix == ".xlsx":
        from openpyxl import load_workbook
        workbook = load_workbook(path, read_only=True, data_only=True)
        try:
            parts = []
            length = 0
            for sheet in workbook.worksheets[:10]:
                for row in sheet.iter_rows(max_row=500, max_col=50, values_only=True):
                    value = " ".join(str(cell) for cell in row if cell is not None)[:8192]
                    parts.append(value)
                    length += len(value)
                    if length >= MAX_TEXT:
                        return "\n".join(parts)[:MAX_TEXT]
            return "\n".join(parts)[:MAX_TEXT]
        finally:
            workbook.close()
    return ""


class ContentSearch:
    def __init__(self, path, settings):
        self.path, self.settings = Path(path), settings
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS roots(path TEXT PRIMARY KEY)")
            db.execute("CREATE TABLE IF NOT EXISTS metadata(path TEXT PRIMARY KEY,mtime INTEGER,size INTEGER)")
            db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS content USING fts5(path UNINDEXED,body, tokenize='unicode61 remove_diacritics 2')")

    def roots(self):
        with closing(sqlite3.connect(self.path)) as db:
            return [Path(row[0]) for row in db.execute("SELECT path FROM roots")]

    def add(self, path):
        raw = Path(path).expanduser()
        if not raw.is_absolute() or raw.is_symlink():
            raise ValueError("Use an absolute folder path.")
        root = self.settings.allowed(raw)
        if not root.is_dir():
            raise ValueError("Folder does not exist.")
        if root.name.startswith("."):
            raise ValueError("Hidden folders are excluded.")
        with self.lock, closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT OR IGNORE INTO roots VALUES (?)", (str(root),))
        return self.refresh(root)

    def remove_root(self, root):
        path = str(Path(root).expanduser().resolve())
        if Path(path) not in self.roots():
            raise ValueError("Folder is not registered for content indexing.")
        with self.lock, closing(sqlite3.connect(self.path)) as db, db:
            db.execute("DELETE FROM roots WHERE path=?", (path,))
        self.prune()

    def _eligible(self, path, roots):
        return permitted(path) and any(root in path.parents for root in roots)

    def upsert(self, path, roots=None):
        raw = Path(path)
        roots = self.roots() if roots is None else roots
        if not self._eligible(raw, roots):
            return False
        try:
            path = self.settings.allowed(raw)
            if not self._eligible(path, roots) or not path.is_file():
                return False
            stat = path.stat()
            if stat.st_size > (10_000_000 if path.suffix.lower() in DOCUMENTS else 1_000_000):
                self.remove(path)
                return False
            with self.lock, closing(sqlite3.connect(self.path)) as db, db:
                stamp = (stat.st_mtime_ns, stat.st_size)
                if db.execute("SELECT mtime,size FROM metadata WHERE path=?", (str(path),)).fetchone() == stamp:
                    return True
                if not self._eligible(path, self.roots()):
                    return False
                try:
                    text = extract(path)
                except (OSError,ValueError,KeyError,zipfile.BadZipFile,ElementTree.ParseError):
                    self.remove(path)
                    return False
                except Exception:
                    # Malformed or encrypted third-party file parser errors do not stop indexing.
                    self.remove(path)
                    return False
                db.execute("DELETE FROM content WHERE path=?", (str(path),))
                db.execute("INSERT INTO content(path,body) VALUES (?,?)", (str(path),text))
                db.execute("INSERT OR REPLACE INTO metadata VALUES (?,?,?)", (str(path),*stamp))
                return True
        except (OSError,ValueError):
            return False

    def remove(self, path):
        value = str(path)
        with self.lock, closing(sqlite3.connect(self.path)) as db, db:
            prefix = value + os.sep
            args = (value,prefix,prefix)
            db.execute("DELETE FROM content WHERE path=? OR substr(path,1,length(?))=?", args)
            db.execute("DELETE FROM metadata WHERE path=? OR substr(path,1,length(?))=?", args)

    def prune(self):
        roots = self.roots()
        with self.lock, closing(sqlite3.connect(self.path)) as db, db:
            for (value,) in db.execute("SELECT path FROM metadata").fetchall():
                path = Path(value)
                try:
                    valid = self._eligible(path, roots) and self.settings.allowed(path).is_file()
                except (OSError,ValueError):
                    valid = False
                if not valid:
                    db.execute("DELETE FROM content WHERE path=?", (value,))
                    db.execute("DELETE FROM metadata WHERE path=?", (value,))

    def refresh(self, root):
        count = 0
        roots = self.roots()
        for directory, dirs, files in os.walk(root, followlinks=False):
            dirs[:] = [name for name in dirs if not name.startswith(".") and name.casefold() not in EXCLUDED and not (Path(directory)/name).is_symlink()]
            for name in files:
                if count >= MAX_FILES:
                    return count
                path = Path(directory)/name
                if self._eligible(path, roots):
                    count += 1
                    self.upsert(path, roots)
        return count

    def refresh_all(self):
        for root in self.roots():
            try:
                self.settings.allowed(root)
                self.refresh(root)
            except (OSError, ValueError):
                continue
        self.prune()

    def search(self, query):
        tokens = re.findall(r"\w+",query,flags=re.UNICODE)[:20]
        if not tokens:
            raise ValueError("Enter search words.")
        expression = " AND ".join('"'+token+'"' for token in tokens)
        with closing(sqlite3.connect(self.path)) as db:
            rows = db.execute("SELECT path FROM content WHERE content MATCH ? ORDER BY rank LIMIT 60",(expression,)).fetchall()
        out = []
        roots = self.roots()
        for (value,) in rows:
            try:
                path = Path(value)
                if self._eligible(path, roots) and self.settings.allowed(path).is_file():
                    out.append({"path":value})
            except (OSError,ValueError):
                continue
        return out[:30]

"""Locally registered Git projects and the active project."""
from __future__ import annotations

import subprocess
from pathlib import Path
from threading import RLock
from uuid import uuid4

from .config import DATA_DIR, load_json, save_json


PROJECTS_FILE = DATA_DIR / "projects.json"


def git_status(path: Path) -> tuple[bool, str]:
    if not path.is_dir():
        return False, "Path does not exist or is not a directory."
    if not (path / ".git").exists():
        return False, "No .git entry in this directory."
    try:
        check = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=path,
                               capture_output=True, text=True, timeout=10, shell=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        return False, f"Could not check Git repository: {error}"
    if check.returncode:
        return False, (check.stderr or check.stdout).strip() or "Git could not open this repository."
    if Path(check.stdout.strip()).resolve() != path.resolve():
        return False, "Git root does not match the project path."
    return True, ""


class ProjectStore:
    def __init__(self, path: Path = PROJECTS_FILE) -> None:
        self.path = path
        self.lock = RLock()
        stored = load_json(path, {})
        self.projects = stored.get("projects", []) if isinstance(stored, dict) else []
        self.active_id = stored.get("active_id") if isinstance(stored, dict) else None
        if not isinstance(self.projects, list):
            self.projects = []

    def _save(self) -> None:
        save_json(self.path, {"projects": self.projects, "active_id": self.active_id})

    def _find(self, project_id: str) -> dict:
        item = next((p for p in self.projects if p["id"] == project_id), None)
        if item is None:
            raise KeyError("Project not found.")
        return item

    def _view(self, item: dict) -> dict:
        valid, error = git_status(Path(item["path"]))
        return {**item, "valid": valid, "error": error, "active": item["id"] == self.active_id}

    def list(self) -> dict:
        with self.lock:
            return {"projects": [self._view(item) for item in self.projects],
                    "active_id": self.active_id}

    def _clean(self, name: str, path: str, exclude_id: str | None = None) -> tuple[str, str]:
        name = name.strip()
        if not name:
            raise ValueError("Project name is required.")
        if any(p["name"].casefold() == name.casefold() and p["id"] != exclude_id for p in self.projects):
            raise ValueError("Project name already exists.")
        if not path.strip():
            raise ValueError("Project path is required.")
        resolved = Path(path.strip()).expanduser().resolve()
        valid, error = git_status(resolved)
        if not valid:
            raise ValueError(error)
        return name, str(resolved)

    def add(self, name: str, path: str) -> dict:
        with self.lock:
            name, path = self._clean(name, path)
            item = {"id": uuid4().hex, "name": name, "path": path}
            self.projects.append(item)
            self._save()
            return self._view(item)

    def update(self, project_id: str, name: str, path: str) -> dict:
        with self.lock:
            item = self._find(project_id)
            name, path = self._clean(name, path, project_id)
            item.update(name=name, path=path)
            self._save()
            return self._view(item)

    def delete(self, project_id: str) -> None:
        with self.lock:
            self._find(project_id)
            self.projects = [p for p in self.projects if p["id"] != project_id]
            if self.active_id == project_id:
                self.active_id = None
            self._save()

    def activate(self, project_id: str) -> dict:
        with self.lock:
            item = self._find(project_id)
            valid, error = git_status(Path(item["path"]))
            if not valid:
                raise ValueError(error)
            self.active_id = project_id
            self._save()
            return self._view(item)

    def deactivate(self, project_id: str) -> None:
        with self.lock:
            self._find(project_id)
            if self.active_id != project_id:
                raise ValueError("Project is no longer active.")
            self.active_id = None
            self._save()

    def active_path(self) -> Path:
        with self.lock:
            if self.active_id is None:
                raise ValueError("No active project. Select a project in Projects first.")
            try:
                item = self._find(self.active_id)
            except KeyError as error:
                raise ValueError("Active project no longer exists. Select another project.") from error
            path = Path(item["path"])
            valid, reason = git_status(path)
            if not valid:
                raise ValueError(f"Active project '{item['name']}' is invalid: {reason}")
            return path

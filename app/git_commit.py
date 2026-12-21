"""Deterministic, reviewable local Git commits."""
from __future__ import annotations

import hashlib
import ast
import os
import re
import subprocess
from collections import Counter
from pathlib import Path, PurePosixPath


SENSITIVE = re.compile(r"(^|/)(?:\.env(?:\..*)?|\.cater|\.venv|venv|node_modules|__pycache__|\.aws|\.ssh|secrets?(?:\..*)?|credentials?(?:\..*)?|id_(?:rsa|ed25519)|.*\.(?:pem|p12|pfx|key|sqlite3?|db))($|/)", re.I)
GENERIC = {"app", "src", "static", "tests", "test", "main", "index", "__init__", "style", "readme", "pyproject"}


def git(repo: Path, *args: str, timeout: int = 30) -> subprocess.CompletedProcess[str]:
    try:
        proc = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout, shell=False)
    except FileNotFoundError as exc:
        raise ValueError("Git is not installed or is not on PATH.") from exc
    except subprocess.TimeoutExpired as exc:
        raise ValueError("Git command timed out.") from exc
    return proc


def checked(repo: Path, *args: str, timeout: int = 30) -> str:
    proc = git(repo, *args, timeout=timeout)
    if proc.returncode:
        raise ValueError((proc.stderr or proc.stdout).strip() or f"Git exited with code {proc.returncode}.")
    return proc.stdout.strip()


def status(repo: Path) -> tuple[str, list[dict]]:
    proc = git(repo, "-c", "core.quotepath=false", "status", "--porcelain=v1", "-z", "--untracked-files=all")
    if proc.returncode:
        raise ValueError((proc.stderr or proc.stdout).strip() or "Could not read Git status.")
    raw = proc.stdout
    entries = raw.split("\0")
    changes = []
    index = 0
    while index < len(entries) and entries[index]:
        entry = entries[index]
        code, path = entry[:2], entry[3:]
        paths = [path]
        if "R" in code or "C" in code:
            index += 1
            if index >= len(entries) or not entries[index]:
                raise ValueError("Could not read renamed Git path.")
            paths.append(entries[index])
        if not path or any(PurePosixPath(p).is_absolute() or ".." in PurePosixPath(p).parts for p in paths):
            raise ValueError("Invalid path in Git status.")
        changes.append({"code": code, "path": path, "paths": paths})
        index += 1
    digest = hashlib.sha256(raw.encode("utf-8"))
    for change in changes:
        for relative in change["paths"]:
            path = repo / relative
            digest.update(relative.encode("utf-8"))
            if path.is_symlink():
                digest.update(os.readlink(path).encode("utf-8", errors="replace"))
            elif path.is_file():
                try:
                    with path.open("rb") as stream:
                        for block in iter(lambda: stream.read(1024 * 1024), b""):
                            digest.update(block)
                except OSError as exc:
                    raise ValueError(f"Could not inspect changed file: {relative}") from exc
            else:
                digest.update(b"<deleted>")
    return digest.hexdigest(), changes


def added_python_symbols(repo: Path, changes: list[dict]) -> list[str]:
    symbols = []
    for change in changes:
        path = change["path"]
        if not path.endswith(".py") or change["code"] == " D":
            continue
        try:
            current = ast.parse((repo / path).read_text(encoding="utf-8"))
            previous = git(repo, "show", f"HEAD:{path}")
            old = ast.parse(previous.stdout) if previous.returncode == 0 else ast.parse("")
        except (OSError, SyntaxError, UnicodeError):
            continue
        names = lambda tree: {node.name for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and not node.name.startswith("_")}
        symbols.extend(name for name in names(current) - names(old) if not name.startswith("test_"))
    return sorted(set(symbols))


def message_for(repo: Path, changes: list[dict]) -> str:
    paths = [change["path"] for change in changes]
    suffixes = {Path(path).suffix.lower() for path in paths}
    if all(path.lower().endswith((".md", ".rst", ".txt")) for path in paths):
        kind = "docs"
    elif all("test" in PurePosixPath(path).parts or Path(path).name.startswith("test_") for path in paths):
        kind = "test"
    elif all(suffix in {".css", ".scss", ".svg", ".png", ".webp"} for suffix in suffixes):
        kind = "style"
    elif any(change["code"] == "??" for change in changes):
        kind = "feat"
    else:
        kind = "fix" if any("fix" in path.lower() for path in paths) else "chore"
    scopes = [part for path in paths for part in PurePosixPath(path).parts[:-1] if part not in GENERIC]
    stems = [Path(path).stem.removeprefix("test_").replace("_", "-") for path in paths]
    topics = [stem for stem in stems if stem.lower() not in GENERIC and not stem.isdigit()]
    scope = Counter(scopes).most_common(1)[0][0] if scopes else ""
    scope = re.sub(r"[^a-z0-9_-]", "-", scope.casefold()).strip("-")
    topic = Counter(topics).most_common(1)[0][0] if topics else "project"
    symbols = added_python_symbols(repo, changes)
    if len(symbols) == 1:
        topic = re.sub(r"(?<!^)(?=[A-Z])", " ", symbols[0]).replace("_", " ").lower()
    verb = "add" if kind == "feat" else "update"
    subject = f"{verb} {topic}" if len(set(topics)) <= 1 else f"{verb} {topic} and related files"
    prefix = f"{kind}({scope})" if scope else kind
    return f"{prefix}: {subject}"[:72].rstrip()


def validate_message(message: str) -> str:
    message = message.strip().strip('"').strip("'")
    if not message or len(message) > 72 or any(ord(char) < 32 for char in message):
        raise ValueError("Commit message must be one line of 1–72 characters.")
    if not re.match(r"^(feat|fix|docs|test|style|refactor|perf|chore|build|ci)(\([a-z0-9_-]+\))?: .+", message, re.I):
        raise ValueError("Use a Conventional Commit message, such as feat: improve search.")
    return message


def plan(repo: Path, custom_message: str | None = None) -> dict:
    root = Path(checked(repo, "rev-parse", "--show-toplevel")).resolve()
    if root != repo.resolve():
        raise ValueError("Choose the repository root folder.")
    if git(repo, "diff", "--cached", "--quiet").returncode != 0:
        raise ValueError("There are already staged changes. Commit or unstage them before using auto commit.")
    head_check = git(repo, "rev-parse", "HEAD")
    head = head_check.stdout.strip() if head_check.returncode == 0 else ""
    fingerprint, changes = status(repo)
    if any(change["code"] in {"DD", "AU", "UD", "UA", "DU", "AA", "UU"} for change in changes):
        raise ValueError("Resolve Git merge conflicts before committing.")
    selected = [change for change in changes if not any(SENSITIVE.search(path.replace("\\", "/")) for path in change["paths"])]
    skipped = [change["path"] for change in changes if change not in selected]
    if not selected:
        raise ValueError("No safe changes to commit. Sensitive files are excluded.")
    message = validate_message(custom_message) if custom_message else message_for(root, selected)
    return {"repo": str(root), "head": head, "fingerprint": fingerprint, "message": message,
            "files": [change["path"] for change in selected], "skipped": skipped,
            "paths": list(dict.fromkeys(path for change in selected for path in change["paths"]))}


def commit(expected: dict) -> dict:
    repo = Path(expected["repo"]).resolve()
    current = plan(repo, expected["message"])
    if current["head"] != expected["head"] or current["fingerprint"] != expected["fingerprint"] or current["paths"] != expected["paths"]:
        raise ValueError("Files changed since the preview. Run git commit again to review the new changes.")
    paths = current["paths"]
    try:
        for start in range(0, len(paths), 40):
            checked(repo, "add", "-A", "--", *paths[start:start + 40])
        staged = checked(repo, "diff", "--cached", "--name-only", "-z")
        if not staged:
            raise ValueError("There is nothing staged to commit.")
        output = checked(repo, "commit", "-m", current["message"], timeout=90)
    except Exception:
        for start in range(0, len(paths), 40):
            git(repo, "restore", "--staged", "--", *paths[start:start + 40])
        raise
    commit_id = checked(repo, "rev-parse", "--short", "HEAD")
    return {"ok": True, "message": f"Commit {commit_id}: {current['message']}", "state": "coding",
            "items": current["files"], "commit": commit_id}

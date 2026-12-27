"""Explicitly approved, hash-pinned local RPA scripts. Runs as the current user."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


def digest(path: Path) -> str:
    if path.stat().st_size > 2_000_000:
        raise ValueError("Script exceeds 2 MB.")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(argument, settings):
    try:
        value = json.loads(argument) if argument.lstrip().startswith("{") else {"path": argument}
    except json.JSONDecodeError as exc:
        raise ValueError("Invalid script JSON.") from exc
    if not isinstance(value, dict) or not isinstance(value.get("path"), str):
        raise ValueError("Enter an absolute script path or JSON with path and args.")
    raw = Path(value["path"]).expanduser()
    if not raw.is_absolute() or raw.is_symlink():
        raise ValueError("Use an absolute, non-symlink script path.")
    path = settings.allowed(raw)
    if not path.is_file() or path.suffix.lower() not in {".py", ".ps1"}:
        raise ValueError("Only existing .py and .ps1 scripts are supported.")
    args = value.get("args", [])
    if not isinstance(args, list) or len(args) > 30 or any(not isinstance(a, str) or len(a)>500 or "\0" in a for a in args):
        raise ValueError("Invalid script argument list.")
    return json.dumps({"path": str(path), "args": args, "sha256": digest(path)}, ensure_ascii=False)


def execute(descriptor, settings, event_path=None):
    value = json.loads(descriptor)
    approved = value["sha256"]
    current = json.loads(prepare(descriptor, settings))
    if current["sha256"] != approved:
        raise ValueError("Script changed. Review and approve it again.")
    path = Path(current["path"])
    if "{file}" in current["args"]:
        if not event_path:
            raise ValueError("This script requires a file event.")
        current["args"] = [str(settings.allowed(Path(event_path))) if arg == "{file}" else arg for arg in current["args"]]
    if path.suffix.lower() == ".py":
        python = shutil.which("python") if getattr(sys, "frozen", False) else sys.executable
        if not python:
            raise ValueError("Python is not on PATH.")
        argv = [python, str(path), *current["args"]]
    else:
        powershell = shutil.which("pwsh") or (shutil.which("powershell") if os.name == "nt" else None)
        if not powershell:
            raise ValueError("PowerShell is not installed.")
        argv = [powershell, "-NoProfile", "-NonInteractive", "-File", str(path), *current["args"]]
    try:
        proc = subprocess.run(argv, cwd=path.parent, shell=False, stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300)
    except subprocess.TimeoutExpired as exc:
        raise ValueError("Script exceeded the five-minute timeout.") from exc
    return {"ok": proc.returncode == 0, "message": f"Script exit code: {proc.returncode}"}

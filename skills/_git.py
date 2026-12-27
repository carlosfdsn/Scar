"""Small read-only Git helper shared by skills (underscore: not a skill)."""
from __future__ import annotations

import subprocess
from pathlib import Path


def git(repo: Path, *args: str) -> str:
    try:
        done = subprocess.run(["git", "-c", "core.quotepath=false", *args], cwd=repo, capture_output=True,
                              encoding="utf-8", errors="replace", timeout=20, shell=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ValueError(f"Git failed: {error}") from error
    if done.returncode:
        raise ValueError(done.stderr.strip() or "Git failed.")
    return done.stdout

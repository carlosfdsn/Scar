"""Scan the active project for secrets that could end up in Git."""
from __future__ import annotations

import re

from app.actions import result
from app.locale import current_language
from . import skill
from ._git import git

PATTERNS = {
    "AWS access key": r"\bAKIA[0-9A-Z]{16}\b",
    "GitHub token": r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{60,})",
    "Google API key": r"\bAIza[0-9A-Za-z_-]{35}",
    "Slack token": r"\bxox[abprs]-[0-9A-Za-z-]{20,}",
    "Private key": r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----",
    "Hardcoded password/secret": r"""(?i)(?:password|passwd|secret|api_?key|token)["']?\s*[:=]\s*["'][^"'\s]{8,}["']""",
}
PLACEHOLDER = re.compile(r"(?i)example|changeme|your[_-]|dummy|placeholder|\$\{|<[^>]+>")
LIMIT = 1_000_000


@skill("leaks")
def leaks(query: str, engine) -> dict:
    pt = current_language() == "pt"
    repo = engine.projects.active_path()
    # Tracked files plus new files that .gitignore would not block.
    names = git(repo, "ls-files", "-z", "--cached", "--others", "--exclude-standard").split("\0")
    findings, scanned, skipped = [], 0, 0
    for name in sorted(filter(None, set(names))):
        path = repo / name
        try:
            if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(repo.resolve()):
                continue
            if path.stat().st_size > LIMIT:
                skipped += 1
                continue
            data = path.read_bytes()
        except OSError:
            skipped += 1
            continue
        if b"\0" in data:
            continue
        scanned += 1
        if path.name == ".env" or (path.name.startswith(".env.") and not path.name.endswith((".example", ".sample"))):
            findings.append(f"{name} · " + (".env fora do .gitignore" if pt else ".env not ignored by Git"))
        for number, line in enumerate(data.decode("utf-8", errors="replace").splitlines(), 1):
            for kind, pattern in PATTERNS.items():
                match = re.search(pattern, line)
                if match and not PLACEHOLDER.search(match[0]):
                    # Never echo the value: replies are saved in conversation history.
                    findings.append(f"{name}:{number} · {kind}")
    summary = (f"{scanned} arquivos verificados, {skipped} ignorados por tamanho ou erro, {len(findings)} alertas."
               if pt else f"{scanned} files scanned, {skipped} skipped (size or error), {len(findings)} findings.")
    note = ("Só os arquivos atuais são verificados, não o histórico do Git." if pt
            else "Only current files are checked, not Git history.")
    return result(summary, items=findings[:50] + [note], state="thinking")

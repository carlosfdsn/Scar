"""Large code files that change often: the usual refactoring candidates."""
from __future__ import annotations

from collections import Counter
from pathlib import Path

from app.actions import result
from app.locale import current_language
from . import skill
from ._git import git

CODE = {".py", ".js", ".jsx", ".ts", ".tsx", ".go", ".rs", ".java", ".kt", ".c", ".h", ".cpp", ".cs",
        ".rb", ".php", ".swift", ".lua", ".css", ".html", ".vue", ".svelte", ".sql", ".sh", ".ps1"}
SKIP = {"vendor", "node_modules", "dist", "build"}


@skill("hotspots")
def hotspots(query: str, engine) -> dict:
    pt = current_language() == "pt"
    text = query.strip() or "180"
    if not (text.isascii() and text.isdigit() and 1 <= int(text) <= 3650):
        raise ValueError("Use /hotspots [dias: 1-3650]." if pt else "Use /hotspots [days: 1-3650].")
    repo = engine.projects.active_path()
    log = git(repo, "log", "--no-merges", "--no-renames", f"--since={int(text)}.days", "--name-only", "--pretty=format:")
    changes = Counter(line for line in log.splitlines() if line)
    files = []
    for name, count in changes.items():
        path = repo / name
        if path.suffix.lower() not in CODE or ".min." in path.name or SKIP & set(Path(name).parts):
            continue
        try:
            if path.is_symlink() or not path.is_file() or path.stat().st_size > 1_000_000:
                continue
            lines = len(path.read_bytes().splitlines())
        except OSError:
            continue
        files.append({"path": name, "changes": count, "lines": lines, "score": count * lines})
    if not files:
        return result("Nenhum código alterado no período." if pt else "No code changed in this period.")
    files.sort(key=lambda item: item["score"], reverse=True)
    message = (f"Ponto mais quente: {files[0]['path']}" if pt else f"Hottest spot: {files[0]['path']}")
    return result(message, panel={"type": "hotspots", "period": int(text), "files": files[:40]}, state="thinking")

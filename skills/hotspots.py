"""Large or frequently changed code files in a project or permitted folder."""
from __future__ import annotations

import os
import time
from collections import Counter
from pathlib import Path

from app.actions import result
from app.locale import current_language
from . import skill
from ._git import git

CODE = {".py", ".js", ".jsx", ".ts", ".tsx", ".go", ".rs", ".java", ".kt", ".c", ".h", ".cpp", ".cs", ".rb", ".php", ".swift", ".lua", ".css", ".html", ".vue", ".svelte", ".sql", ".sh", ".ps1"}
SKIP = {"vendor", "node_modules", "dist", "build", ".git", ".venv", "__pycache__"}


@skill("hotspots")
def hotspots(query: str, engine) -> dict:
    pt = current_language() == "pt"
    text = query.strip()
    days = 180
    folder_arg = ""
    if "|" in text:
        folder_arg, _, period = text.partition("|")
        period = period.strip()
        if not period.isascii() or not period.isdigit() or not 1 <= int(period) <= 3650:
            raise ValueError("Use /hotspots <pasta> | <dias: 1-3650>.")
        days = int(period)
    elif text.isascii() and text.isdigit():
        days = int(text)
    else:
        folder_arg = text
    if not 1 <= days <= 3650:
        raise ValueError("Use /hotspots [dias: 1-3650].")
    if folder_arg:
        aliases = {name.casefold(): value for name, value in engine.settings.data["directories"].items() if name in {"downloads", "documents", "desktop"}}
        folder = Path(aliases.get(folder_arg.casefold(), folder_arg)).expanduser().resolve()
        try:
            active = engine.projects.active_path().resolve()
        except ValueError:
            active = None
        if not (active and (folder == active or active in folder.parents)):
            engine.settings.allowed(folder)
        if not folder.is_dir():
            raise ValueError("A pasta não existe.")
    else:
        try:
            folder = engine.projects.active_path()
        except ValueError:
            return result("Qual pasta devo analisar? Escolha um atalho ou informe um caminho completo com /hotspots <pasta>.",
                          options=["Documents", "Downloads", "Desktop"], item_style="hotspot_folders")
    changes = Counter()
    git_available = False
    try:
        log = git(folder, "log", "--no-merges", "--no-renames", f"--since={days}.days", "--name-only", "--pretty=format:")
        changes = Counter(line for line in log.splitlines() if line)
        git_available = True
    except (ValueError, OSError):
        pass
    files = []
    cutoff = time.time() - days * 86400
    seen = 0
    for directory, folders, names in os.walk(folder, followlinks=False):
        folders[:] = [name for name in folders if name not in SKIP and not (Path(directory) / name).is_symlink()]
        for filename in names:
            seen += 1
            if seen > 25_000:
                break
            path = Path(directory) / filename
            try:
                name = path.relative_to(folder)
                if path.suffix.lower() not in CODE or ".min." in path.name:
                    continue
                if path.is_symlink() or not path.is_file() or path.stat().st_size > 1_000_000:
                    continue
                if not git_available and path.stat().st_mtime < cutoff:
                    continue
                count = changes.get(name.as_posix(), 0) if git_available else 1
                if not count:
                    continue
                lines = len(path.read_bytes().splitlines())
                files.append({"path": name.as_posix(), "changes": count, "lines": lines, "score": count * lines})
            except (OSError, ValueError):
                continue
        if seen > 25_000:
            break
    if not files:
        return result("Nenhum código alterado no período." if pt else "No code changed in this period.")
    files.sort(key=lambda item: item["score"], reverse=True)
    message = (f"Ponto mais quente: {files[0]['path']}" if pt else f"Hottest spot: {files[0]['path']}")
    return result(message, panel={"type": "hotspots", "period": days, "files": files[:40]}, state="thinking")

"""Bounded project inventory, scoped retrieval and explicit reference resolution."""
import math
import os
import re
import unicodedata
from pathlib import Path

IGNORED = {"node_modules", ".git", ".venv", "venv", "__pycache__", "dist", "build", "coverage", ".cache", ".lutic", ".work"}
TEXT_EXT = {".py", ".go", ".js", ".ts", ".html", ".css", ".md", ".toml", ".json"}
SECRET = re.compile(r"(^\.env|secret|credential|password|token|private|id_rsa|\.pem$|\.key$)", re.I)


def norm(text):
    return "".join(c for c in unicodedata.normalize("NFD", str(text).lower()) if unicodedata.category(c) != "Mn")


def terms(text):
    return set(re.findall(r"[a-z0-9_]{2,}", norm(text))) - {"de", "da", "do", "em", "um", "uma", "com", "para", "que", "no", "na", "os", "as"}


def safe_path(root, relative):
    root = Path(root).resolve()
    dest = root / relative
    # Reject existing symlinks/junctions even when they point inside the root.
    for part in [dest, *dest.parents]:
        if part == root:
            break
        if part.is_symlink() or (hasattr(part, "is_junction") and part.is_junction()):
            raise ValueError("Links de arquivos não são aceitos pelo Builder.")
    dest = dest.resolve()
    if dest == root or not dest.is_relative_to(root):
        raise ValueError("Caminho fora da pasta autorizada.")
    return dest


def inventory(root, limit=500):
    root = Path(root).resolve()
    found, visited = [], 0
    for directory, dirs, files in os.walk(root, followlinks=False):
        rel = Path(directory).relative_to(root)
        dirs[:] = sorted(d for d in dirs if d not in IGNORED and not d.startswith(".") and not SECRET.search(d)
                         and not (Path(directory) / d).is_symlink()
                         and not (hasattr(Path, "is_junction") and (Path(directory) / d).is_junction()))
        if len(rel.parts) >= 4:
            dirs[:] = []
        for name in sorted(files):
            visited += 1
            if visited > limit:
                return {"files": found, "truncated": True}
            p = Path(directory) / name
            if name.startswith(".") or SECRET.search(name) or p.suffix not in TEXT_EXT or p.is_symlink():
                continue
            if p.stat().st_size > 128_000:
                continue
            text = p.read_text(encoding="utf-8", errors="replace")
            # Store only paths/symbols, never full source in personal memory.
            symbols = re.findall(r"(?:def |class |func |function |export (?:const|class|function) )([\w]+)", text)[:40]
            found.append({"path": str(p.relative_to(root)), "symbols": symbols, "language": p.suffix})
    return {"files": found, "truncated": False}


def retrieve(query, documents, recent=(), edges=(), limit=8):
    q = terms(query)
    context = terms(" ".join(recent))
    scores = {}
    for d in documents:
        words = terms(d.get("text", d.get("name", "")))
        overlap = len(q & words) / math.sqrt(max(1, len(q) * len(words)))
        scores[d["id"]] = overlap + (0.12 * len(context & words) / max(1, len(words)) if overlap else 0)
    for edge in edges:
        a, b = edge["from"], edge["to"]
        if a in scores and b in scores and scores[a] > 0:
            scores[b] += min(0.15, scores[a] * 0.15)
    return [{**d, "score": round(scores[d["id"]], 4)} for d in sorted(documents, key=lambda d: scores[d["id"]], reverse=True)
            if scores[d["id"]] > 0][:limit]

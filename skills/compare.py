"""Compare two topics using separately sourced web research."""
from __future__ import annotations

import re

from app.locale import current_language
from . import skill
from .web import web


@skill("compare")
def compare(query: str, engine) -> dict:
    left, separator, right = query.partition("|")
    left, right = left.strip(), right.strip()
    if not separator or not left or not right or len(left) > 150 or len(right) > 150:
        raise ValueError("Use /compare <tema A> | <tema B>.")
    first = web(left, engine)
    second = web(right, engine)
    if not first.get("ok") or not second.get("ok"):
        missing = left if not first.get("ok") else right
        return {"ok": False, "message": ("Não consegui verificar fontes para " if current_language() == "pt" else "Could not verify sources for ") + missing + ".", "state": "idle"}
    offset = len(first.get("sources", []))
    second_message = re.sub(r"\[(\d+)\]", lambda match: f"[{int(match[1]) + offset}]", second["message"])
    sources = list(first.get("sources", []))
    for index, source in enumerate(second.get("sources", []), offset + 1):
        sources.append({**source, "label": f"[{index}] " + source["label"].split("] ", 1)[-1]})
    return {"ok": True, "message": f"{left}\n{first['message']}\n\n{right}\n{second_message}",
            "sources": sources, "state": "thinking"}

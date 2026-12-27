"""Deterministic, request-scoped conversation and research policy."""
from __future__ import annotations

import re
import unicodedata
from contextvars import ContextVar
from datetime import date

from .locale import current_language

mode_setting = ContextVar("scar_fn_mode", default="auto")
conversation_context = ContextVar("scar_conversation_context", default=())

WEEKDAYS = ("segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo")
MONTHS = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro")


def fold(value: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", value.casefold()) if not unicodedata.combining(c))


def selected_mode(query: str) -> str:
    chosen = mode_setting.get()
    if chosen != "auto":
        return chosen
    q = fold(query).strip(" ?!.")
    if re.fullmatch(r"(oi|ola|bom dia|boa tarde|boa noite|tudo bem|como vai|obrigad[oa]|valeu|help|ajuda|skills|/skills|/todo)(\W.*)?", q):
        return "low"
    if len(q.split()) > 12 or re.search(r"\b(compare|explique|passo a passo|como fazer|por que|programar|tutorial)\b", q):
        return "high"
    return "medium"


def calendar_answer(query: str) -> dict | None:
    q = fold(query).strip()
    today = date.today()
    target = None
    if re.search(r"\b(que|qual) dia (e )?hoje\b|\bdata de hoje\b|\bhoje e que dia\b", q):
        target = today
    else:
        match = re.search(r"\b(\d{1,2})\s+de\s+([a-z]+)\s+de\s+(\d{4})\b", q)
        if match and re.search(r"\b(que dia|dia da semana|quando|quantos dias)\b", q):
            month = next((i + 1 for i, name in enumerate(MONTHS) if fold(name) == match[2]), None)
            if month:
                try:
                    target = date(int(match[3]), month, int(match[1]))
                except ValueError:
                    return {"ok": False, "message": "Essa data não existe no calendário.", "state": "idle"}
    if target is None:
        return None
    message = f"{target.day} de {MONTHS[target.month - 1]} de {target.year} é {WEEKDAYS[target.weekday()]}"
    if target == today:
        message = "Hoje, " + message + "."
    else:
        delta = (target - today).days
        message += f". Faltam {delta} dias." if delta > 0 else (f". Foi há {-delta} dias." if delta < 0 else ". É hoje.")
    return {"ok": True, "message": message, "state": "thinking", "mode": selected_mode(query)}


def natural_answer(query: str, engine) -> dict | None:
    calendar = calendar_answer(query)
    if calendar:
        return calendar
    q = fold(query).strip(" ?!.")
    greetings = {
        "oi": "Olá! Como posso ajudar?", "ola": "Olá! Como posso ajudar?",
        "bom dia": "Bom dia! Como posso ajudar?", "boa tarde": "Boa tarde! Como posso ajudar?",
        "boa noite": "Boa noite! Como posso ajudar?", "tudo bem": "Tudo bem! Em que posso ajudar?",
        "como vai": "Tudo bem! Em que posso ajudar?", "obrigado": "Por nada!", "obrigada": "Por nada!",
        "valeu": "Por nada!",
    }
    if q in greetings:
        return {"ok": True, "message": greetings[q], "state": "idle", "mode": selected_mode(query)}
    if not ("?" in query or re.match(r"^(o que|quem|qual|quais|como|por que|porque|explique|me ensine|mostre|quando)\b", q)):
        return None
    from skills.web import web
    research_query = query
    if len(q.split()) <= 5 and re.match(r"^(e |como |por que|e sobre|e para que)", q):
        for previous in reversed(conversation_context.get()):
            if previous.get("role") == "user" and not str(previous.get("content", "")).startswith("/"):
                from skills.web import subject_of
                subject = subject_of(str(previous["content"]))
                if subject and subject != previous["content"]:
                    research_query = f"{query.rstrip(' ?')} {subject}?"
                break
    mode = selected_mode(query)
    memory = getattr(engine, "memory", None)
    if memory:
        project_id = getattr(getattr(engine, "projects", None), "active_id", None) or ""
        exact = memory.cached_web(research_query, current_language(), project_id=project_id)
        if exact:
            exact["mode"] = mode
            return exact
        from .memory import terms
        wanted = set(terms(research_query))
        matches = memory.search(research_query, limit=3, project_id=project_id)
        for item in matches:
            found = set(terms(item["title"]))
            if item["kind"] in {"web", "learned"} and item.get("key", "").startswith("v4:") and wanted and len(wanted & found) >= max(1, int(len(wanted) * .7 + .5)):
                return {"ok": True, "message": item["content"], "sources": item["sources"], "state": "thinking", "mode": mode, "cached": True}
    if mode == "low":
        return {"ok": True, "message": "Não encontrei essa resposta na memória local. Use FN Médio ou FN Alto para pesquisar na web.", "state": "idle", "mode": mode}
    result = web(research_query, engine)
    result["mode"] = mode
    return result

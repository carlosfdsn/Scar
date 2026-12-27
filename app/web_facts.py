"""Small deterministic factual extractors for sourced web results."""
from __future__ import annotations

import re
import unicodedata
from datetime import date

MONTHS = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro")
EN_MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")


def fold(value: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", value.casefold()) if not unicodedata.combining(c))


def age_answer(question: str, subject: str, sources: list[dict]) -> dict | None:
    if not re.search(r"\b(quantos anos|qual (e )?a idade|idade de|how old)\b", fold(question)):
        return None
    for source in sources:
        body = source.get("snippet", "")
        if not set(fold(subject).split()) <= set(fold(source.get("title", "") + " " + body).split()):
            continue
        candidates = []
        for match in re.finditer(r"\b(\d{1,2})\s+(?:de\s+)?([a-zçãé]+)\s+(?:de\s+)?(\d{4})\b", fold(body)):
            before = fold(body[max(0, match.start() - 90):match.start()])
            if not (re.search(r"nasc|birth|born|data de nascimento", before) or fold(subject.split()[-1]) in before):
                continue
            month = next((i + 1 for i, name in enumerate(MONTHS + EN_MONTHS) if fold(name) == match[2]), None)
            if month:
                candidates.append((int(match[3]), (month - 1) % 12 + 1, int(match[1])))
        for match in re.finditer(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b", body):
            before = fold(body[max(0, match.start() - 90):match.start()])
            if not (re.search(r"nasc|birth|born|data de nascimento", before) or fold(subject.split()[-1]) in before):
                continue
            candidates.append((int(match[3]), int(match[2]), int(match[1])))
        for year, month, day in candidates:
            try:
                born = date(year, month, day)
            except ValueError:
                continue
            if not 1850 <= year <= date.today().year:
                continue
            today = date.today()
            age = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
            return {"ok": True, "message": f"{subject} tem {age} anos em {today.day:02d}/{today.month:02d}/{today.year} (nascimento: {day:02d}/{month:02d}/{year}). [1]", "sources": [{"label": f"[1] {source['domain']}", "title": source["title"], "url": source["url"]}], "state": "thinking"}
    return None


def parent_answer(question: str, subject: str, evidence: list[tuple[str, dict]]) -> dict | None:
    if not re.search(r"\b(?:filho de quem|quem (?:são|sao|eram) os pais|who are .* parents)\b", fold(question)):
        return None
    for sentence, source in evidence:
        if sentence.rstrip().endswith(("...", "…")):
            continue
        match = re.search(r"\b" + re.escape(subject) + r"\b(?:\s*,)?\s+(?:(?:é|foi|era|is|was)\s+)?(?:o\s+)?(?:filho|son|daughter)\s+(?:de|of)\s+([^.;:]{5,180})", sentence, re.I)
        if not match:
            continue
        parents = match[1].strip(" ,()")
        if len(parents.split()) < 2:
            continue
        return {"ok": True, "message": f"{subject} é filho de {parents}. [1]",
                "sources": [{"label": f"[1] {source['domain']}", "title": source["title"], "url": source["url"]}],
                "state": "thinking"}
    return {"ok": False, "message": f"Não encontrei uma fonte clara que informe os pais de {subject}.", "state": "idle"}

"""Source-grounded, deterministic web lookup without an LLM."""
from __future__ import annotations

import html
import re
import unicodedata
from html.parser import HTMLParser
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from ddgs import DDGS
from deep_translator import GoogleTranslator, MyMemoryTranslator
from langdetect import detect, DetectorFactory
from app.locale import current_language

DetectorFactory.seed = 0
from . import skill

STOP = {"o", "a", "os", "as", "de", "da", "do", "em", "na", "no", "um", "uma", "com", "que", "é", "qual", "the", "what", "is", "in", "and"}


def clean(value: str, limit: int = 320) -> str:
    value = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", value or ""))).strip()
    value = re.sub(r"^(?:[A-Z][a-z]{2} \d{1,2}, \d{4}|\d+ (?:days?|weeks?|months?) ago)\s*[·-]\s*", "", value)
    return value[:limit].rsplit(" ", 1)[0].rstrip(" ,;:") + "…" if len(value) > limit else value


def fold(value: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", value.lower()) if not unicodedata.combining(c))


def words(value: str) -> set[str]:
    return {word for word in re.findall(r"[a-z0-9]+", fold(value)) if len(word) > 2 and word not in STOP}


class Paragraphs(HTMLParser):
    def __init__(self):
        super().__init__()
        self.depth = 0
        self.parts = []
        self.current = []
    def handle_starttag(self, tag, attrs):
        if tag == "p":
            self.depth += 1
            if self.depth == 1: self.current = []
    def handle_endtag(self, tag):
        if tag == "p" and self.depth:
            self.depth -= 1
            if not self.depth:
                paragraph = clean(" ".join(self.current), 700)
                if 45 <= len(paragraph) <= 700: self.parts.append(paragraph)
    def handle_data(self, data):
        if self.depth: self.current.append(data)


def page_paragraphs(url: str) -> list[str]:
    try:
        request = Request(url, headers={"User-Agent": "Mozilla/5.0 Cater/1.0"})
        with urlopen(request, timeout=7) as response:
            if "text/html" not in response.headers.get("Content-Type", ""): return []
            raw = response.read(450_000)
            charset = response.headers.get_content_charset() or "utf-8"
        parser = Paragraphs()
        parser.feed(raw.decode(charset, errors="replace"))
        return parser.parts[:80]
    except Exception:
        return []


def score(text: str, query: str) -> int:
    terms = words(query)
    found = words(text)
    score = len(terms & found) * 3
    if re.search(r"\b(?:é|são|is|are)\s+(?:uma?|an?|the)\b", text, re.I): score += 4
    if re.match(r"^(seja|sejam|bem-vindo|clique|inscreva)", text, re.I): score -= 8
    if "�" in text: score -= 5
    return score


def relevant(text: str, query: str) -> bool:
    normalized = fold(text)
    q = fold(query)
    if "boa vista" in q and "boa vista" not in normalized: return False
    if "recife" in q and "recife" not in normalized: return False
    if "acident" in q and "acident" not in normalized: return False
    if "mort" in q and not any(term in normalized for term in ("mort", "morre", "obito", "fatal")): return False
    terms = words(query)
    return not terms or len(terms & words(text)) >= min(2, len(terms))


@skill("web")
def web(query: str, engine) -> dict:
    if not query.strip(): raise ValueError("Use /web <pergunta>.")
    if len(query) > 300: raise ValueError("Pergunta muito longa.")
    if "boa vista" in fold(query) and not any(place in fold(query) for place in ("recife", "roraima", "rr", "pernambuco")):
        return {"ok": True, "message": "Você se refere à Boa Vista em Recife (PE) ou à cidade de Boa Vista (RR)? Inclua a cidade e, se possível, a data para evitar notícias de outro local.", "state": "thinking"}
    memory = getattr(engine, "memory", None)
    if memory:
        cached = memory.cached_web(query, current_language())
        if cached:
            return cached
    terms = [query, re.sub(r"^(o que [ée]|what is|quem [ée]|who is)\s+", "", query, flags=re.I).strip(" ?")]
    hits = []
    for term in dict.fromkeys(terms):
        try:
            search = DDGS(timeout=12)
            results = list(search.text(term, region="br-pt" if current_language() == "pt" else "us-en", max_results=10))
            hits = [hit for hit in results if urlparse(hit.get("href") or hit.get("url") or "").scheme in {"https", "http"}]
            if hits: break
        except Exception:
            continue
    if not hits:
        return {"ok": False, "message": "A busca não retornou fontes verificáveis agora. Tente novamente ou use termos mais específicos.", "state": "idle"}
    candidates = []
    seen = set()
    for hit in hits:
        url = hit.get("href") or hit.get("url") or ""
        parsed = urlparse(url)
        domain = (parsed.hostname or "").removeprefix("www.")
        if not domain or domain in seen: continue
        seen.add(domain)
        title = clean(hit.get("title", ""), 100)
        snippet = clean(hit.get("body", ""), 350)
        if not relevant(title + " " + snippet, query): continue
        candidates.append((url, domain, title, snippet))
        if len(candidates) >= 5: break
    if not candidates:
        return {"ok": False, "message": "Não encontrei fonte que confirme todos os detalhes da pergunta. Tente informar data, cidade ou bairro.", "state": "idle"}
    ranked = []
    for url, domain, title, snippet in candidates[:3]:
        passages = [p for p in page_paragraphs(url) if relevant(p, query)]
        text = max(passages, key=lambda p: score(p, query)) if passages else snippet
        language_bonus = 6 if current_language() == "pt" and re.search(r"\b(é|uma|para|linguagem|programação|funciona)\b", text, re.I) else 0
        ranked.append((score(text, query) + language_bonus, text, url, domain, title))
    ranked.sort(reverse=True)
    best = ranked[0]
    answer = re.sub(r"\s*\[\s*\d+\s*\]", "", best[1])
    sentences = re.split(r"(?<=[.!?])\s+", answer)
    answer = clean(" ".join(sentences[:2]), 360)
    if not answer or score(answer, query) < 3:
        return {"ok": False, "message": "Encontrei páginas relacionadas, mas nenhum trecho confiável que responda diretamente. Abra as fontes para conferir.", "sources": [{"label": f"[{i+1}] {domain}", "title": title, "url": url} for i, (url, domain, title, _) in enumerate(candidates[:4])], "state": "thinking"}
    if current_language() == "pt":
        try:
            detected = detect(answer)
        except Exception:
            detected = "unknown"
        if detected != "pt":
            translated = None
            providers = ([lambda: MyMemoryTranslator(source="en-GB", target="pt-BR").translate(answer)] if detected == "en" else [])
            providers.append(lambda: GoogleTranslator(source="auto", target="pt").translate(answer))
            for provider in providers:
                try:
                    translated = provider()
                    if translated and translated.strip(): break
                except Exception:
                    continue
            if translated and translated.strip():
                answer = translated.strip()
            else:
                return {"ok": False, "message": "Encontrei fontes em outro idioma, mas a tradução está indisponível agora. Abra as fontes ou tente novamente.", "sources": [{"label": f"[{i+1}] {domain}", "title": title, "url": url} for i, (url, domain, title, _) in enumerate(candidates[:4])], "state": "thinking"}
    ordered = [next(c for c in candidates if c[0] == best[2])] + [c for c in candidates if c[0] != best[2]]
    sources = [{"label": f"[{i+1}] {domain}", "title": title, "url": url} for i, (url, domain, title, _) in enumerate(ordered[:4])]
    response = {"ok": True, "message": answer, "sources": sources, "state": "thinking"}
    if memory:
        memory.save_web(query, current_language(), response)
    return response

"""Source-grounded, deterministic web lookup without an LLM."""
from __future__ import annotations

import html
import re
import unicodedata
from html.parser import HTMLParser
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from app.locale import current_language
from app.progress import report

from . import skill

# Keep optional network and language packages out of the idle process.
# These entry points also allow tests to replace the external providers.
def DDGS(*args, **kwargs):
    from ddgs import DDGS as provider
    return provider(*args, **kwargs)


def GoogleTranslator(*args, **kwargs):
    from deep_translator import GoogleTranslator as provider
    return provider(*args, **kwargs)


def MyMemoryTranslator(*args, **kwargs):
    from deep_translator import MyMemoryTranslator as provider
    return provider(*args, **kwargs)


def detect(text):
    from langdetect import detect as provider, DetectorFactory
    DetectorFactory.seed = 0
    return provider(text)


STOP = {"o", "a", "os", "as", "de", "da", "do", "em", "na", "no", "um", "uma", "com", "que", "é", "qual", "the", "what", "is", "in", "and"}
TOPICS = {
    "golang": ("Go programming language", "go.dev"),
    "rx7600": ("AMD Radeon RX 7600", "amd.com"),
    "rx 7600": ("AMD Radeon RX 7600", "amd.com"),
    "python": ("Python programming language", "python.org"),
    "sqlite": ("SQLite database", "sqlite.org"),
    "fastapi": ("FastAPI Python framework", "fastapi.tiangolo.com"),
}
BLOCKED_DOMAINS = {"grokipedia.com"}
BOILERPLATE = re.compile(r"\b(?:github repository|canonical git|clone the repository|sign up|subscribe|click here|cookies?|privacy policy|termos de uso|inscreva-se|clique aqui)\b", re.I)
DEFINITION_KIND = re.compile(r"\b(?:linguagem|framework|biblioteca|plataforma|sistema|banco de dados|placa de vídeo|processador|gpu|conceito|símbolo|criatura|serviço|rede social|language|database|platform|graphics card|framework|library|symbol|service)\b", re.I)
FEATURE_DETAIL = re.compile(r"(?:documenta[çc][ãa]o|documentation|valida[çc][ãa]o|validation|autom[aá]tic|automatic|openapi|depend[eê]nc|dependency|desempenho|performance|seguran[çc]a|security|tipagem|type hints|integra[çc][ãa]o|integration|features?|recursos|caracter[ií]sticas)", re.I)
MECHANISM = re.compile(r"\b(?:funciona|opera|armazena|processa|lê|grava|executa|works?|stores?|runs?|processes?|reads?|writes?)\b", re.I)
USES = re.compile(r"\b(?:serve|usad[oa]|utilizad[oa]|aplicad[oa]|permite|empregado|used|useful|enables|allows|applications?)\b", re.I)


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
        request = Request(url, headers={"User-Agent": "Mozilla/5.0 Scar/1.0"})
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


def entity_matches(text: str, subject: str) -> bool:
    compact = re.sub(r"\s+", "", fold(subject))
    if compact == "golang":
        return bool(re.search(r"\b(?:golang|go programming language|go language)\b", fold(text)) or re.search(r"\bGo\b", text))
    if compact == "rx7600":
        return bool(re.search(r"\brx\s*7600\b", fold(text)))
    terms = words(subject)
    return bool(terms & words(text)) if terms else bool(re.search(r"\b" + re.escape(fold(subject)) + r"\b", fold(text)))


def relevant(text: str, query: str, subject: str | None = None) -> bool:
    normalized = fold(text)
    q = fold(query)
    if "boa vista" in q and "boa vista" not in normalized: return False
    if "recife" in q and "recife" not in normalized: return False
    if "acident" in q and "acident" not in normalized: return False
    if "mort" in q and not any(term in normalized for term in ("mort", "morre", "obito", "fatal")): return False
    return entity_matches(text, subject or query)


def subject_of(query: str) -> str:
    subject = re.sub(r"^(?:o que [ée]|what is|quem [ée]|who is|como funciona|how does|para que serve|what does)\s+", "", query.strip(), flags=re.I)
    subject = re.split(r"\s+(?:e quais|e como|e para que|and what|and how|and which)\b", subject, maxsplit=1, flags=re.I)[0]
    return subject.strip(" ?.!()") or query.strip(" ?.!()")


def topic_hint(subject: str) -> tuple[str, str | None]:
    key = fold(subject).strip()
    if key in TOPICS:
        return TOPICS[key]
    compact = re.sub(r"\s+", "", key)
    if compact in TOPICS:
        return TOPICS[compact]
    return subject, None


def facets_of(query: str) -> list[str]:
    q = fold(query)
    facets = []
    if re.search(r"^(o que e|what is|quem e|who is|defina|define)\b", q) or len(words(query)) <= 2:
        facets.append("definition")
    if re.search(r"(?:recurso|caracteristica|funcionalidade|feature|capabilit)", q):
        facets.append("features")
    if re.search(r"(?:como funciona|how (?:does|it) work|funcionamento)", q):
        facets.append("mechanism")
    if re.search(r"(?:para que serve|uso|utiliza|used for|what does)", q):
        facets.append("uses")
    return facets or ["overview"]


def search_plan(query: str, subject: str, canonical: str, official: str | None, facets: list[str]) -> list[str]:
    searches = [query]
    if fold(canonical) != fold(query):
        searches.append(canonical)
    if official:
        searches.append(f"{subject} {'what is' if 'definition' in facets else 'overview'} site:{official}")
        if "features" in facets:
            searches.append(f"{subject} features documentation validation site:{official}")
    elif "definition" in facets:
        searches.append(f"{subject} {'definição' if current_language() == 'pt' else 'definition'}")
    return list(dict.fromkeys(searches))[:4]


def source_weight(domain: str, official: str | None) -> int:
    domain = domain.casefold()
    if any(domain == blocked or domain.endswith("." + blocked) for blocked in BLOCKED_DOMAINS):
        return -100
    points = 0
    if official and (domain == official or domain.endswith("." + official)):
        points += 16
    if domain.endswith((".gov", ".edu", ".ac.uk")):
        points += 7
    if domain.startswith(("docs.", "developer.")):
        points += 4
    if "wikipedia.org" in domain:
        points += 1
    if domain.startswith("staging.") or domain.endswith("github.io"):
        points -= 5
    if domain == "github.com" or domain.endswith(".github.com"):
        points -= 4
    return points


def sentence_candidates(text: str) -> list[str]:
    text = re.sub(r"(?m)^\s*#{1,6}\s*", "", text)
    text = re.sub(r"\[\s*\d+\s*\]", "", text)
    sentences = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [clean(sentence, 360) for sentence in sentences if 38 <= len(sentence.strip()) <= 500]


def is_definition(sentence: str, subject: str) -> bool:
    if not DEFINITION_KIND.search(sentence):
        return False
    compact = re.sub(r"\s+", "", fold(subject))
    if compact == "rx7600":
        return bool(re.search(r"\b(?:placa de v[ií]deo|graphics card|gpu)\b.{0,90}\bRX\s*7600\b", sentence, re.I))
    entity = r"\b(?:Go|Golang)\b" if compact == "golang" else r"\b" + re.escape(subject.strip()) + r"\b"
    return bool(re.search(entity + r".{0,55}\b(?:[ée]|is|are|s[ãa]o|means|consiste)\b.{0,85}\b(?:linguagem|language|framework|biblioteca|library|plataforma|platform|sistema|system|banco de dados|database|placa de v[ií]deo|graphics card|gpu|conceito|concept|s[ií]mbolo|symbol|criatura|creature|servi[çc]o|service|rede social)\b", sentence, re.I))


def sentence_score(sentence: str, subject: str, facet: str, domain: str, official: str | None) -> int:
    if BOILERPLATE.search(sentence) or "�" in sentence or sentence.rstrip().endswith(":"):
        return -100
    if not entity_matches(sentence, subject):
        return -100
    subject_terms = words(subject)
    found = words(sentence)
    points = len(subject_terms & found) * 5 + source_weight(domain, official)
    if facet == "definition":
        if not is_definition(sentence, subject):
            return -100
        points += 10
        if re.search(r"\b(?:repositório|repository|mirror|espelho|tutorial|guia|guide)\b", sentence, re.I):
            points -= 18
    elif facet == "features":
        if not FEATURE_DETAIL.search(sentence): return -100
        points += 8
    elif facet == "mechanism":
        if not MECHANISM.search(sentence): return -100
        points += 8
    elif facet == "uses":
        if not USES.search(sentence): return -100
        points += 8
    return points


@skill("web")
def web(query: str, engine) -> dict:
    if not query.strip():
        raise ValueError("Use /web <pergunta>.")
    if len(query) > 300:
        raise ValueError("Pergunta muito longa.")
    if "boa vista" in fold(query) and not any(place in fold(query) for place in ("recife", "roraima", "rr", "pernambuco")) and not re.search(r"\bpe\b", fold(query)):
        return {"ok": True, "message": "Você se refere à Boa Vista em Recife (PE) ou à cidade de Boa Vista (RR)? Inclua a cidade e, se possível, a data para evitar notícias de outro local.", "state": "thinking"}

    memory = getattr(engine, "memory", None)
    project_id = getattr(getattr(engine,"projects",None),"active_id",None) or ""
    if memory:
        report("memory")
        cached = memory.cached_web(query, current_language(), project_id=project_id)
        if cached:
            return cached

    effective_query = query
    if "boa vista" in fold(query) and re.search(r"\bpe\b", fold(query)) and "recife" not in fold(query):
        effective_query += " Recife Pernambuco"
    subject = subject_of(query)
    canonical, official = topic_hint(subject)
    facets = facets_of(query)
    searches = search_plan(effective_query, subject, canonical, official, facets)

    hits = []
    seen_urls = set()
    for backend in ("bing,brave,google,duckduckgo", "mojeek,yahoo,yandex,wikipedia"):
        for term in searches:
            report("web_search", term[:80])
            try:
                results = DDGS(timeout=9).text(term, region="br-pt" if current_language() == "pt" else "us-en",
                                               max_results=10, backend=backend)
            except Exception:
                continue
            for hit in results:
                url = hit.get("href") or hit.get("url") or ""
                parsed = urlparse(url)
                if parsed.scheme in {"https", "http"} and parsed.hostname and url not in seen_urls:
                    seen_urls.add(url)
                    hits.append(hit)
            if len(hits) >= 50:
                break
        if len(hits) >= 3:
            break
    if not hits:
        return {"ok": False, "message": "A busca não retornou fontes verificáveis agora. Tente novamente mais tarde.", "state": "idle"}

    candidates = []
    for hit in hits:
        url = hit.get("href") or hit.get("url") or ""
        domain = (urlparse(url).hostname or "").removeprefix("www.")
        if source_weight(domain, official) <= -100:
            continue
        title = clean(hit.get("title", ""), 120)
        snippet = clean(hit.get("body", ""), 420)
        if not relevant(title + " " + snippet, effective_query, subject):
            continue
        title_bonus = 6 if "features" in facets and re.search(r"features?|recursos|caracter[ií]sticas", title, re.I) else 0
        candidates.append({"url": url, "domain": domain, "title": title, "snippet": snippet,
                           "rank": source_weight(domain, official) + score(title + " " + snippet, subject) + title_bonus})
    candidates.sort(key=lambda item: item["rank"], reverse=True)
    distinct_domains = []
    domain_counts = {}
    for item in candidates:
        allowed_pages = 3 if official and (item["domain"] == official or item["domain"].endswith("." + official)) else 1
        if domain_counts.get(item["domain"], 0) < allowed_pages:
            distinct_domains.append(item)
            domain_counts[item["domain"]] = domain_counts.get(item["domain"], 0) + 1
        if len(distinct_domains) >= 10:
            break
    if not distinct_domains:
        return {"ok": False, "message": "Não encontrei fontes que confirmem os detalhes da pergunta. Tente informar termos mais específicos.", "state": "idle"}

    evidence = []
    for source in distinct_domains[:8]:
        report("reading_source", source["domain"])
        passages = page_paragraphs(source["url"])[:30]
        texts = passages + ([source["snippet"]] if source["snippet"] else [])
        seen_sentences = set()
        for paragraph in texts:
            for sentence in sentence_candidates(paragraph):
                normalized = fold(sentence)
                if normalized in seen_sentences or not relevant(sentence, effective_query, subject):
                    continue
                seen_sentences.add(normalized)
                evidence.append((sentence, source))

    def choose(facet: str, chosen: list[tuple[str, dict, str]], different_source: bool = False):
        ranked = sorted(evidence, key=lambda pair: sentence_score(pair[0], subject, facet, pair[1]["domain"], official), reverse=True)
        for sentence, source in ranked:
            value = sentence_score(sentence, subject, facet, source["domain"], official)
            if value < 8:
                break
            if different_source and any(previous[1]["domain"] == source["domain"] for previous in chosen):
                continue
            signature = words(sentence)
            if any(len(signature & words(previous[0])) / max(len(signature | words(previous[0])), 1) > .55 for previous in chosen):
                continue
            return sentence, source, facet
        return None

    chosen = []
    missing = []
    for facet in facets:
        claim = choose(facet, chosen)
        if claim:
            chosen.append(claim)
        else:
            missing.append(facet)
    if "features" in facets and any(item[2] == "features" for item in chosen):
        claim = choose("features", chosen)
        if claim and source_weight(claim[1]["domain"], official) >= 4:
            chosen.append(claim)
    if facets == ["definition"] and chosen:
        for extra in ("uses", "features", "mechanism"):
            claim = choose(extra, chosen)
            if claim and source_weight(claim[1]["domain"], official) >= 4:
                chosen.append(claim)
                break
    if not chosen:
        available = [{"label": f"[{index}] {item['domain']}", "title": item["title"], "url": item["url"]}
                     for index, item in enumerate(distinct_domains[:5], 1)]
        message = "Encontrei páginas relacionadas, mas nenhum trecho respondeu à pergunta com clareza. Confira as fontes ou reformule a busca."
        return {"ok": False, "message": message, "sources": available, "state": "thinking"}

    labels = {
        "pt": {"definition": "Definição", "features": "Recursos", "mechanism": "Como funciona", "uses": "Para que serve", "overview": "Resposta"},
        "en": {"definition": "Definition", "features": "Features", "mechanism": "How it works", "uses": "Uses", "overview": "Answer"},
    }
    parts, sources = [], []
    for excerpt, source, facet in chosen:
        try:
            detected = detect(excerpt)
        except Exception:
            detected = "unknown"
        if detected != current_language():
            report("translating", source["domain"])
            translated = None
            providers = ([lambda: MyMemoryTranslator(source="en-GB", target="pt-BR").translate(excerpt)]
                         if current_language() == "pt" and detected == "en" else [])
            providers.append(lambda: GoogleTranslator(source="auto", target=current_language()).translate(excerpt))
            for provider in providers:
                try:
                    translated = provider()
                    if translated and translated.strip():
                        break
                except Exception:
                    continue
            if not translated or not translated.strip():
                missing.append(facet)
                continue
            excerpt = translated.strip()
        index = len(parts) + 1
        prefix = labels[current_language()][facet] + ": " if len(facets) > 1 else ""
        parts.append(f"{prefix}{excerpt} [{index}]")
        sources.append({"label": f"[{index}] {source['domain']}", "title": source["title"], "url": source["url"]})
    if not parts:
        return {"ok": False, "message": "Encontrei fontes, mas não consegui traduzir os trechos necessários.", "state": "idle"}
    if missing:
        unique = list(dict.fromkeys(missing))
        names = ", ".join(labels[current_language()][facet].lower() for facet in unique)
        parts.append(("Não encontrei fonte suficiente para: " if current_language() == "pt" else "I could not verify: ") + names + ".")
    response = {"ok": True, "message": "\n\n".join(parts), "sources": sources, "state": "thinking"}
    if memory:
        report("saving_memory")
        memory.save_web(query, current_language(), response, project_id=project_id)
    return response

"""Bounded, official-document collection. Contents never become commands."""
import hashlib
import re
import time
import urllib.request
from html.parser import HTMLParser
from urllib.parse import urlsplit, urlunsplit

OFFICIAL = {"go.dev", "pkg.go.dev", "docs.python.org", "developer.mozilla.org"}


class Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts, self.hidden = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.hidden += 1

    def handle_endtag(self, tag):
        if tag in {"script", "style"}:
            self.hidden = max(0, self.hidden - 1)

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("Redirecionamento não seguido; informe a URL oficial final.")


def canonical(url):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname not in OFFICIAL or parsed.username or parsed.password or parsed.port not in (None, 443):
        raise ValueError("Use HTTPS de documentação oficial: " + ', '.join(sorted(OFFICIAL)))
    return urlunsplit(("https", parsed.hostname, parsed.path or "/", parsed.query, ""))


def fetch(url, timeout):
    req = urllib.request.Request(url, headers={"User-Agent": "LUTIC/0.5 documentation-reader"})
    with urllib.request.build_opener(NoRedirect).open(req, timeout=timeout) as response:
        if not any(t in response.headers.get("Content-Type", "") for t in ("text/html", "text/plain")):
            raise ValueError("Fonte não textual.")
        data = response.read(500001)
        if len(data) > 500000:
            raise ValueError("Página excede 500 KB.")
        return data.decode("utf-8", errors="replace")


def collect(urls, version, criteria, budget=10, seconds=20, justification="", loader=fetch):
    budget, seconds = int(budget), float(seconds)
    if not 1 <= budget <= 1000 or not 1 <= seconds <= 45:
        raise ValueError("Orçamento: 1–1000 fontes e 1–45 segundos por rodada.")
    if budget > 10 and not justification.strip():
        raise ValueError("Justifique a necessidade de mais de 10 fontes.")
    if not version or not criteria:
        raise ValueError("Informe versão e termos de cobertura para definir quando parar.")
    if len(urls) > 1000 or len(criteria) > 20:
        raise ValueError("Lista de fontes/critérios excede o limite.")
    queue = list(dict.fromkeys(canonical(u) for u in urls))
    seen, covered, sources, errors = set(), set(), [], []
    start, spent, attempts = time.monotonic(), 0, 0
    stop = "fontes esgotadas"
    for url in queue:
        if attempts >= budget:
            stop = "orçamento de fontes"; break
        remaining = seconds - (time.monotonic() - start)
        if remaining <= 0 or spent >= 3_000_000:
            stop = "orçamento de tempo/bytes"; break
        attempts += 1
        try:
            raw = loader(url, min(8, remaining))
            spent += len(raw.encode())
            parser = Text(); parser.feed(raw)
            text = re.sub(r"\s+", " ", ' '.join(parser.parts)).strip()
            digest = hashlib.sha256(text.encode()).hexdigest()
            if digest in seen:
                continue
            seen.add(digest)
            hits = [c for c in criteria if c.lower() in text.lower()]
            covered.update(hits)
            sources.append({"url": url, "requestedVersion": version, "versionVerified": version.lower() in text.lower(), "digest": digest, "excerpt": text[:1200], "coverage": hits, "trust": "untrusted-data", "conditions": "Consultar licença da fonte antes de copiar exemplos; nenhuma execução/instalação autorizada."})
            if set(criteria) <= covered:
                stop = "cobertura atingida"; break
        except Exception as exc:
            errors.append({"url": url, "error": str(exc)[:300]})
    return {"sources": sources, "errors": errors, "covered": sorted(covered), "criteria": criteria, "budget": budget, "attempts": attempts, "bytes": spent, "elapsed": round(time.monotonic() - start, 3), "stop": stop, "justification": justification, "status": "collected", "executable": False}

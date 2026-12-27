"""Read-only browser automations powered by Playwright."""
from __future__ import annotations

import base64
import os
from pathlib import Path
from urllib.parse import urlparse

from app.progress import report
from . import skill


@skill("browser")
@skill("navegador")
def browser(command: str, engine) -> dict:
    action, _, target = command.partition(" ")
    if action not in {"title", "text", "links", "screenshot"} or not target:
        raise ValueError("Use /browser title|text|links|screenshot <url> [| seletor CSS].")
    url, _, selector = target.partition("|")
    url, selector = url.strip(), selector.strip()
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Use uma URL http ou https completa.")
    if len(url) > 1500 or len(selector) > 200:
        raise ValueError("URL ou seletor muito longo.")
    from playwright.sync_api import sync_playwright, Error as PlaywrightError

    report("opening_page", parsed.hostname or "")
    workspace_browsers = Path(__file__).resolve().parents[1] / ".tmp" / "playwright-browsers"
    if workspace_browsers.is_dir():
        os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(workspace_browsers))
    try:
        with sync_playwright() as playwright:
            try:
                browser = playwright.chromium.launch(channel="chrome", headless=True)
            except PlaywrightError:
                browser = playwright.chromium.launch(headless=True)
            try:
                page = browser.new_page(viewport={"width": 1200, "height": 800})
                page.goto(url, wait_until="domcontentloaded", timeout=15000)
                report("reading_page", parsed.hostname or "")
                if action == "title":
                    return {"ok": True, "message": page.title() or url, "state": "thinking"}
                if action == "screenshot":
                    report("screenshot", parsed.hostname or "")
                    data = page.screenshot(full_page=False, timeout=10000)
                    return {"ok": True, "message": page.title() or url, "image": "data:image/png;base64," + base64.b64encode(data).decode(), "state": "thinking"}
                if action == "links":
                    links = page.locator("a[href]").evaluate_all("els => els.slice(0, 25).map(a => ({title: a.innerText.trim().slice(0, 80), url: a.href}))")
                    return {"ok": True, "message": f"{len(links)} links", "items": links, "state": "thinking"}
                text = page.locator(selector or "body").first.inner_text(timeout=5000).strip()
                return {"ok": True, "message": text[:1200] or "Nenhum texto encontrado.", "state": "thinking"}
            finally:
                browser.close()
    except PlaywrightError as exc:
        raise ValueError("Não foi possível automatizar a página. Instale o Chrome ou execute: uv run playwright install chromium. " + str(exc).splitlines()[0]) from exc

"""Optional real-browser integration test when Windows Chrome is installed."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.request import urlopen

import pytest


def chrome_path():
    if sys.platform != "win32":
        return None
    for base in (os.environ.get("PROGRAMFILES"),os.environ.get("PROGRAMFILES(X86)"),os.environ.get("LOCALAPPDATA")):
        if base:
            path=Path(base)/"Google"/"Chrome"/"Application"/"chrome.exe"
            if path.is_file():
                return path
    return None


@pytest.mark.skipif(chrome_path() is None,reason="Installed Windows Chrome required for visual smoke test")
def test_context_panel_in_browser(tmp_path):
    from playwright.sync_api import sync_playwright, expect

    root=tmp_path.resolve()
    work=root/"projects";work.mkdir()
    repo=work/"Example";repo.mkdir()
    subprocess.run(["git","init","-q",str(repo)],check=True)
    data=root/"data";data.mkdir()
    (data/"settings.json").write_text(json.dumps({"directories":{
        key:str(work) for key in ("projects","downloads","documents","desktop","backups")
    }}),encoding="utf-8")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port=sock.getsockname()[1]
    url=f"http://127.0.0.1:{port}"
    env=dict(os.environ,SCAR_DATA_DIR=str(data))
    server=subprocess.Popen([sys.executable,"-m","uvicorn","main:app","--host","127.0.0.1","--port",str(port)],
                            cwd=Path(__file__).resolve().parents[1],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            try:
                with urlopen(url+"/api/context",timeout=.5):
                    break
            except OSError:
                time.sleep(.1)
        else:
            pytest.fail("Scar did not start")
        with sync_playwright() as playwright:
            browser=playwright.chromium.launch(executable_path=str(chrome_path()),headless=True)
            try:
                ctx=browser.new_context(locale="pt-BR")
                api=ctx.request
                response=api.post(url+"/api/projects",data={"name":"Example","path":str(repo)})
                assert response.ok
                project=response.json()
                assert api.put(url+f"/api/projects/{project['id']}/active").ok
                assert api.post(url+"/api/todos",data={"text":"Review main.py","active_project":True}).ok
                assert api.post(url+"/api/command",data={"command":"note project main.py needs tests"}).json()["ok"]
                page=ctx.new_page()
                errors=[]
                page.on("pageerror",lambda exc:errors.append(str(exc)))
                page.goto(url)
                assert page.locator("#sidebar #new-conversation").is_visible()
                assert page.locator("#sidebar #conversation-list").is_visible()
                assert page.locator("#sidebar #context-open, #sidebar #skills-open, #sidebar #settings-open").count()==0
                page.locator("#app-menu-open").click()
                assert page.locator('#app-menu-panel a[href="https://github.com/carlosfdsn"]').is_visible()
                assert page.locator('#app-menu-panel a[href="https://github.com/carlosfdsn/Scar"]').is_visible()
                page.locator("#center-search").fill("conhecimento")
                assert page.locator("#knowledge-open").is_visible()
                assert page.locator("#todo-open").is_hidden()
                page.locator("#center-search").fill("")
                page.locator("#appearance-open").click()
                page.locator('[data-theme-choice="dark"]').click()
                assert page.locator("html").get_attribute("data-theme")=="dark"
                page.locator("#center-accent").select_option("blue")
                assert page.locator("html").get_attribute("data-accent")=="blue"
                page.locator("#center-compact").check()
                assert page.locator("#app-menu-panel").get_attribute("data-compact")=="true"
                page.locator("#center-compact").uncheck()
                page.locator("#privacy-open").click()
                page.locator("#center-context-enabled").wait_for()
                page.locator("#center-context-enabled").uncheck()
                expect(page.locator("#center-privacy-status")).to_have_text("Registro pausado.")
                page.locator("#center-context-enabled").check()
                expect(page.locator("#center-privacy-status")).to_have_text("Registro ativo.")
                page.locator('[data-center-command="plans"]').click()
                page.locator("#center-data-body").get_by_text("Nenhum registro.").wait_for()
                page.locator('[data-center-command="help"]').click()
                page.locator("#center-data-body").get_by_text("unzip recent",exact=True).wait_for()
                page.locator("#todo-open").click()
                page.locator("#todo-list").get_by_text("Review main.py").wait_for()
                assert page.locator("#app-menu-panel #todo-panel").is_visible()
                page.locator("#knowledge-open").click()
                assert page.locator("#app-menu-panel #knowledge-panel").is_visible()
                graph=page.locator("#knowledge-graph")
                graph.locator("canvas").wait_for()
                graph.locator(".graph-search").fill("Example")
                graph.locator(".graph-search").press("Enter")
                assert graph.locator(".graph-detail strong").inner_text()=="Example"
                graph.get_by_role("combobox",name="Filtrar por tipo").select_option("project")
                graph.get_by_role("button",name="Enquadrar grafo").click()
                pause=graph.get_by_role("button",name="Pausar física")
                pause.click()
                assert graph.get_by_role("button",name="Ativar física").get_attribute("aria-pressed")=="true"
                page.locator("#knowledge-close").click()
                assert page.locator("#knowledge-graph canvas").count()==0
                assert page.locator("#app-menu-panel").is_visible()
                page.locator("#context-open").click()
                page.locator("#context-focus").get_by_text("Review main.py").wait_for()
                page.locator("#context-focus").get_by_text("main.py needs tests").first.wait_for()
                page.locator("#context-graph canvas").wait_for()
                page.locator("#context-enabled").uncheck()
                page.get_by_text("Registro pausado",exact=False).wait_for()
                page.locator("#context-enabled").check()
                page.get_by_text("Registro pausado",exact=False).wait_for(state="hidden")
                page.locator("#context-focus").get_by_role("button",name="Retomar projeto").click()
                page.locator("#context-graph canvas").wait_for()
                page.locator("#context-close").click()
                assert page.locator("#context-panel").is_hidden()
                page.locator("#app-menu-close").click()
                page.set_viewport_size({"width":390,"height":844})
                page.locator("#app-menu-open").click()
                assert page.locator("#app-menu-panel").is_visible()
                page.keyboard.press("Escape")
                assert page.locator("#app-menu-panel").is_hidden()
                page.locator("#menu").click()
                assert page.locator("#new-conversation").is_visible()
                assert not errors,errors
            finally:
                browser.close()
    finally:
        server.terminate()
        server.wait(timeout=10)

"""HTTP/ASGI smoke test of the new local API and packaged web assets."""
from pathlib import Path
from html.parser import HTMLParser

from fastapi.testclient import TestClient

import main
from app.automations import AutomationStore
from app.extensions import Extensions
from app.planning import Planner
from app.content_search import ContentSearch
from app.timeline import Timeline


def test_020_api_smoke(tmp_path,monkeypatch):
    root=tmp_path/"workspace";root.mkdir()
    (root/"hello.txt").write_text("integration needle")
    settings=main.Settings()
    settings.data["directories"]={key:str(root) for key in settings.data["directories"]}
    settings.data["directories"]["backups"]=str(tmp_path/"backups")
    settings.index=main.file_index
    monkeypatch.setattr(main.engine,"settings",settings)
    monkeypatch.setattr(main.engine.actions,"settings",settings)
    monkeypatch.setattr(main.file_index,"content_index",ContentSearch(tmp_path/"content.db",settings))
    jobs=AutomationStore(tmp_path/"jobs.db",settings,main.engine.actions,main.state)
    monkeypatch.setattr(main,"automations",jobs)
    extensions=Extensions(tmp_path/"extensions.db",settings,main.engine.actions,main.state)
    monkeypatch.setattr(main.engine,"extensions",extensions)
    planner=Planner(tmp_path/"plans.db",settings,main.engine.actions)
    monkeypatch.setattr(main.engine,"planner",planner)
    monkeypatch.setattr(main.engine.actions,"planner",planner)
    monkeypatch.setattr(main.engine,"timeline",Timeline(tmp_path/"timeline.db"))
    client=TestClient(main.app,base_url="http://127.0.0.1:8765")
    assert client.get("/").status_code==200
    class Parser(HTMLParser):
        def __init__(self):
            super().__init__();self.ids=[];self.assets=[]
        def handle_starttag(self,tag,attrs):
            attrs=dict(attrs)
            if "id" in attrs:self.ids.append(attrs["id"])
            if tag in ("script","img","link"):
                for key in ("src","href"):
                    if attrs.get(key,"").startswith("/static/"):self.assets.append(attrs[key])
    parser=Parser();parser.feed(client.get("/").text)
    assert len(parser.ids)==len(set(parser.ids))
    assert {"automation-form","extensions-panel","extensions-form","automation-panel"}<=set(parser.ids)
    for asset in parser.assets:
        assert client.get(asset).status_code==200, asset
    assert client.get("/openapi.json").json()["info"]["version"]=="0.2.0"
    created=client.post("/api/automations",json={"name":"Status smoke","action":"status","trigger":"manual"});assert created.status_code==201
    identifier=created.json()["id"]
    assert client.post(f"/api/automations/{identifier}/run",json={}).status_code==200
    assert jobs.tick()
    assert client.get("/api/automations").json()["runs"][0]["status"]=="ok"
    assert client.put(f"/api/automations/{identifier}",json={"name":"Edited smoke","action":"status","trigger":"manual"}).status_code==200
    assert client.get("/api/automations").json()["jobs"][0]["name"]=="Edited smoke"
    assert client.delete(f"/api/automations/{identifier}").status_code==200
    manifest={"name":"api-smoke","steps":[{"action":"status"}]}
    assert client.post("/api/extensions",json={"manifest":manifest}).status_code==201
    assert client.post("/api/command",json={"command":"extension run api-smoke"}).json()["ok"] is False
    assert client.put("/api/extensions/api-smoke",json={"permissions":["status"],"enabled":True}).status_code==200
    assert client.post("/api/command",json={"command":"extension run api-smoke"}).json()["ok"]
    assert client.post("/api/command",json={"command":"index content "+str(root)}).json()["ok"]
    assert client.post("/api/command",json={"command":"find content needle"}).json()["items"][0]["path"].endswith("hello.txt")
    plan=client.post("/api/command",json={"command":"plan backup | "+str(root)}).json()
    assert plan["ok"], plan
    identifier=int(plan["message"].split("#")[1].split()[0])
    confirm=client.post("/api/command",json={"command":"plan run "+str(identifier)}).json()["confirm"]
    response=client.post("/api/confirm",json={"token":confirm}).json()
    assert response["ok"],response
    assert list((tmp_path/"backups").glob("*.zip"))
    assert client.post("/api/command",json={"command":"timeline"}).json()["items"]
    assert client.get("/api/center/plans").json()["items"][0]["id"]==identifier
    assert client.get("/api/center/timeline").json()["items"]
    assert "plans" in client.get("/api/center/commands").json()["items"]
    assert isinstance(client.get("/api/center/privacy").json()["enabled"],bool)
    assert client.get("/api/context").status_code==200
    assert client.get("/api/knowledge").status_code==200
    assert client.get("/",headers={"Host":"example.com"}).status_code==403

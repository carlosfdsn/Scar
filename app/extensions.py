"""Declarative local skills. Imported manifests are data, never executable code."""
from __future__ import annotations
import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler

PERMISSIONS = {"status", "find", "notify", "backup"}
PINNED_GITHUB = re.compile(r"https://raw\.githubusercontent\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/[0-9a-fA-F]{40}/[A-Za-z0-9_./-]+\.json")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None


def validate(manifest):
    if not isinstance(manifest,dict) or set(manifest)-{"name","description","steps"}:
        raise ValueError("Manifest must contain name, description, steps.")
    name, desc, steps = manifest.get("name"), manifest.get("description",""), manifest.get("steps")
    if not isinstance(name,str) or not re.fullmatch(r"[a-z][a-z0-9_-]{1,39}",name):
        raise ValueError("Use a lowercase skill name (2–40 characters).")
    if not isinstance(desc,str) or len(desc)>300 or not isinstance(steps,list) or not 1<=len(steps)<=10:
        raise ValueError("Invalid description or steps (1–10).")
    normalized = []
    for step in steps:
        if not isinstance(step,dict) or set(step)-{"action","argument"} or step.get("action") not in PERMISSIONS:
            raise ValueError("Unsupported skill action.")
        argument = step.get("argument","")
        if not isinstance(argument,str) or len(argument)>2048:
            raise ValueError("Invalid step argument.")
        if step["action"] != "status" and not argument.strip():
            raise ValueError("Step requires an argument.")
        normalized.append({"action":step["action"],"argument":argument})
    return {"name":name,"description":desc,"steps":normalized}


class Extensions:
    def __init__(self,path,settings,actions,state):
        self.path,self.settings,self.actions,self.state = Path(path),settings,actions,state
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("CREATE TABLE IF NOT EXISTS extensions(name TEXT PRIMARY KEY,manifest TEXT,source TEXT,permissions TEXT,enabled INTEGER)")

    def create(self,manifest,source="local"):
        manifest=validate(manifest)
        try:
            with closing(sqlite3.connect(self.path)) as db,db:
                db.execute("INSERT INTO extensions VALUES (?,?,?,'[]',0)",(manifest["name"],json.dumps(manifest,ensure_ascii=False),source))
        except sqlite3.IntegrityError as exc:
            raise ValueError("Skill already exists. Remove it before reinstalling.") from exc
        return self.get(manifest["name"])

    def import_github(self,url):
        if not PINNED_GITHUB.fullmatch(url) or ".." in url.split("/")[3:]:
            raise ValueError("Use a raw.githubusercontent.com JSON manifest pinned to a 40-character commit SHA.")
        with build_opener(NoRedirect()).open(Request(url,headers={"Accept":"application/json"}),timeout=15) as response:
            raw=response.read(65537)
        if len(raw)>65536:
            raise ValueError("Manifest exceeds 64 KiB.")
        return self.create(json.loads(raw),url)

    def _view(self,row):
        item=dict(row)
        item["manifest"],item["permissions"]=json.loads(item["manifest"]),json.loads(item["permissions"])
        item["required"]=sorted({step["action"] for step in item["manifest"]["steps"]})
        return item

    def list(self):
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory=sqlite3.Row
            return [self._view(row) for row in db.execute("SELECT * FROM extensions ORDER BY name")]

    def get(self,name):
        return next((item for item in self.list() if item["name"]==name),None)

    def approve(self,name,permissions,enabled):
        item=self.get(name)
        if not item:
            raise ValueError("Skill not found.")
        if not isinstance(permissions,list) or any(not isinstance(p,str) for p in permissions) or not set(permissions)<=set(item["required"]):
            raise ValueError("Invalid permissions.")
        if enabled and set(permissions)!=set(item["required"]):
            raise ValueError("Review and approve each required permission before enabling.")
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("UPDATE extensions SET permissions=?,enabled=? WHERE name=?",(json.dumps(sorted(set(permissions))),bool(enabled),name))
        return self.get(name)

    def delete(self,name):
        with closing(sqlite3.connect(self.path)) as db,db:
            if not db.execute("DELETE FROM extensions WHERE name=?",(name,)).rowcount:
                raise ValueError("Skill not found.")

    def execute(self,name):
        item=self.get(name)
        if not item or not item["enabled"] or set(item["permissions"])!=set(item["required"]):
            raise ValueError("Skill is not enabled with the required permissions.")
        outputs=[]
        for step in item["manifest"]["steps"]:
            action,arg=step["action"],step["argument"]
            if action=="status":
                value=self.actions.status()
            elif action=="find":
                value=self.actions.find_files(arg)
            elif action=="notify":
                self.state.event("timer",arg)
                value={"ok":True,"message":"Notification created."}
            elif action=="backup":
                path=Path(arg)
                if not path.is_absolute():
                    raise ValueError("Backup skill requires an absolute folder path.")
                value=self.actions.zip(str(self.settings.allowed(path)),backup=True)
            else:
                raise ValueError("Unsupported skill action.")
            outputs.append(value)
            if not value.get("ok") or value.get("options") or value.get("confirm"):
                break
        return {"ok":all(v.get("ok") and not v.get("options") and not v.get("confirm") for v in outputs),
                "message":f"Skill {name}: {len(outputs)} step(s).","steps":outputs,"state":"idle"}

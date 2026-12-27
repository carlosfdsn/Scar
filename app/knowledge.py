"""Persisted knowledge graph derived from explicit local records and their relationships."""
from __future__ import annotations
import hashlib
import json
import sqlite3
import threading
from contextlib import closing
from pathlib import Path
from .timeline import permitted_activity_path


def key(kind,value):
    return kind+":"+hashlib.sha256(str(value).encode()).hexdigest()[:24]


class Knowledge:
    def __init__(self,path,projects,memory,todos,index,timeline):
        self.path=Path(path);self.path.parent.mkdir(parents=True,exist_ok=True)
        self.projects,self.memory,self.todos,self.index,self.timeline=projects,memory,todos,index,timeline
        self.lock=threading.RLock()
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("CREATE TABLE IF NOT EXISTS nodes(id TEXT PRIMARY KEY,payload TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS edges(source TEXT,target TEXT,relation TEXT,PRIMARY KEY(source,target,relation))")

    def refresh(self, *, return_graph=True):
        nodes,edges={},set()
        def node(identifier,kind,label,detail="",**extras):
            nodes[identifier]={"id":identifier,"type":kind,"label":str(label)[:120],"detail":str(detail)[:500],**extras}
            return identifier
        def edge(source,target,relation):
            if source!=target and source in nodes and target in nodes:
                edges.add((source,target,relation))
        root=node("scar","root","Scar","Local knowledge graph")
        projects={}
        projects_by_id={}
        with self.projects.lock:
            registered=list(self.projects.projects)[:30]
        for p in registered:
            identifier=node(key("project",p["id"]),"project",p["name"],p["path"])
            projects[p["name"]]=(identifier,Path(p["path"]).resolve())
            projects_by_id[p["id"]]=identifier
            edge(root,identifier,"registered_project")
        with self.index.lock,self.index._connect() as db:
            files=db.execute("SELECT path,name FROM files WHERE type='file' ORDER BY modified DESC LIMIT 300").fetchall()
        configured_roots = getattr(self.index.settings, "roots", [])
        for row in files:
            path=Path(row["path"])
            try:
                if not permitted_activity_path(path):
                    continue
                path=self.index.settings.allowed(path)
                if not permitted_activity_path(path) or not path.is_file():
                    continue
            except (OSError,ValueError):
                continue
            identifier=node(key("file",path),"file",row["name"],str(path))
            matches=[(identifier_p,folder) for identifier_p,folder in projects.values() if folder in path.parents]
            if matches:
                parent, base = max(matches,key=lambda item:len(item[1].parts))
            else:
                parent = root
                bases = [folder for folder in configured_roots if folder in path.parents]
                base = max(bases,key=lambda folder:len(folder.parts)) if bases else path.parent
            # One real directory group per branch keeps the overview bounded.
            relative = path.relative_to(base)
            if parent == root or len(relative.parts) > 1:
                folder = base / relative.parts[0] if len(relative.parts) > 1 else base
                folder_id = node(key("folder",folder),"folder",folder.name or str(folder),str(folder))
                edge(parent,folder_id,"contains_folder")
                parent = folder_id
            edge(parent,identifier,"contains_file")
        graph=self.memory.graph(limit=100)
        # Keep the latest 100 memory nodes and related topics.
        for n in [item for item in graph["nodes"] if item["type"]!="topic"][:100]+[item for item in graph["nodes"] if item["type"]=="topic"][:50]:
            identifier="memory:"+n["id"]
            node(identifier,n["type"],n["label"],n.get("detail",""))
            edge(projects_by_id.get(n.get("project_id"),root),identifier,"recorded_memory")
            for source in n.get("sources",[])[:4]:
                url=source.get("url")
                if isinstance(url,str) and url.startswith(("https://","http://")):
                    identifier_s=node(key("source",url),"source",source.get("title",url),url,url=url)
                    edge(identifier,identifier_s,"cites")
        for e in graph["edges"]:
            edge("memory:"+e["source"],"memory:"+e["target"],"shared_title_topic")
        for task in self.todos.list(limit=80):
            identifier=node(key("task",task["id"]),"task",task["text"],"Done" if task["completed"] else "Pending")
            edge(projects_by_id.get(task.get("project_id"),root),identifier,"task")
        for entry in self.timeline.recent(50):
            identifier=node(key("activity",entry["id"]),"activity",entry["kind"],entry["at"]+" "+entry.get("detail",""))
            edge(projects_by_id.get(entry.get("project_id"),projects.get(entry["project"],(root,None))[0]),identifier,"executed_command")
        with self.lock,closing(sqlite3.connect(self.path)) as db,db:
            db.execute("DELETE FROM edges");db.execute("DELETE FROM nodes")
            db.executemany("INSERT INTO nodes VALUES (?,?)",((k,json.dumps(v,ensure_ascii=False)) for k,v in nodes.items()))
            db.executemany("INSERT INTO edges VALUES (?,?,?)",sorted(edges))
        return self.graph() if return_graph else None

    def graph(self):
        with self.lock,closing(sqlite3.connect(self.path)) as db:
            return {"nodes":[json.loads(row[0]) for row in db.execute("SELECT payload FROM nodes")],
                    "edges":[{"source":s,"target":t,"relation":r} for s,t,r in db.execute("SELECT source,target,relation FROM edges")]}

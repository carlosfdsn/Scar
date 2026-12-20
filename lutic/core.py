"""Personal context and durable project execution, owned by Python."""
import hashlib
import json
import re
import shutil
from pathlib import Path
from . import research
from .context import inventory, norm, retrieve, safe_path
from .generator import render
from .intent import classify
from .runner import verify
from .specs import SUPPORTED, acceptance, requirements, validate
from .storage import Store, identity, stamp

QUESTIONS = [("name", "Como você quer que eu te chame?"), ("language", "Qual idioma você prefere?"), ("goals", "O que você quer realizar com o LUTIC?"), ("projects", "Em quais projetos está trabalhando?"), ("help", "Como prefere receber ajuda: passos curtos, explicações ou execução acompanhada?")]
STAGES = ["inspect", "generate", "test", "publish"]


def fingerprint(files):
    return {name: hashlib.sha256(text.encode()).hexdigest() for name, text in files.items()}


class Core:
    def __init__(self, data, recover=True):
        self.store = Store(data)
        for task in self.store.all("task") if recover else []:
            if task["status"] in {"running", "queued"}:
                task["status"] = "paused"
                task["logs"].append("Processo reiniciado. Retome a partir do checkpoint salvo.")
                self.store.put("task", task)

    def onboarding(self):
        try:
            skipped = self.store.get("onboarding")["skipped"]
        except ValueError:
            skipped = []
        values = {m["field"]: m["text"] for m in self.store.all("memory") if m.get("field") and m["scope"] == "personal"}
        remaining = [(key, question) for key, question in QUESTIONS if key not in values and key not in skipped]
        return {"values": values, "skipped": skipped, "next": {"field": remaining[0][0], "question": remaining[0][1]} if remaining else None}

    def profile_answer(self, body):
        field = body.get("field")
        if field not in dict(QUESTIONS):
            raise ValueError("Pergunta desconhecida.")
        if body.get("skip"):
            skipped = self.onboarding()["skipped"]
            self.store.put("setting", {"id": "onboarding", "skipped": list(dict.fromkeys(skipped + [field]))})
        else:
            existing = next((m for m in self.store.all("memory") if m.get("field") == field and m["scope"] == "personal"), {})
            self.memory({"id": existing.get("id"), "text": body.get("value"), "scope": "personal", "field": field})
        return self.onboarding()

    def memory(self, body):
        text = str(body.get("text") or "").strip()[:4000]
        if not text:
            raise ValueError("Memória vazia.")
        scope = body.get("scope", "personal")
        if scope not in {"personal", "project"}:
            raise ValueError("Escopo inválido.")
        project = body.get("project") if scope == "project" else None
        if scope == "project":
            self.project(project)
        key = body.get("id")
        observed = next((f for f in self.store.all("file") if f["id"] == key), None)
        if observed:
            self.forget(key)
            key = None
        if key and not any(m["id"] == key for m in self.store.all("memory")):
            raise ValueError("Memória não encontrada.")
        item = {"id": key or identity(), "text": text, "scope": scope, "project": project, "provenance": "user", "confidence": 1, "field": body.get("field"), "origin": {"type": "user", "workspace": project or "personal"}}
        self.store.put("memory", item)
        if project:
            self.edge(project, item["id"], "decision")
        return item

    def forget(self, key, suppress=True):
        # Remove incident relationships as well, so search cannot resurrect a deleted memory.
        item = self.store.get(key)
        if suppress and any(f["id"] == key for f in self.store.all("file")):
            self.store.put("suppression", {"project":item["project"],"path":item["path"]})
        if any(t["id"] == key and t["status"] in {"queued", "running"} for t in self.store.all("task")):
            raise ValueError("Pause a tarefa antes de apagá-la.")
        self.store.delete(key)
        for edge in self.store.all("edge"):
            if key in (edge["from"], edge["to"]):
                self.store.delete(edge["id"])
        return {"deleted": item["id"]}

    def edge(self, source, target, relation):
        key = 'edge-' + hashlib.sha256((source + target + relation).encode()).hexdigest()[:24]
        self.store.put("edge", {"id": key, "from": source, "to": target, "relation": relation})

    def permission(self, body):
        if not body.get("path"):
            raise ValueError("Informe uma pasta.")
        root = Path(body["path"]).resolve()
        if not root.is_dir():
            raise ValueError("A pasta precisa existir.")
        rights = body.get("rights", [])
        if not isinstance(rights, list) or set(rights) - {"read", "build", "execute"}:
            raise ValueError("Permissões válidas: read, build, execute.")
        existing = next((p for p in self.store.all("permission") if p["path"] == str(root)), {})
        return self.store.put("permission", {"id": existing.get("id", identity()), "path": str(root), "rights": sorted(set(rights)), "source": "user"})

    def allowed(self, root, right):
        root = str(Path(root).resolve())
        if not any(p["path"] == root and right in p["rights"] for p in self.store.all("permission")):
            raise ValueError("Autorize separadamente '" + right + "' para a pasta " + root + " em Computer.")
        return root

    def project(self, key):
        p = next((p for p in self.store.all("project") if p["id"] == key), None)
        if not p:
            raise ValueError("Projeto não encontrado.")
        return p

    def inspect(self, key):
        project = self.project(key)
        self.allowed(project["root"], "read")
        result = inventory(project["path"])
        for old in self.store.all("file"):
            if old["project"] == key:
                self.forget(old["id"], suppress=False)
        for file in result["files"]:
            if any(s["project"] == key and s["path"] == file["path"] for s in self.store.all("suppression")):
                continue
            node = self.store.put("file", {**file, "project": key, "scope": "project", "text": file["path"] + ' ' + ' '.join(file["symbols"]), "provenance": "observation", "confidence": .7})
            self.edge(key, node["id"], "contains")
        return result

    def search(self, query, project=None, thread=None):
        documents = [m for m in self.store.all("memory") if m["scope"] == "personal" or (project and m.get("project") == project)]
        documents += [f for f in self.store.all("file") if project and f["project"] == project]
        if project:
            documents += [{**self.project(project), "text": self.project(project)["name"]}]
        recent = [t["input"] for t in self.store.all("task") if thread and t.get("thread") == thread][:6]
        return retrieve(query, documents, recent, self.store.all("edge"))

    def resolve(self, text, project=None, thread=None):
        if project:
            return self.project(project), []
        candidates = self.store.all("project")
        named = [p for p in candidates if re.search(r"\b" + re.escape(p["name"]) + r"\b", norm(text))]
        if len(named) == 1:
            return named[0], []
        related = [t for t in self.store.all("task") if thread and t.get("thread") == thread and t.get("project") and t["status"] == "done"]
        if related:
            ids = {t["project"] for t in related[:6]}
            candidates = [p for p in candidates if p["id"] in ids]
        # Use graph/retrieval only to propose choices, never silently choose a weak match.
        if len(candidates) == 1:
            return candidates[0], []
        return None, [{"id": p["id"], "name": p["name"], "path": p["path"]} for p in candidates[:20]]

    def message(self, body):
        text = str(body.get("input", "")).strip()[:4000]
        if not text:
            raise ValueError("Escreva uma solicitação.")
        s = norm(text)
        classification = classify(text, bool(self.store.all("project")))
        builder = bool(body.get("spec") or body.get("builder") or classification["intent"] == "builder")
        # Existing static-site commands stay with the compatible JavaScript executor.
        if re.search(r"\b(site|portfolio)\b",s) and not re.search(r"\b(api|backend|go|python)\b",s):
            builder = False
        if builder:
            task = self.submit(body)
            task["classification"] = classification
            return {"handled": True, "task": self.store.put("task",task)}
        if re.match(r"^(lembre|memorize|aprenda que|prefiro|na verdade.*,? prefiro)", s):
            value = re.sub(r"^(lembre(?: que)?|memorize|aprenda que)\s*", "", text, flags=re.I)
            field = "help" if "prefiro" in s else None
            old = next((m for m in self.store.all("memory") if field and m.get("field") == field and m.get("project") == (body.get("project") or None)), {})
            self.memory({"id": old.get("id"), "text": value, "scope": "project" if body.get("project") else "personal", "project": body.get("project"), "field": field})
            return {"handled": True, "task": self.answer(text, "Memória declarada salva. Você pode corrigir ou apagar em Memory.", body)}
        if re.match(r"^(mostre memorias|recupere|o que.*lembra|busque local)", s):
            hits = self.search(text, body.get("project"), body.get("thread"))
            if s == "mostre memorias":
                hits = [m for m in self.store.all("memory") if m["scope"] == "personal" or (body.get("project") and m["project"] == body["project"])]
            return {"handled": True, "task": self.answer(text, '\n'.join(m["text"] for m in hits) or "Nenhuma memória correspondente neste escopo.", body)}
        return {"handled": False}

    def answer(self, text, result, body):
        return self.store.put("task", {"input": text, "result": result, "status": "done", "roles": ["Purple"], "logs": [], "kind": "context", "thread": body.get("thread")})

    def submit(self, body):
        text, thread = str(body.get("input", ""))[:4000], body.get("thread")
        previous, choices = None, []
        relative = bool(re.search(r"anterior|mesmo|adicione|altere|mude|evolua|agora|inclua", norm(text)))
        if relative or body.get("project"):
            previous, choices = self.resolve(text, body.get("project"), thread)
            if not previous:
                task = self.answer(text, "Qual projeto você quer alterar?" if choices else "Não há projeto anterior. Crie uma API ou selecione um projeto.", body)
                task.update(status="needs_clarification", choices=choices, pending=body)
                return self.store.put("task", task)
        try:
            spec = validate(body["spec"]) if body.get("spec") else requirements(text, previous["spec"] if previous else None)
        except ValueError as exc:
            task = self.answer(text, str(exc), body)
            task.update(status="needs_clarification", pending=body, choices=[])
            return self.store.put("task", task)
        root = previous["root"] if previous else body.get("workspace")
        if not root:
            raise ValueError("Selecione e autorize uma pasta em Computer.")
        root = self.allowed(root, "build")
        self.allowed(root, "read")
        revision = previous.get("revision", 1) + 1 if previous else 1
        folder = spec["name"] + (f"-r{revision}" if previous else "")
        dest = safe_path(root, folder)
        if dest.exists():
            raise ValueError("Destino já existe. Escolha outro nome; arquivos existentes não serão substituídos.")
        reusable = [s["id"] for s in self.store.all("skill") if s["status"] == "validated" and s["spec"]["language"] == spec["language"] and all(f in spec["fields"] for f in s["spec"]["fields"])]
        task = {"id": identity(), "input": text, "thread": thread, "kind": "builder", "roles": ["Purple", "Indigo", "Silver"], "status": "paused" if body.get("defer") else "queued", "spec": spec, "acceptance": acceptance(spec), "plan": STAGES, "checkpoint": 0, "logs": [], "evidence": [], "reusedSkills": reusable[:5], "workspace": root, "artifact": str(dest), "project": identity(), "parent": previous["id"] if previous else None, "revision": revision, "context": [h["id"] for h in self.search(text, previous["id"] if previous else None, thread)], "result": "Plano salvo. " + ' → '.join(STAGES) + "\n" + '\n'.join(acceptance(spec))}
        return self.store.put("task", task)

    def clarify(self, body):
        old = self.store.get(body["id"])
        if old["status"] != "needs_clarification":
            raise ValueError("Tarefa não aguarda esclarecimento.")
        pending = old["pending"]
        if body.get("project"):
            pending["project"] = body["project"]
        if body.get("input"):
            pending["input"] = body["input"]
        if body.get("spec"):
            pending["spec"] = body["spec"]
        task = self.submit(pending)
        old["status"] = "superseded"
        old.pop("pending", None)
        self.store.put("task", old)
        self.edge(old["id"], task["id"], "clarified-by")
        return task

    def resume(self, key):
        task = self.store.get(key)
        if task["kind"] != "builder" or task["status"] not in {"paused", "failed"}:
            raise ValueError("Tarefa não pode ser retomada.")
        task.update(status="queued", error="")
        return self.store.put("task", task)

    def step(self, key):
        task = self.store.get(key)
        if task["status"] not in {"queued", "running"}:
            return task
        task["status"] = "running"
        self.store.put("task", task)
        work = self.store.directory / ".work" / task["id"]
        try:
            self.allowed(task["workspace"], "read")
            self.allowed(task["workspace"], "build")
            stage = task["plan"][task["checkpoint"]]
            if stage == "inspect":
                task["inspection"] = inventory(task["workspace"])
                if task["parent"]:
                    parent = self.project(task["parent"])
                    # Only previously generated, unmodified source is eligible for automatic evolution.
                    for name, digest in parent["manifest"].items():
                        p = safe_path(parent["path"], name)
                        if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest() != digest:
                            raise ValueError("Projeto alterado externamente: é necessária uma extensão de edição/revisão. Nenhum código externo foi executado.")
            elif stage == "generate":
                work.mkdir(parents=True, exist_ok=True)
                files = render(task["spec"])
                for name, text in files.items():
                    safe_path(work, name).write_text(text, encoding="utf-8", newline="\n")
                task["manifest"] = fingerprint(files)
            elif stage == "test":
                self.allowed(task["workspace"], "execute")
                expected = set(render(task["spec"])) | {".runtime", "app.exe", "app", "__pycache__"}
                if any(p.name not in expected or p.is_symlink() for p in work.iterdir()):
                    raise ValueError("Staging contém arquivos externos; execução bloqueada.")
                # Restore reviewed generated bytes on retry; never execute user-edited staging files.
                for name, text in render(task["spec"]).items():
                    safe_path(work, name).write_text(text, encoding="utf-8", newline="\n")
                task["evidence"] = verify(work, task["spec"])
                task["manifest"] = {name: hashlib.sha256(safe_path(work, name).read_bytes()).hexdigest() for name in task["manifest"]}
            elif stage == "publish":
                dest = safe_path(task["workspace"], Path(task["artifact"]).name)
                receipt = {"task": task["id"], "manifest": task["manifest"]}
                if dest.exists():
                    marker = dest / ".lutic-manifest.json"
                    if not marker.is_file() or json.loads(marker.read_text(encoding="utf-8")) != receipt:
                        raise ValueError("Destino ocupado; publicação cancelada.")
                else:
                    # Directory rename publishes all files together on the destination filesystem.
                    pending = safe_path(task["workspace"], ".lutic-publish-" + task["id"])
                    pending.mkdir(exist_ok=True)
                    for name, digest in task["manifest"].items():
                        source = safe_path(work, name)
                        if hashlib.sha256(source.read_bytes()).hexdigest() != digest:
                            raise ValueError("Artefato mudou após os testes; publicação bloqueada.")
                        shutil.copyfile(source, safe_path(pending, name))
                    (pending / ".lutic-manifest.json").write_text(json.dumps(receipt), encoding="utf-8")
                    pending.rename(dest)
                project = self.store.put("project", {"id": task["project"], "name": task["spec"]["name"], "path": str(dest), "root": task["workspace"], "spec": task["spec"], "manifest": task["manifest"], "revision": task["revision"], "parent": task["parent"]})
                self.edge(project["id"], task["id"], "built-by")
                if task["parent"]:
                    self.edge(task["parent"], project["id"], "evolved-to")
                self.inspect(project["id"])
                self.store.put("skill", {"id": "skill-" + task["id"], "name": task["spec"]["language"] + "-collection-api", "spec": task["spec"], "task": task["id"], "status": "validated", "tests": task["evidence"], "sources": ["https://pkg.go.dev/net/http", "https://pkg.go.dev/testing"] if task["spec"]["language"] == "go" else ["https://docs.python.org/3/library/http.server.html"], "version": task["evidence"][0]["output"] if task["spec"]["language"] == "go" else __import__('sys').version.split()[0], "conditions": "Componentes locais, bibliotecas padrão; coleção em memória, uso local. Não valida código de páginas."})
                task["result"] = "Projeto verificado: " + str(dest) + "\n" + '\n'.join(e["output"].strip() for e in task["evidence"]) + "\nInicie com " + ("go run ." if task["spec"]["language"] == "go" else "python main.py") + ". Dados em memória."
            task["checkpoint"] += 1
            task["logs"].append(stage + " concluído · " + stamp())
            if task["checkpoint"] == len(STAGES):
                task["status"] = "done"
            elif self.store.get(key)["status"] == "paused":
                task["status"] = "paused"
        except Exception as exc:
            task.update(status="failed", error=str(exc))
            task["logs"].append("Falha preservada para retomada: " + str(exc)[:2000])
        return self.store.put("task", task)

    def state(self):
        return {"profile": self.onboarding(), "tasks": self.store.all("task"), "memory": self.store.all("memory"), "observations": self.store.all("file"), "projects": self.store.all("project"), "permissions": self.store.all("permission"), "skills": self.store.all("skill"), "research": self.store.all("research"), "graph": {"nodes": [{"id": n["id"], "kind": kind, "project": n.get("project")} for kind in ("project", "file", "task", "memory") for n in self.store.all(kind)], "edges": self.store.all("edge")}, "capabilities": SUPPORTED}

    def dispatch(self, action, body):
        if action == "state": return self.state()
        if action == "profile": return self.profile_answer(body)
        if action == "memory": return self.memory(body)
        if action == "forget": return self.forget(body["id"])
        if action == "permission": return self.permission(body)
        if action == "search": return self.search(body.get("query", ""), body.get("project"), body.get("thread"))
        if action == "inspect": return self.inspect(body["project"])
        if action == "message": return self.message(body)
        if action == "submit": return self.submit(body)
        if action == "clarify": return self.clarify(body)
        if action == "resume": return self.resume(body["id"])
        if action == "step": return self.step(body["id"])
        if action == "pause":
            task = self.store.get(body["id"])
            if task["status"] in {"queued", "running"}:
                task["status"] = "paused"
                self.store.put("task", task)
            return task
        if action == "research":
            return self.store.put("research", research.collect(body.get("urls", []), body.get("version"), body.get("criteria", []), body.get("budget", 10), body.get("seconds", 20), body.get("justification", "")))
        raise ValueError("Ação Python desconhecida.")

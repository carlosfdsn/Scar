from __future__ import annotations

import re
import shlex
import sqlite3

from .actions import Actions, result
from .config import Settings
from .state import State
from .locale import current_language, language as request_language
from .memory import MemoryStore
from .progress import report, track
from .projects import ProjectStore
from .context import CONTEXT_COMMANDS
from .assistant_core import mode_setting, conversation_context, natural_answer
from . import file_edit
from skills import ROUTES, load_skills, route


HELP = ["unzip recent", "unzip recent && open", "unzip <name>", "zip <folder>",
        "open <folder|code|terminal>", "undo", "timeline", "context", "knowledge", "plan <goal> | <folder>", "plan run <id>", "plans", "extension run <name>", "dev status", "dev test", "dev deps", "dev servers", "dev server start <kind> <port>", "dev server stop <pid>", "find content <text>", "index content <folder>", "unindex content <folder>", "organize downloads", "status", "largest <folder>",
        "clean temp", "clean cache", "sys", "empty trash", "backup <project>", "watch <folder>",
        "batch rename <folder>", "ports", "kill <port|name>", "git status", "git diff", "git log",
        "git pull", "git commit [--message \"feat: ...\"]", "git push", "new python <name>", "new go <name>", "new rust <name>", "new javascript <name>", "password [length]", "clip [json|oneline|base64 encode|base64 decode]",
        "qr <text>", "convert <file> to <format>", "note <text>", "remind 10m <text>",
        "google/search/yt/gh <query>", "docs <library>", "ip", "ping <host>",
        "alias <name> = <command>", "aliases", "notes", "remember <query>", "find <name>", "calc <expression>", "hash <file>", "help / menu",
        "Português: ajuda/menu, estado, sistema/pc, esvaziar lixeira/limpar lixeira, nota, lembrar, abrir, descompactar, compactar, buscar"]

PT_COMMANDS = {"ajuda": "help", "menu": "help", "estado": "status", "sistema": "sys", "pc": "sys", "portas": "ports", "ip": "ip",
               "nota": "note", "lembrar": "remind", "abrir": "open",
               "descompactar": "unzip", "compactar": "zip", "buscar": "search",
               "pesquisar": "search", "senha": "password", "maiores": "largest",
               "assistir": "watch", "copia": "backup", "notas": "notes", "memoria": "remember", "encontrar": "find", "calcular": "calc", "resumo": "hash"}


def split_chain(command: str) -> list[str]:
    """Split only at unquoted &&, preserving exact argument text."""
    parts, start, quote = [], 0, None
    i = 0
    while i < len(command):
        ch = command[i]
        if quote:
            if ch == quote and (i == 0 or command[i-1] != "\\"):
                quote = None
        elif ch in {'"', "'"} and (i == 0 or command[i-1].isspace() or command[i-1] == "="):
            quote = ch
        elif command[i:i+2] == "&&":
            parts.append(command[start:i].strip())
            i += 2
            start = i
            continue
        i += 1
    if quote:
        raise ValueError("Unclosed quoted argument.")
    parts.append(command[start:].strip())
    return parts


def normalize_command(command: str) -> str:
    intents = {"como esta meu pc":"status","como está meu pc":"status","meus projetos":"dev status",
               "minhas tarefas":"/todo","o que estava fazendo":"context","organize meus downloads":"organize downloads"}
    if command.casefold() in intents:
        return intents[command.casefold()]
    head, sep, tail = command.partition(" ")
    replacement = PT_COMMANDS.get(head.casefold())
    if replacement:
        command = replacement + (sep + tail if sep else "")
    if command.casefold() == "unzip recente":
        return "unzip recent"
    if command.casefold() == "organizar downloads":
        return "organize downloads"
    if command.casefold() in {"esvaziar lixeira", "limpar lixeira"}:
        return "empty trash"
    return command


class Engine:
    def __init__(self, settings: Settings, state: State, memory: MemoryStore | None = None) -> None:
        load_skills()
        self.settings, self.state = settings, state
        self.memory = memory
        self.actions = Actions(settings, state)
        self.actions.engine = self
        self.projects = ProjectStore()
        self.actions.projects = self.projects
        self.command_registry = {
            "status":"status", "sys":"system_info", "empty trash":"empty_trash", "notes":"notes",
            "ports":"ports", "ip":"ip", "organize downloads":"organize",
        }

    def execute(self, command: str, language: str = "pt", progress_id: str | None = None,
                mode: str = "auto", context: tuple = ()) -> dict:
        token = request_language.set(language if language in {"pt", "en"} else "pt")
        mode_token = mode_setting.set(mode if mode in {"auto", "low", "medium", "high"} else "auto")
        context_token = conversation_context.set(context)
        try:
            with track(progress_id):
                return self._execute(command)
        finally:
            conversation_context.reset(context_token)
            mode_setting.reset(mode_token)
            request_language.reset(token)

    def _execute(self, command: str) -> dict:
        command = command.strip()
        if not command:
            return {"ok": False, "message": "Enter a command.", "state": "idle"}
        activity_part = None
        try:
            if len(command) > 2048:
                raise ValueError("Command is too long.")
            expanded = self.expand_alias(command)
            parts = [normalize_command(part) for part in split_chain(expanded)]
            if any(not part for part in parts):
                raise ValueError("Empty command in chain.")
            outputs = []
            index = 0
            while index < len(parts):
                part = parts[index]
                activity_part = part
                # "unzip recent && open" means open the extracted destination.
                if part.lower() == "unzip recent" and index + 1 < len(parts) and parts[index + 1].lower() == "open":
                    output = self.actions.unzip("recent", open_after=True)
                    index += 2
                else:
                    report("command")
                    output = self.one(part)
                    index += 1
                outputs.append(output)
                self._record_activity(part, output)
                activity_part = None
                if output.get("confirm") or output.get("options") or not output.get("ok"):
                    if output.get("confirm") and index < len(parts):
                        token = output["confirm"]
                        with self.state.lock:
                            self.state.pending[token][1]["then"] = " && ".join(parts[index:])
                    break
            final = outputs[-1]
            if len(outputs) > 1:
                final = {**final, "steps": outputs}
        except Exception as exc:
            final = {"ok": False, "message": str(exc), "state": "idle"}
            if activity_part:
                self._record_activity(activity_part, final)
        self.state.record(command, final)
        self.state.mascot = final.get("state", "idle")
        return final

    def _record_activity(self, command, output):
        timeline = getattr(self, "timeline", None)
        if not timeline:
            return
        try:
            with self.projects.lock:
                active = next((p for p in self.projects.projects if p["id"] == self.projects.active_id), {})
            parts = command.split()
            category = parts[0].casefold()
            if category.lstrip("/") in CONTEXT_COMMANDS or category in {"timeline","knowledge","help","?","skills"}:
                return
            known = {part.split()[0] for part in HELP} | {"/" + name for name in ROUTES} | {"undo","dev"}
            if category in {"git","dev"} and len(parts)>1:
                sub = parts[1].casefold()
                if sub in {"status","diff","log","pull","push","commit","deps","test","servers","server"}:
                    category += " " + sub
            elif category not in known:
                category = "other"
            outcome = "pending" if output.get("confirm") or output.get("options") else ("ok" if output.get("ok") else "failed")
            identifier = timeline.record(category, active.get("name",""), outcome=="ok",
                                         project_id=active.get("id",""), outcome=outcome)
            if output.get("confirm"):
                with self.state.lock:
                    pending = self.state.pending.get(output["confirm"])
                    if pending:
                        pending[1]["_context_activity_id"] = identifier
            if category=="open" and outcome=="ok" and output.get("opened_path"):
                from pathlib import Path
                path = Path(output["opened_path"])
                if path.is_file():
                    timeline.file_event("file.opened",path,self.settings,self.projects)
        except (OSError, ValueError, sqlite3.Error):
            # Audit failure must not convert a successful action into a failure.
            pass

    def finish_activity(self, action, ok):
        identifier = action.get("_context_activity_id")
        if identifier and getattr(self,"timeline",None):
            try:
                self.timeline.finish(identifier,ok)
            except (OSError,sqlite3.Error):
                pass

    def expand_alias(self, command: str) -> str:
        for _ in range(5):
            head, sep, tail = command.partition(" ")
            replacement = self.settings.data["aliases"].get(head.casefold())
            if not replacement:
                return command
            command = replacement + (sep + tail if sep else "")
        raise ValueError("Alias loop detected.")

    def one(self, command: str) -> dict:
        if command.startswith("/"):
            if command.casefold() == "/edit":
                return result("Escolha um arquivo no explorador do Scar.", panel={"type": "edit_explorer"})
            if command.casefold().startswith("/edit "):
                target = command[6:].strip()
                return file_edit.undo(self) if target == "undo" else result("Edite o arquivo e revise o diff antes de salvar.", editor=file_edit.read(self, target))
            if command.casefold() == "/help":
                return result("Ajuda", items=HELP, item_style="commands")
            if command.casefold() == "/skills":
                return result("Skills disponíveis", items=["/" + name for name in sorted(ROUTES)], panel={"type": "skills"})
            return route(command, self)
        lower = command.lower()
        a = self.actions
        if lower in self.command_registry:
            return getattr(a,self.command_registry[lower])()
        if lower in {"help", "?"}:
            return result("Available commands", items=HELP, item_style="commands")
        if lower in {"skills", "habilidades"}:
            return result("Skills disponíveis" if current_language() == "pt" else "Available skills",
                          items=["/" + name for name in sorted(ROUTES)], item_style="commands")
        if lower == "aliases":
            return result("Aliases", items=self.settings.data["aliases"])
        match = re.fullmatch(r"alias\s+([a-z][a-z0-9_-]*)\s*=\s*(.+)", command, re.I)
        if match:
            self.settings.data["aliases"][match[1].casefold()] = match[2].strip()
            self.settings.save()
            return result(f"Alias {match[1]} saved.")
        if lower == "undo":
            if not getattr(a, "move_journal", None):
                return result("Move journal is unavailable.")
            batch = a.move_journal.latest()
            if not batch:
                return result("No reversible moves.")
            return a.state.confirm("Undo latest file move batch?", {"op": "undo", "batch": batch})
        if lower.startswith("remember "):
            if self.memory is None: return result("Memory is not configured.", items=[])
            query = command[9:].strip()
            project_id = None
            if query.lower().startswith("project "):
                project_id = self.projects.active_id
                if not project_id:
                    raise ValueError("Select a project first.")
                query = query[8:].strip()
            elif query.lower().startswith("personal "):
                project_id = ""
                query = query[9:].strip()
            matches = self.memory.search(query, project_id=project_id)
            return result(f"{len(matches)} memórias encontradas", items=[{"title": row["title"], "content": row["content"], "kind": row["kind"]} for row in matches], state="thinking")
        if lower.split()[0] in CONTEXT_COMMANDS:
            return route("/"+command,self)
        if lower == "knowledge":
            if not getattr(self, "knowledge", None):
                return result("Knowledge graph is unavailable.")
            graph = self.knowledge.refresh()
            return result(f"{len(graph['nodes'])} knowledge nodes", graph=graph)
        if lower == "plans" or lower.startswith("plan "):
            planner = getattr(self, "planner", None)
            if not planner:
                return result("Planner is unavailable.")
            if lower == "plans":
                return result("Saved plans", items=[f"#{p['id']} · {p['goal']} · {p['status']} · {p['cursor']}/{len(p['steps'])}" for p in planner.list()])
            query = command[5:].strip()
            if re.fullmatch(r"(run|resume|show) \d+", query, re.I):
                operation, _, identifier = query.partition(" ")
                plan = planner.get(int(identifier))
                if operation.lower() == "show":
                    return result(f"Plan #{identifier} — {plan['status']}", items=plan["steps"], output=str(plan["history"]))
                confirmation = self.state.confirm(f"Execute plan #{identifier}: {plan['goal']} in {plan['target']}?", {"op":"plan_run","id":int(identifier)})
                confirmation["items"] = plan["steps"][plan["cursor"]:]
                return confirmation
            goal, separator, target = query.partition("|")
            if not separator:
                target = str(self.projects.active_path())
            plan = planner.create(goal.strip(), target.strip())
            return result(f"Plan #{plan['id']} created. Use plan run {plan['id']} to approve.", items=plan["steps"])
        if lower.startswith("extension run "):
            if not getattr(self, "extensions", None):
                return result("Extensions unavailable.")
            return self.extensions.execute(command[14:].strip())
        if lower == "timeline" or lower.startswith("timeline "):
            timeline = getattr(self, "timeline", None)
            items = timeline.recent(query=command[8:].strip()) if timeline else []
            return result(f"{len(items)} recent activities", items=items)
        if lower == "dev status":
            return a.developer_status()
        if lower == "dev test":
            from .developer import test_command
            path = self.projects.active_path()
            preview = test_command(path)
            return self.state.confirm("Run project tests: "+" ".join(preview)+"?", {"op":"dev_test","path":str(path)})
        if lower == "dev deps":
            from .developer import dependencies
            items = dependencies(self.projects.active_path())
            return result(f"{len(items)} declared dependencies",items=items)
        if lower == "dev servers":
            return result("Scar-managed servers",items=a.servers.list() if getattr(a,"servers",None) else [])
        if lower.startswith("dev server start "):
            if not getattr(a,"servers",None):
                raise ValueError("Server manager unavailable.")
            parts = command.split()
            if len(parts)!=5:
                raise ValueError("Use dev server start static|python <port>.")
            kind,port = parts[3],int(parts[4])
            if kind not in {"static","python"} or not 1024<=port<=65535:
                raise ValueError("Invalid kind or port.")
            path = self.projects.active_path()
            return self.state.confirm(f"Start {kind} server in {path} on port {port}?",{"op":"dev_server","path":str(path),"kind":kind,"port":port})
        if lower.startswith("dev server stop "):
            if not getattr(a,"servers",None):
                raise ValueError("Server manager unavailable.")
            a.servers.stop(int(command.split()[-1]))
            return result("Server stopped.")
        if lower.startswith("index content ") or lower.startswith("unindex content "):
            content_index = getattr(self.settings.index, "content_index", None)
            if not content_index:
                return result("Content index is unavailable.")
            operation, _, rest = command.partition(" ")
            _, _, argument = rest.partition(" ")
            if operation.casefold() == "index":
                count = content_index.add(argument.strip().strip(chr(34)))
                return result(f"Content index enabled; {count} candidate files processed.")
            content_index.remove_root(argument.strip().strip(chr(34)))
            return result("Content index disabled for this folder.")
        if lower.startswith("find content "):
            if not self.settings.index:
                return result("Index is not available.")
            items = self.settings.index.search_content(command[13:].strip())
            return result(f"{len(items)} matching files", items=items)
        if lower.startswith("find "): return a.find_files(command[5:].strip())
        if lower.startswith("calc "): return a.calculate(command[5:].strip())
        if lower.startswith("hash "): return a.hash_file(command[5:].strip())
        if lower.startswith("unzip "): return a.unzip(command[6:].strip())
        if lower.startswith("zip "): return a.zip(command[4:].strip())
        if lower.startswith("backup "): return a.zip(command[7:].strip(), backup=True)
        if lower.startswith("open "): return a.open(command[5:].strip())
        if lower.startswith("largest "): return a.largest(command[8:].strip())
        if lower.startswith("clean "): return a.clean(command[6:].strip().lower())
        if lower.startswith("watch "): return a.watch(command[6:].strip())
        if lower.startswith("batch rename "): return a.batch_rename(command[13:].strip())
        if lower.startswith("kill "): return a.kill(command[5:].strip())
        if re.match(r"git(?:\s|$)", command, re.I):
            return a.git_command(shlex.split(command, posix=True)[1:])
        match = re.fullmatch(r"new\s+(\w+)\s+(.+)", command, re.I)
        if match: return a.new(match[1].lower(), match[2].strip())
        match = re.fullmatch(r"password(?:\s+(\d+))?", command, re.I)
        if match: return a.password(int(match[1] or 24))
        if lower == "clip": return a.clip("")
        if lower.startswith("clip "): return a.clip(command[5:].strip().lower())
        if lower.startswith("qr "): return a.qr(command[3:].strip())
        match = re.fullmatch(r"convert\s+(.+?)\s+to\s+(\w+)", command, re.I)
        if match: return a.convert(match[1].strip(), match[2])
        if lower.startswith("note "):
            text = command[5:].strip()
            scope = None
            if text.lower().startswith("project "):
                scope = self.projects.active_id
                if not scope:
                    raise ValueError("Select a project first.")
                text = text[8:].strip()
            response = a.note(text)
            if self.memory and text:
                item = self.state.data["notes"][0]
                self.memory.save("note", item["id"], text[:64], text, project_id=scope)
            return response
        match = re.fullmatch(r"remind\s+(\d+[smh])\s+(.+)", command, re.I)
        if match: return a.remind(match[1], match[2])
        match = re.fullmatch(r"(google|search|yt|gh)\s+(.+)", command, re.I)
        if match: return a.web(match[1].lower(), match[2].strip())
        if lower.startswith("docs "): return a.docs(command[5:].strip())
        if lower.startswith("ping "): return a.ping(command[5:].strip())
        answer = natural_answer(command, self)
        if answer is not None:
            return answer
        raise ValueError("Unknown command. Type help to see commands.")

from __future__ import annotations

import re

from .actions import Actions, result
from .config import Settings
from .state import State
from .locale import current_language, language as request_language
from .memory import MemoryStore
from .progress import report, track
from skills import ROUTES, load_skills, route


HELP = ["unzip recent", "unzip recent && open", "unzip <name>", "zip <folder>",
        "open <folder|code|terminal>", "organize downloads", "status", "largest <folder>",
        "clean temp", "clean cache", "sys", "empty trash", "backup <project>", "watch <folder>",
        "batch rename <folder>", "ports", "kill <port|name>", "git init <project>", "git status <project>",
        "git pull <project>", "git commit <project> [--message \"feat: ...\"]", "new python <name>", "password [length]", "clip [json|oneline|base64 encode|base64 decode]",
        "qr <text>", "convert <file> to <format>", "note <text>", "remind 10m <text>",
        "google/search/yt/gh <query>", "docs <library>", "ip", "ping <host>",
        "alias <name> = <command>", "aliases", "notes", "remember <query>", "find <name>", "calc <expression>", "hash <file>", "help / menu",
        "Português: ajuda/menu, estado, sistema/pc, esvaziar lixeira/limpar lixeira, nota, lembrar, abrir, descompactar, compactar, buscar"]

PT_COMMANDS = {"ajuda": "help", "menu": "help", "estado": "status", "sistema": "sys", "pc": "sys", "portas": "ports", "ip": "ip",
               "nota": "note", "lembrar": "remind", "abrir": "open",
               "descompactar": "unzip", "compactar": "zip", "buscar": "search",
               "pesquisar": "search", "senha": "password", "maiores": "largest",
               "assistir": "watch", "copia": "backup", "notas": "notes", "memoria": "remember", "encontrar": "find", "calcular": "calc", "resumo": "hash"}


def normalize_command(command: str) -> str:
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

    def execute(self, command: str, language: str = "pt", progress_id: str | None = None) -> dict:
        token = request_language.set(language if language in {"pt", "en"} else "pt")
        try:
            with track(progress_id):
                return self._execute(command)
        finally:
            request_language.reset(token)

    def _execute(self, command: str) -> dict:
        command = command.strip()
        if not command:
            return {"ok": False, "message": "Enter a command.", "state": "idle"}
        try:
            if len(command) > 2048:
                raise ValueError("Command is too long.")
            expanded = self.expand_alias(command)
            parts = [normalize_command(part.strip()) for part in expanded.split("&&")]
            if any(not part for part in parts):
                raise ValueError("Empty command in chain.")
            outputs = []
            index = 0
            while index < len(parts):
                part = parts[index]
                # "unzip recent && open" means open the extracted destination.
                if part.lower() == "unzip recent" and index + 1 < len(parts) and parts[index + 1].lower() == "open":
                    output = self.actions.unzip("recent", open_after=True)
                    index += 2
                else:
                    report("command")
                    output = self.one(part)
                    index += 1
                outputs.append(output)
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
        self.state.record(command, final)
        self.state.mascot = final.get("state", "idle")
        return final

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
            return route(command, self)
        lower = command.lower()
        a = self.actions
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
        if lower == "status": return a.status()
        if lower == "sys": return a.system_info()
        if lower == "empty trash": return a.empty_trash()
        if lower == "notes": return a.notes()
        if lower.startswith("remember "):
            if self.memory is None: return result("Memory is not configured.", items=[])
            matches = self.memory.search(command[9:].strip())
            return result(f"{len(matches)} memórias encontradas", items=[{"title": row["title"], "content": row["content"], "kind": row["kind"]} for row in matches], state="thinking")
        if lower.startswith("find "): return a.find_files(command[5:].strip())
        if lower.startswith("calc "): return a.calculate(command[5:].strip())
        if lower.startswith("hash "): return a.hash_file(command[5:].strip())
        if lower == "ports": return a.ports()
        if lower == "ip": return a.ip()
        if lower == "organize downloads": return a.organize()
        if lower.startswith("unzip "): return a.unzip(command[6:].strip())
        if lower.startswith("zip "): return a.zip(command[4:].strip())
        if lower.startswith("backup "): return a.zip(command[7:].strip(), backup=True)
        if lower.startswith("open "): return a.open(command[5:].strip())
        if lower.startswith("largest "): return a.largest(command[8:].strip())
        if lower.startswith("clean "): return a.clean(command[6:].strip().lower())
        if lower.startswith("watch "): return a.watch(command[6:].strip())
        if lower.startswith("batch rename "): return a.batch_rename(command[13:].strip())
        if lower.startswith("kill "): return a.kill(command[5:].strip())
        match = re.fullmatch(r"git\s+(init|status|pull|commit)\s+(.+)", command, re.I)
        if match:
            verb, target = match[1].lower(), match[2].strip()
            custom_message = None
            if verb == "commit" and re.search(r"\s+--message\s+", target, re.I):
                target, custom_message = re.split(r"\s+--message\s+", target, maxsplit=1, flags=re.I)
            return a.git(verb, target.strip(), custom_message)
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
            response = a.note(text)
            if self.memory and text:
                item = self.state.data["notes"][0]
                self.memory.save("note", item["id"], text[:64], text)
            return response
        match = re.fullmatch(r"remind\s+(\d+[smh])\s+(.+)", command, re.I)
        if match: return a.remind(match[1], match[2])
        match = re.fullmatch(r"(google|search|yt|gh)\s+(.+)", command, re.I)
        if match: return a.web(match[1].lower(), match[2].strip())
        if lower.startswith("docs "): return a.docs(command[5:].strip())
        if lower.startswith("ping "): return a.ping(command[5:].strip())
        raise ValueError("Unknown command. Type help to see commands.")

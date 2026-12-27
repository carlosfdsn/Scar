from __future__ import annotations

import base64
import ctypes
import csv
import io
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import tarfile
import tempfile
import threading
import webbrowser
import zipfile
from datetime import datetime
from pathlib import Path
from urllib.parse import quote_plus
from urllib.request import urlopen

import psutil

from .config import Settings
from . import git_commit
from .locale import current_language
from .state import State


ARCHIVES = (".zip", ".tar.gz", ".tgz", ".tar")
DOWNLOAD_TYPES = {".zip", ".tar", ".gz", ".rar", ".exe", ".msi"}
DOCS = {"fastapi": "https://fastapi.tiangolo.com/", "go": "https://go.dev/doc/",
        "playwright": "https://playwright.dev/docs/intro", "python": "https://docs.python.org/3/",
        "uv": "https://docs.astral.sh/uv/", "react": "https://react.dev/", "javascript": "https://developer.mozilla.org/en-US/docs/Web/JavaScript",
        "mdn": "https://developer.mozilla.org/"}


def result(message: str, *, state: str = "idle", **extra) -> dict:
    return {"ok": True, "message": message, "state": state, **extra}


def run(args: list[str], cwd: Path | None = None, timeout: int = 20) -> str:
    try:
        completed = subprocess.run(args, cwd=cwd, capture_output=True, text=True,
                                   timeout=timeout, shell=False)
    except FileNotFoundError as error:
        raise ValueError(f"Command not found: {args[0]}.") from error
    except subprocess.TimeoutExpired as error:
        raise ValueError(f"{args[0]} timed out after {timeout} seconds.") from error
    output = (completed.stdout + completed.stderr).strip()
    if completed.returncode:
        raise ValueError(output or f"Command exited with code {completed.returncode}.")
    return output


def open_path(path: Path) -> None:
    if os.name == "nt":
        os.startfile(str(path))
    elif shutil.which("open"):
        subprocess.Popen(["open", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path)])


def archive(path: Path) -> bool:
    return path.name.lower().endswith(ARCHIVES)


def unique_path(path: Path) -> Path:
    if not path.exists():
        return path
    for index in range(2, 1000):
        candidate = path.with_name(f"{path.stem}-{index}{path.suffix}")
        if not candidate.exists():
            return candidate
    raise ValueError("Too many files with this name.")


def safe_member(base: Path, name: str) -> Path:
    target = (base / name).resolve()
    if base != target and base not in target.parents:
        raise ValueError("Archive contains a path outside its destination.")
    return target


class Actions:
    def __init__(self, settings: Settings, state: State) -> None:
        self.settings, self.state = settings, state

    def resolve(self, query: str, *, kind: str = "any") -> Path | dict:
        matches = self.settings.find(query, kind=kind)
        if not matches:
            raise ValueError(f"No match for {query!r} in configured folders.")
        if len(matches) > 1:
            return result("Several matches found. Use a full path:", options=[str(p) for p in matches], state="thinking")
        return matches[0]

    def extract(self, path: Path, *, open_after: bool = False) -> dict:
        path = self.settings.allowed(path)
        if not archive(path):
            raise ValueError("Supported archives: .zip, .tar, .tar.gz, .tgz. RAR needs an external extractor.")
        stem = path.name
        for suffix in ARCHIVES:
            if stem.lower().endswith(suffix):
                stem = stem[:-len(suffix)]
                break
        destination = path.parent / stem
        if destination.exists():
            return self.state.confirm(f"Replace existing folder {destination}?", {"op": "extract", "path": str(path), "open": open_after, "replace": True})
        return self._extract(path, destination, open_after)

    def _extract(self, path: Path, destination: Path, open_after: bool, replace: bool = False) -> dict:
        staging = Path(tempfile.mkdtemp(prefix=".scar-", dir=path.parent))
        try:
            if zipfile.is_zipfile(path):
                with zipfile.ZipFile(path) as contents:
                    for member in contents.infolist():
                        safe_member(staging, member.filename)
                        if (member.external_attr >> 16) & 0o170000 == 0o120000:
                            raise ValueError("Archive symlinks are not supported.")
                    contents.extractall(staging)
            elif tarfile.is_tarfile(path):
                with tarfile.open(path) as contents:
                    members = contents.getmembers()
                    for member in members:
                        safe_member(staging, member.name)
                        if not (member.isfile() or member.isdir()):
                            raise ValueError("Archive links and special files are not supported.")
                    contents.extractall(staging, members=members, filter="data")
            else:
                raise ValueError("The archive is invalid or unsupported.")
            if replace and destination.exists():
                shutil.rmtree(destination)
            staging.replace(destination)
            if open_after:
                open_path(destination)
            return result(f"Extracted to {destination}", state="coding", path=str(destination))
        finally:
            if staging.exists():
                shutil.rmtree(staging)

    def execute_confirmed(self, action: dict) -> dict:
        op = action["op"]
        if op in {"edit_file", "undo_edit"}:
            from . import file_edit
            return file_edit.apply(self.engine, action) if op == "edit_file" else file_edit.apply_undo(self.engine, action)
        if op in {"dev_test","dev_server"}:
            from .developer import run_tests
            path = self.projects.active_path()
            if str(path) != action["path"]:
                raise ValueError("Active project changed. Review the action again.")
            if op == "dev_test":
                return run_tests(path)
            pid = self.servers.start(path,action["kind"],action["port"])
            return result(f"Started server PID {pid}: http://127.0.0.1:{action['port']}")
        if op == "plan_run":
            plan = self.planner.execute(action["id"])
            return {"ok":plan["status"] == "done", "message":f"Plan #{plan['id']} — {plan['status']}", "items":[step["step"]+": "+step["message"] for step in plan["history"]], "state":"idle"}
        if op == "undo":
            return self.move_journal.undo(action["batch"])
        if op == "extract":
            path = self.settings.allowed(Path(action["path"]))
            stem = path.name
            for suffix in ARCHIVES:
                if stem.lower().endswith(suffix):
                    stem = stem[:-len(suffix)]
                    break
            return self._extract(path, path.parent / stem, action["open"], True)
        if op == "clean":
            folder = Path(action["folder"]).resolve()
            permitted = {Path(tempfile.gettempdir()).resolve(), (Path.home() / ".cache").resolve()}
            if folder not in permitted:
                raise ValueError("Invalid cleanup folder.")
            count = 0
            for child in folder.iterdir():
                try:
                    if child.is_dir() and not child.is_symlink():
                        shutil.rmtree(child)
                    else:
                        child.unlink()
                    count += 1
                except (OSError, PermissionError):
                    continue
            return result(f"Removed {count} items from {folder}.", state="coding")
        if op == "kill":
            proc = psutil.Process(action["pid"])
            proc.terminate()
            return result(f"Terminated {proc.name()} (PID {proc.pid}).", state="coding")
        if op == "organize":
            return self.organize(confirmed=True)
        if op == "rename":
            return self.batch_rename(action["folder"], confirmed=True)
        if op == "git_command":
            folder = self.projects.active_path()
            if str(folder) != action["folder"]:
                raise ValueError("Active project changed. Run Git again.")
            return result(run(["git", *action["args"]], cwd=folder, timeout=120) or "Git command completed.", state="coding")
        if op == "git_pull":
            folder = self.projects.active_path()
            if str(folder) != action["folder"]:
                raise ValueError("Active project changed. Run git pull again.")
            return result(run(["git", "pull", "--ff-only"], cwd=folder, timeout=60), state="coding")
        if op == "git_commit":
            plan = action["plan"]
            if self.projects.active_path() != Path(plan["repo"]).resolve():
                raise ValueError("Active project changed. Run git commit again.")
            return git_commit.commit(plan)
        if op == "empty_trash":
            return self._empty_trash(action.get("language", "pt"))
        raise ValueError("Unknown confirmation action.")

    def system_info(self) -> dict:
        pt = current_language() == "pt"
        cpu = psutil.cpu_percent(interval=0.1)
        ram = psutil.virtual_memory()
        disk = psutil.disk_usage(Path.home().anchor or os.path.abspath(os.sep))
        processes = []
        for proc in psutil.process_iter(["pid", "name", "memory_info"]):
            try:
                info = proc.info
                rss = info["memory_info"].rss if info["memory_info"] else 0
                processes.append({"pid": info["pid"], "name": info["name"] or "?", "rss": rss})
            except (psutil.AccessDenied, psutil.NoSuchProcess, psutil.ZombieProcess):
                continue
        processes.sort(key=lambda item: item["rss"], reverse=True)
        gib = 1024 ** 3
        lines = [f"CPU: {cpu:.1f}%",
                 f"RAM: {ram.used / gib:.1f}/{ram.total / gib:.1f} GiB ({ram.percent:.1f}%)",
                 f"{'Disco' if pt else 'Disk'}: {disk.free / gib:.1f}/{disk.total / gib:.1f} GiB {'livres' if pt else 'free'} ({disk.percent:.1f}% {'usado' if pt else 'used'})"]
        return result("\n".join(lines), items=[f"{p['name']} (PID {p['pid']}) · {p['rss'] / 1048576:.1f} MiB" for p in processes[:5]], live="sys")

    def empty_trash(self) -> dict:
        if os.name != "nt":
            raise ValueError("A Lixeira do Windows só está disponível no Windows." if current_language() == "pt" else "Windows Recycle Bin is available only on Windows.")
        label = "Esvaziar a Lixeira do Windows?" if current_language() == "pt" else "Empty the Windows Recycle Bin?"
        return self.state.confirm(label, {"op": "empty_trash", "language": current_language()})

    def _empty_trash(self, language: str = "pt") -> dict:
        if os.name != "nt":
            raise ValueError("Windows only.")
        # Suppress the Shell's second prompt; Scar already required confirmation.
        flags = 0x1 | 0x2 | 0x4
        shell32 = ctypes.WinDLL("shell32", use_last_error=True)
        shell32.SHEmptyRecycleBinW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint]
        shell32.SHEmptyRecycleBinW.restype = ctypes.c_long
        status = shell32.SHEmptyRecycleBinW(None, None, flags)
        if status != 0:
            raise OSError(f"SHEmptyRecycleBinW failed (HRESULT 0x{status & 0xffffffff:08X}).")
        return result("Lixeira esvaziada." if language == "pt" else "Recycle Bin emptied.", state="coding")

    def unzip(self, query: str, open_after: bool = False) -> dict:
        if query.casefold() == "recent":
            folder = Path(self.settings.data["directories"]["downloads"])
            path = self.settings.index.recent_archive(folder) if self.settings.index else None
            if path is None and self.settings.index is None:
                candidates = [p for p in folder.iterdir() if p.is_file() and archive(p)] if folder.is_dir() else []
                path = max(candidates, key=lambda p: p.stat().st_mtime) if candidates else None
            if path is None:
                raise ValueError("No supported archive in Downloads.")
        else:
            found = self.resolve(query, kind="file")
            if isinstance(found, dict):
                found["options"] = [p for p in found["options"] if archive(Path(p))]
                return found
            path = found
        return self.extract(path, open_after=open_after)

    def zip(self, query: str, backup: bool = False) -> dict:
        found = self.resolve(query, kind="dir")
        if isinstance(found, dict):
            return found
        if backup:
            target_dir = self.settings.allowed(Path(self.settings.data["directories"]["backups"]))
            target_dir.mkdir(parents=True, exist_ok=True)
            name = f"{found.name}-{datetime.now():%Y%m%d-%H%M%S}.zip"
        else:
            target_dir, name = found.parent, found.name + ".zip"
        if found == target_dir or found in target_dir.parents:
            raise ValueError("Backup destination must be outside source folder.")
        target = unique_path(target_dir / name)
        with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as output:
            for item in found.rglob("*"):
                if item.is_file() and not item.is_symlink():
                    output.write(item, item.relative_to(found.parent))
        return result(f"Created {target}", state="coding", path=str(target))

    def open(self, query: str) -> dict:
        if query.casefold() in {"code", "vscode"}:
            editor = self.settings.data["editor"]
            executable = shutil.which(editor)
            if not executable:
                raise ValueError("VS Code não está no PATH. Configure o caminho do editor em ~/.scar/settings.json.")
            if os.name == "nt" and executable.lower().endswith((".cmd", ".bat")):
                subprocess.Popen(["cmd.exe", "/c", executable])
            else:
                subprocess.Popen([executable])
            return result("Opened VS Code.")
        if query.casefold() in {"terminal", "shell"}:
            subprocess.Popen(["powershell"] if os.name == "nt" else [os.environ.get("SHELL", "/bin/sh")])
            return result("Opened terminal.")
        if re.fullmatch(r"[A-Za-z][A-Za-z0-9._-]*", query):
            executable = shutil.which(query)
            if executable:
                subprocess.Popen([executable])
                return result(f"Opened {query}.")
        found = self.resolve(query)
        if isinstance(found, dict):
            return found
        open_path(found)
        return result(f"Opened {found}.", opened_path=str(found))

    def organize(self, confirmed: bool = False) -> dict:
        folder = self.settings.allowed(Path(self.settings.data["directories"]["downloads"]))
        groups = {"Images": {".png", ".jpg", ".jpeg", ".gif", ".webp"},
                  "Archives": {".zip", ".tar", ".gz", ".rar", ".7z"},
                  "Installers": {".exe", ".msi", ".dmg", ".pkg"},
                  "Docs": {".pdf", ".docx", ".txt", ".csv", ".xlsx", ".md"}}
        files = [(p, name) for p in folder.iterdir() if p.is_file()
                 for name, extensions in groups.items() if p.suffix.lower() in extensions]
        if not confirmed:
            return self.state.confirm(f"Move {len(files)} loose files into type folders?", {"op": "organize"})
        from uuid import uuid4
        batch = uuid4().hex
        journal = getattr(self, "move_journal", None)
        for path, name in files:
            if path.is_symlink():
                continue
            destination = self.settings.allowed(folder / name)
            destination.mkdir(exist_ok=True)
            target = unique_path(destination / path.name)
            if journal:
                journal.move(path, target, batch)
            else:
                shutil.move(str(path), str(target))
        return result(f"Organized {len(files)} files.", state="coding")

    def status(self) -> dict:
        disk = psutil.disk_usage(str(Path.home().anchor))
        return result(f"CPU {psutil.cpu_percent(interval=0.1):.0f}% · RAM {psutil.virtual_memory().percent:.0f}% · Disk {disk.percent:.0f}%",
                      stats={"cpu": psutil.cpu_percent(), "ram": psutil.virtual_memory().percent, "disk": disk.percent})

    def largest(self, query: str) -> dict:
        found = self.resolve(query, kind="dir")
        if isinstance(found, dict):
            return found
        if self.settings.index is not None:
            return result(f"Largest files in {found}", items=self.settings.index.largest(found), state="thinking")
        files = []
        for root, dirs, names in os.walk(found, followlinks=False):
            dirs[:] = [name for name in dirs if not (Path(root) / name).is_symlink()]
            for name in names:
                path = Path(root) / name
                try:
                    files.append((path.stat().st_size, str(path)))
                except OSError:
                    pass
        files.sort(reverse=True)
        return result(f"Largest files in {found}", items=[{"path": p, "bytes": size} for size, p in files[:10]], state="thinking")

    def clean(self, kind: str) -> dict:
        folder = Path(tempfile.gettempdir()) if kind == "temp" else Path.home() / ".cache"
        # Explicitly allow only these fixed cleanup roots.
        if kind not in {"temp", "cache"}:
            raise ValueError("Use clean temp or clean cache.")
        if not folder.is_dir():
            raise ValueError(f"Folder does not exist: {folder}")
        return self.state.confirm(f"Delete contents of {folder}?", {"op": "clean", "folder": str(folder)})

    def batch_rename(self, query: str, confirmed: bool = False) -> dict:
        found = self.resolve(query, kind="dir")
        if isinstance(found, dict):
            return found
        changes = [(p, re.sub(r"\s+", "-", p.name.lower())) for p in found.iterdir() if p.is_file()]
        changes = [(p, name) for p, name in changes if name != p.name]
        if not confirmed:
            return self.state.confirm(f"Rename {len(changes)} files in {found}?", {"op": "rename", "folder": str(found)})
        from uuid import uuid4
        batch = uuid4().hex
        journal = getattr(self, "move_journal", None)
        for path, name in changes:
            if path.is_symlink():
                continue
            target = unique_path(path.with_name(name))
            if journal:
                journal.move(path, target, batch)
            else:
                path.rename(target)
        return result(f"Renamed {len(changes)} files.", state="coding")

    def watch(self, query: str) -> dict:
        path = Path(query).expanduser().resolve()
        if not path.is_dir():
            raise ValueError("Folder does not exist.")
        watched = self.settings.data["watched"]
        if str(path) not in watched:
            watched.append(str(path))
            self.settings.save()
            if self.settings.index is not None:
                self.settings.index.add_root(path)
        return result(f"Watching {path}.")

    def ports(self) -> dict:
        unique = {}
        for conn in psutil.net_connections(kind="inet"):
            if conn.status == psutil.CONN_LISTEN and conn.laddr:
                try:
                    name = psutil.Process(conn.pid).name() if conn.pid else "unknown"
                except (psutil.Error, PermissionError):
                    name = "unknown"
                unique[(conn.laddr.port, conn.pid)] = {"port": conn.laddr.port, "pid": conn.pid, "process": name}
        items = list(unique.values())
        return result(f"{len(items)} listening ports", items=sorted(items, key=lambda p: p["port"]))

    def kill(self, query: str) -> dict:
        candidates = []
        if query.isdigit():
            candidates = [c.pid for c in psutil.net_connections(kind="inet") if c.laddr and c.laddr.port == int(query) and c.pid]
        else:
            candidates = [p.pid for p in psutil.process_iter(["name"]) if p.info["name"] and query.casefold() in p.info["name"].casefold()]
        candidates = list(dict.fromkeys(candidates))
        if not candidates:
            raise ValueError("No matching process.")
        if len(candidates) > 1:
            return result("Multiple processes found. Use a port or a more specific name.", items=candidates, state="thinking")
        proc = psutil.Process(candidates[0])
        if proc.pid == os.getpid():
            raise ValueError("Scar cannot terminate itself.")
        return self.state.confirm(f"Terminate {proc.name()} (PID {proc.pid})?", {"op": "kill", "pid": proc.pid})

    def git_command(self, args: list[str]) -> dict:
        repo = self.projects.active_path()
        if not args:
            raise ValueError("Enter a Git subcommand, such as git status.")
        # Git's directory overrides would make the displayed active project misleading.
        if any(arg == "-C" or arg.startswith("-C") and len(arg) > 2 or
               arg == "--git-dir" or arg.startswith("--git-dir=") or
               arg == "--work-tree" or arg.startswith("--work-tree=") for arg in args):
            raise ValueError("Git directory overrides are not supported. Select the project in Projects.")
        if args[0].startswith("-") or any(arg == "--output" or arg.startswith("--output=") for arg in args):
            raise ValueError("Git global overrides and arbitrary output files are not supported.")
        if args == ["pull"]:
            return self.state.confirm(f"Run git pull --ff-only in {repo}?",
                                      {"op": "git_pull", "folder": str(repo)})
        if args[0] == "commit" and (len(args) == 1 or len(args) == 3 and args[1] in {"--message", "-m"}):
            plan = git_commit.plan(repo, args[2] if len(args) == 3 else None)
            preview = self.state.confirm(f"Create local commit: {plan['message']}?",
                                         {"op": "git_commit", "plan": plan})
            preview["items"] = plan["files"]
            if plan["skipped"]:
                preview["output"] = "Excluded sensitive paths: " + ", ".join(plan["skipped"])
            return preview
        if args == ["push"] and not run(["git","remote"],cwd=repo):
            raise ValueError("No Git remote is configured.")
        readonly = {"status","diff","log","show","rev-parse","ls-files"}
        if args[0] not in readonly and args != ["branch"] and args != ["remote"]:
            return self.state.confirm("Run git "+ " ".join(args)+" in "+str(repo)+"?", {"op":"git_command","folder":str(repo),"args":args})
        output = run(["git", *args], cwd=repo, timeout=30)
        return result(output or "Git command completed successfully.", state="coding")

    def developer_status(self) -> dict:
        items = []
        with self.projects.lock:
            registered = list(self.projects.projects)[:30]
        for project in registered:
            path = Path(project["path"])
            try:
                from .projects import git_status
                valid, detail = git_status(path)
                if not valid:
                    raise ValueError(detail)
                output = run(["git", "status", "--porcelain", "--branch"], cwd=path, timeout=5)
                lines = output.splitlines()
                label = lines[0] if lines else "unknown branch"
                items.append({"text": project["name"] + " · " + label + " · " + str(max(0,len(lines)-1)) + " changed paths", "at": str(path)})
            except (OSError, ValueError) as exc:
                items.append({"text": project["name"] + " · " + str(exc), "at": str(path)})
        return result(f"{len(items)} registered projects", items=items)

    def new(self, kind: str, name: str) -> dict:
        if kind not in {"python","go","rust","javascript"}:
            raise ValueError("Supported project types: python, go, rust, javascript.")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", name):
            raise ValueError("Use a simple project name with letters, numbers, dashes, or underscores.")
        root = self.settings.allowed(Path(self.settings.data["directories"]["projects"]))
        root.mkdir(parents=True, exist_ok=True)
        target = root / name
        if target.exists():
            raise ValueError("Project already exists.")
        if kind == "python":
            if not shutil.which("uv"):
                raise ValueError("uv is not on PATH.")
            run(["uv", "init", str(target)], timeout=30)
            (target / "tests").mkdir(exist_ok=True)
        else:
            target.mkdir()
            if kind == "go":
                (target/"go.mod").write_text(f"module {name}\n\ngo 1.22\n",encoding="utf-8")
                (target/"main.go").write_text('package main\n\nimport "fmt"\n\nfunc main() { fmt.Println("Hello") }\n',encoding="utf-8")
            elif kind == "rust":
                (target/"src").mkdir()
                (target/"Cargo.toml").write_text(f'[package]\nname = "{name.lower()}"\nversion = "0.1.0"\nedition = "2021"\n',encoding="utf-8")
                (target/"src"/"main.rs").write_text('fn main() { println!("Hello"); }\n',encoding="utf-8")
            else:
                (target/"package.json").write_text(json.dumps({"name":name.lower(),"version":"0.1.0","private":True,"scripts":{"start":"node index.js","test":"node --test"}},indent=2)+"\n",encoding="utf-8")
                (target/"index.js").write_text('console.log("Hello");\n',encoding="utf-8")
        return result(f"Created {target}", state="coding", path=str(target))

    def password(self, length: int) -> dict:
        if not 12 <= length <= 128:
            raise ValueError("Password length must be 12–128.")
        alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!@#$%^&*_-+="
        password = "".join(secrets.choice(alphabet) for _ in range(length))
        import pyperclip
        pyperclip.copy(password)
        return result(f"Copied a {length}-character password to clipboard.")

    def clip(self, operation: str) -> dict:
        import pyperclip
        value = pyperclip.paste()
        with self.state.lock:
            if value and (not self.state.data["clipboard"] or self.state.data["clipboard"][0] != value):
                self.state.data["clipboard"] = [value] + self.state.data["clipboard"][:19]
                self.state.persist()
        if not operation:
            return result("Clipboard history", items=self.state.data["clipboard"])
        if operation == "json":
            try:
                output = json.dumps(json.loads(value), indent=2, ensure_ascii=False)
            except json.JSONDecodeError as exc:
                raise ValueError("A área de transferência não contém JSON válido.") from exc
        elif operation == "oneline":
            output = " ".join(value.splitlines())
        elif operation == "base64 encode":
            output = base64.b64encode(value.encode()).decode()
        elif operation == "base64 decode":
            output = base64.b64decode(value, validate=True).decode()
        else:
            raise ValueError("Use clip json, clip oneline, clip base64 encode, or clip base64 decode.")
        pyperclip.copy(output)
        return result("Transformed clipboard and copied result.", output=output)

    def qr(self, value: str) -> dict:
        import qrcode
        image = qrcode.make(value)
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        return result("QR code", image="data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode())

    def convert(self, query: str, fmt: str) -> dict:
        found = self.resolve(query, kind="file")
        if isinstance(found, dict):
            return found
        fmt = fmt.lower().lstrip(".")
        source = found.suffix.lower().lstrip(".")
        allowed = (source in {"png", "jpg", "jpeg"} and fmt in {"png", "jpg", "jpeg"}) or (source == "csv" and fmt in {"json", "xlsx"}) or (source in {"json", "xlsx"} and fmt == "csv")
        if not allowed:
            raise ValueError("Conversions: PNG/JPG/JPEG, CSV→JSON/XLSX, JSON/XLSX→CSV.")
        target = unique_path(found.with_suffix("." + fmt))
        if source in {"png", "jpg", "jpeg"}:
            from PIL import Image
            with Image.open(found) as image:
                image.convert("RGB" if fmt in {"jpg", "jpeg"} else "RGBA").save(target)
        elif source == "csv":
            with found.open(newline="", encoding="utf-8-sig") as stream:
                rows = list(csv.DictReader(stream))
            if fmt == "json":
                target.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
            else:
                from openpyxl import Workbook
                book = Workbook()
                sheet = book.active
                headers = list(rows[0]) if rows else []
                sheet.append(headers)
                for row in rows:
                    sheet.append([row.get(key) for key in headers])
                book.save(target)
        else:
            if source == "json":
                rows = json.loads(found.read_text(encoding="utf-8"))
                if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
                    raise ValueError("JSON must contain an array of objects.")
                headers = list(dict.fromkeys(key for row in rows for key in row))
            else:
                from openpyxl import load_workbook
                sheet = load_workbook(found, read_only=True, data_only=True).active
                values = sheet.values
                headers = [str(v or "") for v in next(values, [])]
                rows = [dict(zip(headers, row)) for row in values]
            with target.open("w", newline="", encoding="utf-8") as stream:
                writer = csv.DictWriter(stream, fieldnames=headers)
                writer.writeheader()
                writer.writerows(rows)
        return result(f"Converted to {target}", state="coding", path=str(target))

    def note(self, text: str) -> dict:
        with self.state.lock:
            from uuid import uuid4
            self.state.data["notes"].insert(0, {"id": uuid4().hex, "text": text, "at": datetime.now().isoformat(timespec="seconds")})
            self.state.data["notes"] = self.state.data["notes"][:200]
            self.state.persist()
        return result("Note saved.")

    def remind(self, duration: str, text: str) -> dict:
        match = re.fullmatch(r"(\d+)(s|m|h)", duration.lower())
        if not match:
            raise ValueError("Use a duration such as 30s, 10m, or 1h.")
        seconds = int(match[1]) * {"s": 1, "m": 60, "h": 3600}[match[2]]
        if not 1 <= seconds <= 86400:
            raise ValueError("Timer must be between 1 second and 24 hours.")
        if getattr(self, 'automations', None):
            import time
            self.automations.save(text[:100], 'notify', text, 'once', str(time.time() + seconds), enabled=True)
            return result(f"Persistent reminder set for {duration}: {text}")
        timer = threading.Timer(seconds, lambda: self.state.event("timer", text))
        timer.daemon = True
        timer.start()
        return result(f"Reminder set for {duration}: {text}")

    def web(self, kind: str, query: str) -> dict:
        bases = {"google": "https://www.google.com/search?q=", "search": "https://www.google.com/search?q=",
                 "yt": "https://www.youtube.com/results?search_query=", "gh": "https://github.com/search?q="}
        url = bases[kind] + quote_plus(query)
        webbrowser.open(url)
        return result(f"Opened {kind} search for {query}.", url=url)

    def docs(self, library: str) -> dict:
        url = DOCS.get(library.casefold())
        if not url:
            raise ValueError("Known docs: " + ", ".join(sorted(DOCS)))
        webbrowser.open(url)
        return result(f"Opened {library} docs.", url=url)

    def ip(self) -> dict:
        local = socket.gethostbyname(socket.gethostname())
        try:
            public = urlopen("https://api.ipify.org", timeout=3).read(64).decode()
        except Exception:
            public = "unavailable"
        return result(f"Local IP: {local} · Public IP: {public}")

    def notes(self) -> dict:
        return result("Notas salvas", items=self.state.data.get("notes", [])[:20])

    def find_files(self, query: str) -> dict:
        matches = self.settings.find(query)
        if not matches and self.settings.index is not None and "/" not in query and "\\" not in query and len(query.strip())>=3:
            matches = self.settings.index.search(query, fuzzy=True)
        return result(f"{len(matches)} resultados", items=[str(path) for path in matches], state="thinking")

    def calculate(self, expression: str) -> dict:
        import ast
        import operator
        operators = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
                     ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv,
                     ast.Mod: operator.mod, ast.Pow: operator.pow}
        def evaluate(node):
            if isinstance(node, ast.Constant) and type(node.value) in (int, float): return node.value
            if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
                return evaluate(node.operand) * (-1 if isinstance(node.op, ast.USub) else 1)
            if isinstance(node, ast.BinOp) and type(node.op) in operators:
                left, right = evaluate(node.left), evaluate(node.right)
                if abs(left) > 1e12 or abs(right) > 1e12 or (isinstance(node.op, ast.Pow) and abs(right) > 12):
                    raise ValueError("Cálculo muito grande.")
                return operators[type(node.op)](left, right)
            raise ValueError("Use apenas números e operações + - * / // % **.")
        if len(expression) > 100: raise ValueError("Expressão muito longa.")
        return result(str(evaluate(ast.parse(expression, mode="eval").body)))

    def hash_file(self, query: str) -> dict:
        import hashlib
        found = self.resolve(query, kind="file")
        if isinstance(found, dict): return found
        digest = hashlib.sha256()
        with found.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        return result(f"SHA-256: {digest.hexdigest()}")

    def ping(self, host: str) -> dict:
        if not re.fullmatch(r"[A-Za-z0-9.:-]{1,253}", host):
            raise ValueError("Invalid host name.")
        args = ["ping", "-n" if os.name == "nt" else "-c", "1", host]
        completed = subprocess.run(args, capture_output=True, text=True,
                                   encoding="oem" if os.name == "nt" else "utf-8",
                                   errors="replace", timeout=8, shell=False)
        output = (completed.stdout + completed.stderr).strip()
        if completed.returncode:
            raise ValueError(output or "Host indisponível.")
        return result(output, state="thinking")

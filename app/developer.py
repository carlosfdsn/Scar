"""Developer utilities with approved local process execution."""
from __future__ import annotations
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path


def python_executable():
    value=shutil.which("python") if getattr(sys,"frozen",False) else sys.executable
    if not value:
        raise ValueError("Python is unavailable.")
    return value


def test_command(path):
    path=Path(path)
    if (path/"pyproject.toml").exists() or (path/"tests").is_dir() and any((path/"tests").glob("test_*.py")):
        uv=shutil.which("uv")
        return [uv,"run","python","-m","pytest","-q"] if uv else [python_executable(),"-m","pytest","-q"]
    if (path/"go.mod").exists():
        return ["go","test","./..."]
    if (path/"Cargo.toml").exists():
        return ["cargo","test"]
    if (path/"package.json").exists():
        npm=shutil.which("npm")
        if not npm:
            raise ValueError("npm is unavailable.")
        return [npm,"test"]
    raise ValueError("No supported test manifest found.")


def run_tests(path):
    command=test_command(path)
    try:
        result=subprocess.run(command,cwd=path,shell=False,stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding="utf-8",errors="replace",timeout=180,
                              env={**os.environ,"CI":"true"})
    except subprocess.TimeoutExpired as exc:
        raise ValueError("Tests timed out after 180 seconds.") from exc
    return {"ok":result.returncode==0,"message":f"Test exit code: {result.returncode}",
            "output":result.stdout[-12000:], "state":"coding"}


def dependencies(path):
    import json
    try:
        import tomllib
    except ImportError:
        return []
    path=Path(path)
    result=[]
    py=path/"pyproject.toml"
    if py.is_file():
        details=tomllib.loads(py.read_text(encoding="utf-8")).get("project",{})
        result.extend(str(item) for item in details.get("dependencies",[]))
    js=path/"package.json"
    if js.is_file():
        details=json.loads(js.read_text(encoding="utf-8"))
        result.extend(f"{k} {v}" for group in ("dependencies","devDependencies") for k,v in details.get(group,{}).items())
    cargo=path/"Cargo.toml"
    if cargo.is_file():
        details=tomllib.loads(cargo.read_text(encoding="utf-8"))
        result.extend(f"{k} {v}" for k,v in details.get("dependencies",{}).items())
    go=path/"go.mod"
    if go.is_file():
        result.extend(line.strip() for line in go.read_text(encoding="utf-8").splitlines() if line.strip() and not line.strip().startswith(("module ","go ","//",")","require (")))
    return result[:200]


class Servers:
    def __init__(self):
        self.lock=threading.RLock()
        self.processes={}

    def start(self,path,kind,port):
        if kind not in {"static","python"} or not 1024<=port<=65535:
            raise ValueError("Use static or python and an unprivileged port 1024–65535.")
        path=Path(path)
        if kind=="python" and not (path/"main.py").is_file():
            raise ValueError("Python preset requires main.py with a FastAPI app.")
        argv=[python_executable(),"-m","http.server",str(port),"--bind","127.0.0.1"] if kind=="static" else [python_executable(),"-m","uvicorn","main:app","--host","127.0.0.1","--port",str(port)]
        with self.lock:
            if any(item["port"]==port and item["process"].poll() is None for item in self.processes.values()):
                raise ValueError("Scar already manages a server on this port.")
            process=subprocess.Popen(argv,cwd=path,shell=False,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            self.processes[process.pid]={"process":process,"path":str(path),"port":port,"kind":kind}
            return process.pid

    def list(self):
        with self.lock:
            return [{"pid":pid,"path":item["path"],"port":item["port"],"kind":item["kind"],
                     "running":item["process"].poll() is None} for pid,item in self.processes.items()]

    def stop(self,pid):
        with self.lock:
            item=self.processes.get(pid)
            if not item:
                raise ValueError("Server PID is not managed by Scar.")
            process=item["process"]
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill();process.wait(timeout=5)

    def close(self):
        for item in self.list():
            self.stop(item["pid"])

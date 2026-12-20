"""Runs only reviewed generated components in a disposable build directory.

This is workspace/process isolation, NOT an OS sandbox for hostile code.
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path


def environment(work):
    env = {k: v for k, v in os.environ.items() if k.upper() in {"PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT", "SYSTEMDRIVE"}}
    scratch = Path(work) / ".runtime"
    scratch.mkdir(exist_ok=True)
    env.update(TEMP=str(scratch), TMP=str(scratch), TMPDIR=str(scratch), HOME=str(scratch), USERPROFILE=str(scratch), GOCACHE=str(Path(work).parent / ".compiler-cache"), GOPATH=str(scratch / "go-path"), GOPROXY="off", GOSUMDB="off", GOTOOLCHAIN="local", GOENV="off", GOWORK="off", CGO_ENABLED="0", PYTHONUTF8="1", PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1", PORT="0")
    return env


def command(args, work, timeout=90):
    result = subprocess.run(args, cwd=work, env=environment(work), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    log = result.stdout.decode("utf-8", errors="replace")[-12000:]
    if result.returncode:
        raise ValueError(f"Falha ({result.returncode}): {args[0]}\n{log}")
    return {"command": [str(a) for a in args], "code": result.returncode, "output": log}


def request(address, endpoint, method="GET", body=None, expected=200):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(address + endpoint, data=data, method=method, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as response:
            code, raw = response.status, response.read()
    except urllib.error.HTTPError as exc:
        code, raw = exc.code, exc.read()
    if code != expected:
        raise ValueError(f"Aceitação HTTP: {method} {endpoint}: {code} != {expected}: {raw[:300]!r}")
    return json.loads(raw) if raw.startswith((b"{", b"[")) else raw.decode()


def verify(work, spec):
    work = Path(work)
    logs = []
    if spec["language"] == "go":
        if not shutil.which("go"):
            raise ValueError("Go não encontrado. Instale a ferramenta manualmente e retome a tarefa.")
        logs.append(command(["go", "version"], work))
        # Deterministic formatting is the only automatic source repair.
        logs.append(command(["gofmt", "-w", "main.go", "main_test.go"], work))
        logs.append(command(["go", "test", "-count=1", "./..."], work, 120))
        binary = work / ("app.exe" if os.name == "nt" else "app")
        logs.append(command(["go", "build", "-o", str(binary), "."], work, 120))
        args = [str(binary)]
    else:
        logs.append(command([sys.executable, "-I", "-m", "py_compile", "main.py"], work))
        args = [sys.executable, "-I", "main.py"]
    output = work / ".runtime" / "server.log"
    with output.open("w+b") as stream:
        process = subprocess.Popen(args, cwd=work, env=environment(work), stdin=subprocess.DEVNULL, stdout=stream, stderr=stream, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            import re
            address = None
            for _ in range(100):
                stream.seek(0)
                match = re.search(rb"http://127\.0\.0\.1:\d+", stream.read())
                if match:
                    address = match[0].decode()
                    break
                if process.poll() is not None:
                    raise ValueError("A API encerrou antes de iniciar.")
                time.sleep(.05)
            if not address:
                raise ValueError("A API não iniciou no prazo.")
            endpoint = spec["endpoint"]
            if request(address, endpoint) != []:
                raise ValueError("Coleção inicial não está vazia.")
            sample = {f["name"]: {"string": "Teste real", "number": 17.5, "boolean": True}[f["type"]] for f in spec["fields"]}
            created = request(address, endpoint, "POST", sample, 201)
            if created.get("id") != 1 or any(created.get(k) != v for k, v in sample.items()):
                raise ValueError("A API não preservou os campos.")
            if request(address, endpoint) != [created]:
                raise ValueError("A listagem não recuperou a inclusão.")
            request(address, endpoint, "POST", {"unknown": 1}, 400)
            for f in spec["fields"]:
                wrong = dict(sample, **{f["name"]: []})
                request(address, endpoint, "POST", wrong, 400)
                if f["required"]:
                    missing = dict(sample)
                    del missing[f["name"]]
                    request(address, endpoint, "POST", missing, 400)
            for f in spec["filters"]:
                from urllib.parse import urlencode
                value = str(sample[f]).lower() if isinstance(sample[f], bool) else str(sample[f])
                if request(address, endpoint + '?' + urlencode({f: value})) != [created]:
                    raise ValueError("Filtro não recuperou registro.")
                if request(address, endpoint + '?' + urlencode({f: 'ausente'})) != []:
                    raise ValueError("Filtro ignorado.")
            request(address, endpoint, "DELETE", expected=405)
            logs.append({"command": ["acceptance-http"], "code": 0, "output": "API real: criação, listagem, tipos, obrigatórios, filtros e métodos passaram."})
            if not shutil.which("node"):
                raise ValueError("Node é necessário para verificar o consumidor JavaScript.")
            consumer = Path(__file__).resolve().parent.parent / "scripts" / "verify-consumer.mjs"
            logs.append(command(["node", str(consumer), address, str(work / "requirements.json")], work, 20))
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
    return logs

"""Confirmed text edits with diff, stale-file checks and one-step undo."""
from __future__ import annotations

import difflib
import hashlib
import json
import os
import tempfile
from pathlib import Path
from uuid import uuid4

from .config import DATA_DIR

TEXT_NAMES = {".gitignore", ".gitattributes", ".editorconfig", ".env.example", "Dockerfile", "Makefile", "LICENSE", "Procfile"}
SKIP_FOLDERS = {".git", ".venv", "node_modules", "__pycache__", "dist", "build"}
EXTENSIONS = {".py", ".js", ".jsx", ".ts", ".tsx", ".json", ".md", ".txt", ".html", ".css", ".toml", ".yaml", ".yml", ".sql", ".sh", ".ps1", ".go", ".rs", ".java", ".c", ".h", ".cpp", ".cs", ".rb", ".php", ".lua"}
MAX_BYTES = 400_000


def resolve_file(engine, name: str) -> Path:
    if not name.strip():
        raise ValueError("Use /edit <arquivo>.")
    candidate = Path(name.strip().strip('"')).expanduser()
    active = None
    try:
        active = engine.projects.active_path().resolve()
    except (AttributeError, ValueError):
        pass
    if not candidate.is_absolute():
        if active is None:
            raise ValueError("Informe o caminho completo de uma pasta configurada ou selecione um projeto.")
        candidate = active / candidate
    target = candidate.resolve()
    if not (active and (target == active or active in target.parents)):
        engine.settings.allowed(target)
    if candidate.is_symlink() or (target.suffix.lower() not in EXTENSIONS and target.name not in TEXT_NAMES) or not target.is_file():
        raise ValueError("Escolha um arquivo de código ou texto existente.")
    if target.stat().st_size > MAX_BYTES:
        raise ValueError("Arquivo grande demais para edição direta (limite de 400 KB).")
    return target


def roots(engine) -> list[dict]:
    found = []
    seen = set()
    try:
        active = engine.projects.active_path().resolve()
        found.append({"name": "Projeto ativo", "path": str(active)})
        seen.add(active)
    except (AttributeError, ValueError):
        pass
    for name, value in engine.settings.data["directories"].items():
        path = Path(value).expanduser().resolve()
        if path.is_dir() and path not in seen:
            found.append({"name": name.capitalize(), "path": str(path)})
            seen.add(path)
    for value in engine.settings.data.get("watched", []):
        path = Path(value).expanduser().resolve()
        if path.is_dir() and path not in seen:
            found.append({"name": path.name, "path": str(path)})
            seen.add(path)
    return found


def browse(engine, name: str = "") -> dict:
    available = roots(engine)
    if not available:
        return {"roots": [], "path": "", "parent": None, "directories": [], "files": []}
    folder = Path(name).expanduser().resolve() if name else Path(available[0]["path"])
    if not folder.is_dir() or folder.is_symlink():
        raise ValueError("Pasta inválida.")
    active = None
    try:
        active = engine.projects.active_path().resolve()
    except (AttributeError, ValueError):
        pass
    if not (active and (folder == active or active in folder.parents)):
        engine.settings.allowed(folder)
    entries = sorted(folder.iterdir(), key=lambda path: (not path.is_dir(), path.name.casefold()))
    directories, files = [], []
    for entry in entries[:800]:
        try:
            if entry.is_symlink():
                continue
            if entry.is_dir() and entry.name not in SKIP_FOLDERS:
                directories.append({"name": entry.name, "path": str(entry)})
            elif entry.is_file() and (entry.suffix.lower() in EXTENSIONS or entry.name in TEXT_NAMES):
                if entry.stat().st_size <= MAX_BYTES:
                    files.append({"name": entry.name, "path": str(entry)})
        except OSError:
            continue
    parent = folder.parent
    permitted_parent = None
    if active and (parent == active or active in parent.parents):
        permitted_parent = str(parent)
    else:
        try:
            engine.settings.allowed(parent)
            permitted_parent = str(parent)
        except ValueError:
            pass
    return {"roots": available, "path": str(folder), "parent": permitted_parent,
            "directories": directories, "files": files}


def read(engine, name: str) -> dict:
    path = resolve_file(engine, name)
    raw = path.read_bytes()
    try:
        content = raw.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ValueError("A edição direta aceita arquivos UTF-8.") from error
    return {"path": str(path), "content": content, "sha256": hashlib.sha256(raw).hexdigest()}


def preview(engine, name: str, content: str, expected: str) -> dict:
    if len(content.encode("utf-8")) > MAX_BYTES:
        raise ValueError("Novo conteúdo excede 400 KB.")
    original = read(engine, name)
    if original["sha256"] != expected:
        raise ValueError("O arquivo mudou desde que foi aberto. Reabra antes de editar.")
    if original["content"] == content:
        raise ValueError("Nenhuma alteração para salvar.")
    diff = "".join(difflib.unified_diff(original["content"].splitlines(keepends=True), content.splitlines(keepends=True), fromfile=original["path"], tofile=original["path"] + " (novo)"))
    response = engine.state.confirm("Aplicar esta edição ao arquivo?", {"op": "edit_file", "path": original["path"], "content": content, "sha256": expected})
    response["output"] = diff[:50_000]
    return response


def apply(engine, action: dict) -> dict:
    current = read(engine, action["path"])
    if current["sha256"] != action["sha256"]:
        raise ValueError("O arquivo mudou após a prévia. Reabra antes de editar.")
    backup_dir = DATA_DIR / "edit-backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup = backup_dir / (uuid4().hex + ".bak")
    backup.write_bytes(Path(current["path"]).read_bytes())
    path = Path(current["path"])
    descriptor, temporary = tempfile.mkstemp(prefix=".scar-edit-", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as file:
            file.write(action["content"].encode("utf-8"))
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    journal = backup_dir / "latest.json"
    journal.write_text(json.dumps({"path": str(path), "backup": str(backup), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}), encoding="utf-8")
    return {"ok": True, "message": f"Arquivo salvo: {path}. Use /edit undo para desfazer.", "state": "coding"}


def undo(engine) -> dict:
    journal = DATA_DIR / "edit-backups" / "latest.json"
    if not journal.is_file():
        raise ValueError("Não há edição recente para desfazer.")
    item = json.loads(journal.read_text(encoding="utf-8"))
    current = read(engine, item["path"])
    if current["sha256"] != item["sha256"]:
        raise ValueError("O arquivo mudou desde a edição; desfazer agora poderia perder alterações.")
    return engine.state.confirm("Desfazer a última edição de arquivo?", {"op": "undo_edit", **item})


def apply_undo(engine, action: dict) -> dict:
    current = read(engine, action["path"])
    if current["sha256"] != action["sha256"]:
        raise ValueError("O arquivo mudou desde a confirmação.")
    path = Path(action["path"])
    backup = Path(action["backup"])
    if backup.parent != DATA_DIR / "edit-backups" or not backup.is_file():
        raise ValueError("Backup não encontrado.")
    descriptor, temporary = tempfile.mkstemp(prefix=".scar-undo-", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as file:
            file.write(backup.read_bytes())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    (DATA_DIR / "edit-backups" / "latest.json").unlink(missing_ok=True)
    return {"ok": True, "message": f"Edição desfeita: {path}", "state": "coding"}

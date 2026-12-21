"""Inspect one configured local file without executing it."""
from __future__ import annotations

import ast
import json
import re

from app.actions import result
from app.locale import current_language
from . import skill


@skill("inspect")
def inspect_file(query: str, engine) -> dict:
    if not query.strip():
        raise ValueError("Use /inspect <arquivo>." if current_language() == "pt" else "Use /inspect <file>.")
    matches = engine.settings.find(query, kind="file")
    if not matches:
        raise ValueError("Arquivo não encontrado nas pastas configuradas." if current_language() == "pt" else "File not found in configured folders.")
    if len(matches) > 1:
        return result("Vários arquivos encontrados. Informe o caminho completo." if current_language() == "pt" else "Several files found. Use a full path.", options=[str(path) for path in matches])
    path = engine.settings.allowed(matches[0])
    stat = path.stat()
    pt = current_language() == "pt"
    items = [f"{'Caminho' if pt else 'Path'}: {path}",
             f"{'Tamanho' if pt else 'Size'}: {stat.st_size:,} bytes",
             f"{'Tipo' if pt else 'Type'}: {path.suffix.lower() or ('sem extensão' if pt else 'no extension')}"]
    if stat.st_size <= 1_000_000 and path.suffix.lower() in {".py", ".md", ".json"}:
        text = path.read_text(encoding="utf-8", errors="replace")
        if path.suffix.lower() == ".py":
            try:
                tree = ast.parse(text)
                classes = [node.name for node in tree.body if isinstance(node, ast.ClassDef)]
                functions = [node.name for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))]
                imports = sorted({alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names} |
                                 {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module})
                if classes: items.append(("Classes: " if pt else "Classes: ") + ", ".join(classes[:20]))
                if functions: items.append(("Funções: " if pt else "Functions: ") + ", ".join(functions[:20]))
                if imports: items.append("Imports: " + ", ".join(imports[:20]))
            except SyntaxError:
                items.append("Python com erro de sintaxe." if pt else "Python syntax error.")
        elif path.suffix.lower() == ".md":
            headings = re.findall(r"(?m)^#{1,3}\s+(.+)$", text)
            if headings: items.append(("Seções: " if pt else "Sections: ") + ", ".join(headings[:20]))
        else:
            try:
                data = json.loads(text)
                if isinstance(data, dict): items.append(("Chaves: " if pt else "Keys: ") + ", ".join(map(str, list(data)[:20])))
                elif isinstance(data, list): items.append(f"{len(data)} " + ("itens" if pt else "items"))
            except ValueError:
                items.append("JSON inválido." if pt else "Invalid JSON.")
    return result("Inspeção do arquivo" if pt else "File inspection", items=items, state="thinking")

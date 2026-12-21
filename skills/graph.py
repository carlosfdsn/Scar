"""Deterministic, source-linked Markdown and graph generation."""
from __future__ import annotations

import ast
import json
import os
import re
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from app.config import DATA_DIR
from app.obsidian_vault import export_vault
from app.progress import report
from . import skill
from .web import web

GRAPH_DIR = DATA_DIR / "graphs"
SKIP = {".git", ".venv", ".tmp", "node_modules", "__pycache__", "dist", "build"}


def label(value: str) -> str:
    return re.sub(r'[\[\]{}()"`<>]', '', value).replace('\n', ' ')[:90]


def save(name: str, markdown: str, nodes: list, edges: list, file_notes=None, project_info=None) -> dict:
    report("exporting_graph")
    GRAPH_DIR.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-z0-9-]+", "-", name.casefold()).strip("-")[:48] or "graph"
    filename = f"{slug}-{datetime.now():%Y%m%d-%H%M%S}-{uuid4().hex[:6]}.zip"
    path = GRAPH_DIR / filename
    note_count = export_vault(path, name, nodes, edges, markdown, file_notes=file_notes, project_info=project_info)
    return {"ok": True, "message": f"Vault Obsidian criado: {name} ({note_count} notas)", "state": "idea",
            "graph": {"nodes": nodes, "edges": edges}, "markdown": markdown,
            "download_url": f"/api/graphs/{filename}"}


def topic_graph(topic: str, engine) -> dict:
    prompts = [("what", "O que é", f"o que é {topic}"),
               ("use", "Para que é usado", f"para que serve {topic}"),
               ("how", "Como usar", f"como usar {topic} exemplo")]
    nodes = [{"id": "root", "label": topic, "type": "root"}]
    edges = []
    sections = []
    references = []
    for key, heading, question in prompts:
        report("graph_research", heading)
        response = web(question, engine)
        answer = response.get("message", "") if response.get("ok") and response.get("sources") else "Não encontrei uma fonte verificável para esta seção."
        nodes.append({"id": key, "label": heading, "type": "section", "detail": answer})
        edges.append({"source": "root", "target": key, "label": "explica"})
        for source in response.get("sources", [])[:2]:
            url = source["url"]
            if url not in references:
                references.append(url)
        sections.append((heading, answer, response.get("sources", [])[:2]))
    for index, url in enumerate(references[:6]):
        sid = f"src{index}"
        nodes.append({"id": sid, "label": url.split("/")[2], "type": "source", "url": url})
        for section_id, _, sources in [(p[0], heading, src) for p, (heading, _, src) in zip(prompts, sections)]:
            if any(s["url"] == url for s in sources):
                edges.append({"source": section_id, "target": sid, "label": "fonte"})
    lines = [f"# {topic}", "", "Grafo criado por regras e busca pública. Confira as fontes antes de usar as informações.", "", "```mermaid", "flowchart LR", f'  root["{label(topic)}"]']
    for key, heading, _ in prompts:
        lines += [f'  {key}["{heading}"]', f"  root --> {key}"]
    for index, url in enumerate(references[:6]):
        lines += [f'  src{index}["{label(url.split("/")[2])}"]']
    for edge in edges:
        if edge["target"].startswith("src"):
            lines.append(f'  {edge["source"]} --> {edge["target"]}')
    lines += ["```", ""]
    for heading, answer, sources in sections:
        lines += [f"## {heading}", "", answer, ""]
        for source in sources:
            lines.append(f'- Fonte: [{source["title"]}]({source["url"]})')
        lines.append("")
    return save(topic, "\n".join(lines), nodes, edges)


def folder_graph(folder: Path) -> dict:
    report("scanning_folder", folder.name)
    nodes = [{"id": "root", "label": folder.name, "type": "root"}]
    edges = []
    files = []
    directories = []
    for current, dirs, names in os.walk(folder, followlinks=False):
        relative = Path(current).relative_to(folder)
        if len(files) + len(directories) >= 2000:
            break
        dirs[:] = sorted(d for d in dirs if d not in SKIP and not (Path(current) / d).is_symlink())
        for name in sorted(dirs + names):
            path = Path(current) / name
            if path.is_symlink() or name in SKIP: continue
            if len(files) + len(directories) >= 2000: break
            rel = path.relative_to(folder)
            node_id = f"n{len(nodes)}" if len(nodes) < 70 else None
            kind = "folder" if path.is_dir() else "file"
            if node_id:
                nodes.append({"id": node_id, "label": name, "type": kind, "detail": str(rel)})
                parent = next((n["id"] for n in nodes if n.get("detail") == str(rel.parent)), "root") if rel.parent != Path('.') else "root"
                edges.append({"source": parent, "target": node_id, "label": "contém"})
            (directories if kind == "folder" else files).append((path, node_id, rel))
    insights = {}
    by_stem = {path.stem: node_id for path, node_id, _ in files}
    for path, node_id, rel in files[:2000]:
        details = []
        imported = set()
        try:
            content = path.read_text(encoding="utf-8", errors="replace")[:120_000]
            if path.suffix.lower() == ".py":
                tree = ast.parse(content)
                functions = [node.name for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))][:8]
                classes = [node.name for node in tree.body if isinstance(node, ast.ClassDef)][:8]
                if functions: details.append("Funções: " + ", ".join(functions))
                if classes: details.append("Classes: " + ", ".join(classes))
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import): imported.update(alias.name.split(".")[-1] for alias in node.names)
                    if isinstance(node, ast.ImportFrom) and node.module: imported.add(node.module.split(".")[-1])
            elif path.suffix.lower() in {".js", ".ts"}:
                functions = re.findall(r"(?:function|class)\s+([A-Za-z_$][\w$]*)", content)[:8]
                if functions: details.append("Componentes/funções: " + ", ".join(functions))
                imported.update(Path(name).stem for name in re.findall(r"from\s+['\"]([^'\"]+)['\"]", content))
        except (OSError, SyntaxError, UnicodeError):
            pass
        if details:
            insights[str(rel)] = "; ".join(details)
            if node_id:
                next(node for node in nodes if node["id"] == node_id)["detail"] = f"{rel} — {insights[str(rel)]}"
        for module in imported:
            target = by_stem.get(module)
            if node_id and target and target != node_id:
                edges.append({"source": node_id, "target": target, "label": "importa"})
    readme = next((path for path, _, rel in files if rel.parent == Path('.') and path.name.lower().startswith('readme')), None)
    description = "Projeto ou pasta de arquivos organizada em diretórios e documentos."
    usage = "Abra a pasta e consulte o README ou os arquivos principais."
    if readme:
        content = readme.read_text(encoding="utf-8", errors="replace")[:6000]
        paragraphs = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n\s*\n", content) if p.strip() and not p.lstrip().startswith(('#', '```', '- '))]
        if paragraphs: description = paragraphs[0][:450]
        commands = re.findall(r"```(?:bash|sh|powershell|shell)?\s*\n(.*?)```", content, re.S | re.I)
        if commands: usage = commands[0].strip()[:500]
    manifest = next((p for p, _, rel in files if rel.parent == Path('.') and p.name in {'pyproject.toml','package.json'}), None)
    technologies = []
    if manifest:
        technologies.append('Python' if manifest.name == 'pyproject.toml' else 'JavaScript/Node.js')
    extensions = {p.suffix.lower() for p, _, _ in files}
    if '.py' in extensions and 'Python' not in technologies: technologies.append('Python')
    if '.js' in extensions and 'JavaScript/Node.js' not in technologies: technologies.append('JavaScript')
    if '.html' in extensions: technologies.append('HTML')
    if '.css' in extensions: technologies.append('CSS')
    purpose = f"Contém {len(files)} arquivos e {len(directories)} pastas representados no grafo. Tecnologias detectadas: {', '.join(technologies) or 'não identificadas'}."
    lines = [f"# Mapa de {folder.name}", "", f"Pasta analisada: `{folder}`", "", "## O que é", "", description, "", "## Para que é utilizado", "", purpose, "", "## Como utilizar", "", usage, "", "## Grafo", "", "```mermaid", "flowchart TD", f'  root["{label(folder.name)}"]']
    for node in nodes[1:]:
        lines.append(f'  {node["id"]}["{label(node["label"])}"]')
    for edge in edges:
        lines.append(f'  {edge["source"]} --> {edge["target"]}')
    for edge in edges:
        if edge["label"] == "importa":
            lines.append(f'  {edge["source"]} -. importa .-> {edge["target"]}')
    lines += ["```", "", "## Arquivos e funções", ""]
    for path, _, rel in files[:2000]:
        explanation = {'.py':'código Python', '.js':'código JavaScript', '.md':'documentação', '.json':'dados ou configuração', '.toml':'configuração', '.html':'interface', '.css':'estilos'}.get(path.suffix.lower(), 'arquivo do projeto')
        extra = f" {insights[str(rel)]}." if str(rel) in insights else ""
        lines.append(f"- `{rel}` — {explanation}.{extra}")
    if len(nodes) >= 70: lines += ["", "A visualização interativa mostra até 70 elementos; o inventário Markdown lista os arquivos analisados."]
    if len(files) + len(directories) >= 2000: lines += ["", "A análise foi limitada a 2.000 itens para evitar travamentos."]
    role_by_suffix = {".py": "módulo Python", ".js": "módulo JavaScript", ".ts": "módulo TypeScript", ".md": "documento Markdown", ".json": "arquivo de dados ou configuração", ".toml": "arquivo de configuração", ".html": "página HTML", ".css": "folha de estilos", ".png": "imagem", ".jpg": "imagem", ".svg": "imagem vetorial"}
    file_notes = [{"id": node_id, "relative": str(rel), "kind": "folder", "role": "pasta do projeto", "insight": "Agrupa arquivos relacionados dentro do projeto."} for _, node_id, rel in directories]
    for path, _, rel in files:
        role = role_by_suffix.get(path.suffix.lower(), "arquivo do projeto")
        detail = insights.get(str(rel), "")
        file_notes.append({"id": _, "relative": str(rel), "kind": "file", "role": role,
                           "insight": detail or f"Identificado como {role}; consulte o conteúdo para determinar sua função específica.",
                           "usage": "Leia este documento para entender o projeto." if path.name.lower().startswith("readme") else "Abra no editor e siga as referências e funções indicadas."})
    return save(folder.name, "\n".join(lines), nodes, edges, file_notes=file_notes,
                project_info={"description": description, "purpose": purpose, "usage": usage})


@skill("create-graph")
def create_graph(query: str, engine) -> dict:
    if not query.strip(): raise ValueError("Use /create-graph <tema ou caminho de pasta>.")
    if len(query) > 300: raise ValueError("Tema ou caminho muito longo.")
    candidate = Path(query.strip().strip('"'))
    if candidate.is_absolute():
        folder = engine.settings.allowed(candidate)
        if not folder.is_dir(): raise ValueError("Informe uma pasta existente dentro dos diretórios configurados.")
        return folder_graph(folder)
    matches = engine.settings.find(query, kind="dir")
    if len(matches) == 1: return folder_graph(matches[0])
    if len(matches) > 1:
        return {"ok": True, "message": "Encontrei várias pastas. Use o caminho completo.", "options": [str(p) for p in matches], "state": "thinking"}
    return topic_graph(query.strip(), engine)

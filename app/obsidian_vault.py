"""Build a self-contained Obsidian vault with real internal note links."""
from __future__ import annotations

import hashlib
import re
import zipfile
from pathlib import Path, PurePosixPath


def slug(value: str) -> str:
    simple = re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")[:46] or "nota"
    return simple + "-" + hashlib.sha1(value.encode("utf-8")).hexdigest()[:7]


def note_ref(filename: str, title: str) -> str:
    stem = filename.removesuffix(".md")
    safe_title = title.replace("|", "-").replace("]", "")
    return f"[[Notas/{stem}|{safe_title}]]"


def export_vault(destination: Path, title: str, nodes: list[dict], edges: list[dict],
                 overview: str, file_notes: list[dict] | None = None,
                 project_info: dict | None = None) -> int:
    """Write one note per topic node or source file, plus a linked map of content."""
    project_info = project_info or {}
    records: dict[str, dict] = {}
    for node in nodes:
        records[node["id"]] = {"id": node["id"], "title": node["label"], "kind": node["type"],
                               "detail": node.get("detail", ""), "url": node.get("url", ""),
                               "relative": ""}
    by_relative = {item["relative"]: item["id"] for item in records.values() if item["relative"]}
    for item in file_notes or []:
        relative = item["relative"]
        existing_id = item.get("id") if item.get("id") in records else by_relative.get(relative)
        if existing_id:
            records[existing_id].update(item)
            by_relative[relative] = existing_id
        else:
            note_id = "file-" + hashlib.sha1(relative.encode("utf-8")).hexdigest()[:12]
            records[note_id] = {"id": note_id, "title": Path(relative).name,
                                "kind": item["kind"], "relative": relative, **item}
            by_relative[relative] = note_id
    names = {key: slug(key + "-" + item["title"]) + ".md" for key, item in records.items()}
    links: dict[str, list[str]] = {key: [] for key in records}
    for edge in edges:
        source, target = edge["source"], edge["target"]
        if source in records and target in records:
            links[source].append(target)
    for item in file_notes or []:
        relative = item["relative"]
        target = by_relative[relative]
        parent = str(Path(relative).parent)
        parent_id = by_relative.get(parent, "root") if parent != "." else "root"
        if parent_id != target and parent_id in links and target not in links[parent_id]:
            links[parent_id].append(target)
    folder_name = "Cater - " + slug(title)
    content: dict[str, str] = {}
    moc = ["---", "tags:", "  - cater", "  - moc", "---", "", f"# {title}", "",
           "Mapa de conteúdo. Abra o grafo local desta nota no Obsidian para explorar as conexões próximas.", ""]
    root_id = "root" if "root" in records else next(iter(records))
    moc += ["## Comece aqui", "", note_ref(names[root_id], records[root_id]["title"]), "", "## Próximas notas", ""]
    for target in links.get(root_id, [])[:40]:
        moc.append("- " + note_ref(names[target], records[target]["title"]))
    moc += ["", "## Como navegar", "", "Cada nota contém links internos para seus assuntos, arquivos ou dependências. Use o grafo local com profundidade 1 ou 2 para evitar uma rede excessivamente densa.", ""]
    content["00 - Comece aqui.md"] = "\n".join(moc)
    for key, item in records.items():
        kind = item["kind"]
        name = item["title"]
        relative = item.get("relative", "")
        detail = item.get("detail", "")
        if key == root_id and project_info:
            what = project_info.get("description", "Projeto ou pasta de arquivos.")
            purpose = project_info.get("purpose", "Organiza os arquivos do projeto.")
            how = project_info.get("usage", "Consulte o README e os arquivos principais.")
        elif kind == "section":
            what = f"Esta nota explica {name.lower()} de {title}."
            purpose = detail or "Não encontrei uma fonte verificável para esta seção."
            how = "Leia as fontes vinculadas e siga os exemplos nelas."
        elif kind == "source":
            what = "Fonte consultada para o tema."
            purpose = "Permite verificar o conteúdo original."
            how = item.get("url", "Abra o link da fonte.")
        elif kind in {"file", "folder"}:
            role = item.get("role", "arquivo do projeto" if kind == "file" else "pasta do projeto")
            what = f"`{relative}` é um(a) {role}."
            purpose = item.get("insight") or "Faz parte da estrutura do projeto; a função específica não pôde ser determinada automaticamente."
            how = item.get("usage") or ("Abra o arquivo no editor e consulte suas funções, comentários e referências." if kind == "file" else "Explore as notas dos arquivos ligados abaixo.")
        else:
            what = f"{name} é o tema central deste conjunto de notas."
            purpose = "Reúne os aspectos pesquisados e suas fontes."
            how = "Comece pelas notas relacionadas abaixo."
        body = ["---", "tags:", "  - cater", "  - " + ("fonte" if kind == "source" else "arquivo" if kind == "file" else "pasta" if kind == "folder" else "conceito"),
                "---", "", f"# {name}", "", "## O que é", "", what, "", "## Para que serve / O que faz", "", purpose,
                "", "## Como usar", "", how, "", "## Relações", ""]
        if key != root_id:
            body.append("- Voltar ao mapa: [[00 - Comece aqui]]")
        for target in dict.fromkeys(links.get(key, [])):
            body.append("- " + note_ref(names[target], records[target]["title"]))
        for source, targets in links.items():
            if key in targets and source != key and source in records:
                body.append("- Relacionado a " + note_ref(names[source], records[source]["title"]))
        if item.get("url"):
            body += ["", "## Fonte", "", item["url"]]
        if relative:
            body += ["", "## Caminho original", "", f"`{relative}`"]
        content["Notas/" + names[key]] = "\n".join(body) + "\n"
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for filename, body in content.items():
            archive.writestr(f"{folder_name}/{filename}", body.encode("utf-8"))
        archive.writestr(f"{folder_name}/README.md", "Abra esta pasta como vault no Obsidian e comece em '00 - Comece aqui.md'.\n".encode("utf-8"))
    return len(records)

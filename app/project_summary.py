"""Readable README synthesis for project resume without an LLM."""
from __future__ import annotations

import re
import tomllib
from pathlib import Path


def clean(text: str) -> str:
    text = re.sub(r"!\[[^]]*\]\([^)]*\)|<[^>]+>", " ", text)
    text = re.sub(r"\[([^]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"[`*_>#]", "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip(" -|:.")


def summary(path: str | Path) -> dict:
    root = Path(path)
    readme = next((root / name for name in ("README.pt-BR.md", "README.md", "readme.md") if (root / name).is_file()), None)
    if not readme:
        project_file = root / "pyproject.toml"
        if project_file.is_file():
            try:
                project = tomllib.loads(project_file.read_text(encoding="utf-8"))["project"]
                description = str(project.get("description", "")).strip()
                return {"definition": f"{project.get('name', root.name)}: {description}" if description else f"Projeto {project.get('name', root.name)}.",
                        "why": "Motivação não documentada nos arquivos principais.",
                        "purpose": "Objetivos não documentados nos arquivos principais."}
            except (ValueError, KeyError, OSError):
                pass
        return {"definition": "README não encontrado.", "why": "Motivação não documentada.", "purpose": "Objetivos não documentados."}
    lines = readme.read_text(encoding="utf-8", errors="replace")[:100_000].splitlines()
    sections: dict[str, list[str]] = {"intro": []}
    current = "intro"
    for line in lines:
        heading = re.match(r"^#{1,4}\s+(.+)", line)
        if heading:
            current = clean(heading[1]).casefold()
            sections.setdefault(current, [])
        elif not line.strip().startswith(("```", "|", "<!--", "[![", "**Idioma:", "**Documentation:")) and len(clean(line)) >= 25:
            sections[current].append(clean(line))
    def collect(patterns: tuple[str, ...], fallback: str) -> str:
        matches = [line for name, content in sections.items() if any(re.search(pattern, name) for pattern in patterns) for line in content]
        if not matches:
            return fallback
        return " ".join(matches[:2])[:600]
    intro = sections.get("intro", [])
    if not intro:
        intro = next((content for content in sections.values() if content), [])
    definition = collect((r"sobre", r"overview", r"introdu", r"what", r"descri"), " ".join(intro[:2])[:600])
    if not definition:
        definition = f"Projeto {root.name}, conforme o README."
    why = collect((r"problema", r"problem", r"motiva", r"por qu", r"why", r"contexto"), "Motivação não descrita explicitamente no README.")
    purpose = collect((r"solu", r"solution", r"objetiv", r"uso", r"funciona", r"feature", r"recurso", r"para qu", r"p[uú]blico", r"purpose"), "Objetivos não descritos explicitamente no README.")
    return {"definition": definition, "why": why, "purpose": purpose}

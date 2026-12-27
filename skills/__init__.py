"""Decorator-based slash command registry. Drop a .py file here to add a skill."""
from __future__ import annotations

import importlib
import pkgutil
from collections.abc import Callable

ROUTES: dict[str, Callable] = {}

DESCRIPTIONS = {
    'health': {"pt": ('Saúde do projeto', 'Nota de 0 a 100 do projeto ativo, com o que falta.', 'Nota de 0 a 100 do projeto ativo, com o que falta.', ['/health']), "en": ('Project health', 'Scores the active project from 0 to 100 and shows what is missing.', 'Scores the active project from 0 to 100 and shows what is missing.', ['/health'])},
    'hotspots': {"pt": ('Pontos quentes', 'Arquivos grandes que mudam muito no projeto ativo.', 'Arquivos grandes que mudam muito no projeto ativo.', ['/hotspots', '/hotspots 30']), "en": ('Hotspots', 'Large files that change often in the active project.', 'Large files that change often in the active project.', ['/hotspots', '/hotspots 30'])},
    'ports': {"pt": ('Portas', 'Painel das portas abertas neste PC.', 'Painel das portas abertas neste PC.', ['/ports']), "en": ('Ports', 'Panel of open ports on this computer.', 'Panel of open ports on this computer.', ['/ports'])},
    'standup': {"pt": ('Standup', 'Resume commits e tarefas dos projetos, pronto para colar.', 'Resume commits e tarefas dos projetos, pronto para colar.', ['/standup', '/standup 7']), "en": ('Standup', 'Summarizes commits and tasks across projects, ready to paste.', 'Summarizes commits and tasks across projects, ready to paste.', ['/standup', '/standup 7'])},
    'leaks': {"pt": ('Caça-vazamentos', 'Procura chaves e senhas no projeto ativo antes do commit.', 'Procura chaves e senhas no projeto ativo antes do commit.', ['/leaks']), "en": ('Leak hunter', 'Finds keys and passwords in the active project before you commit.', 'Finds keys and passwords in the active project before you commit.', ['/leaks'])},
    'wrapped': {"pt": ('Scar Wrapped', 'Retrospectiva do projeto ativo: sequência, horários e arquivos.', 'Retrospectiva do projeto ativo: sequência, horários e arquivos.', ['/wrapped', '/wrapped 30']), "en": ('Scar Wrapped', 'Active project review: streak, hours and files.', 'Active project review: streak, hours and files.', ['/wrapped', '/wrapped 30'])},
    'context': {"pt": ('Contexto de trabalho', 'Projetos recentes, tarefas, arquivos e notas relacionados.', 'Projetos recentes, tarefas, arquivos e notas relacionados.', ['/context']), "en": ('Work context', 'Recent projects, related tasks, files and notes.', 'Recent projects, related tasks, files and notes.', ['/context'])},
    'recent': {"pt": ('Atividades recentes', 'Mostra atividades observadas nos últimos 30 dias.', 'Mostra atividades observadas nos últimos 30 dias.', ['/recent']), "en": ('Recent activity', 'Shows observed activity over the past 30 days.', 'Shows observed activity over the past 30 days.', ['/recent'])},
    'resume': {"pt": ('Retomar projeto', 'Seleciona o projeto recente ou indicado, sem repetir comandos.', 'Seleciona o projeto recente ou indicado, sem repetir comandos.', ['/resume', '/resume Scar']), "en": ('Resume project', 'Selects a recent or specified project without replaying commands.', 'Selects a recent or specified project without replaying commands.', ['/resume', '/resume Scar'])},
    'suggest': {"pt": ('Sugestões', 'Mostra regras de inferência baseadas no contexto local.', 'Mostra regras de inferência baseadas no contexto local.', ['/suggest']), "en": ('Suggestions', 'Shows rule-based suggestions using local context.', 'Shows rule-based suggestions using local context.', ['/suggest'])},
    'habits': {"pt": ('Hábitos', 'Identifica comandos usados pelo menos três vezes em dois dias diferentes.', 'Identifica comandos usados pelo menos três vezes em dois dias diferentes.', ['/habits']), "en": ('Habits', 'Finds commands used at least three times on two different days.', 'Finds commands used at least three times on two different days.', ['/habits'])},
    "compare": {
        "pt": ("Comparar temas", "Coloca duas pesquisas com fontes lado a lado.", "Pesquisa cada tema separadamente e mostra os resultados com referências numeradas. Útil para comparar definições e usos sem misturar afirmações de fontes diferentes.", ["/compare Python | golang", "/compare SQLite | PostgreSQL"]),
        "en": ("Compare topics", "Shows two sourced searches side by side.", "Researches each topic separately and shows both results with numbered references. Useful for comparing definitions and uses without mixing claims from different sources.", ["/compare Python | golang", "/compare SQLite | PostgreSQL"]),
    },
    "inspect": {
        "pt": ("Inspecionar arquivo", "Mostra estrutura e metadados de um arquivo local.", "Lê um arquivo nas pastas configuradas sem executá-lo. Mostra tamanho e tipo; em Python, classes, funções e imports; em Markdown, seções; em JSON, chaves ou quantidade de itens.", ["/inspect main.py", "/inspect C:\\Users\\voce\\Projects\\meu-projeto\\pyproject.toml"]),
        "en": ("Inspect file", "Shows local file structure and metadata.", "Reads a file in configured folders without executing it. Shows size and type; for Python, classes, functions and imports; for Markdown, sections; for JSON, keys or item count.", ["/inspect main.py", "/inspect C:\\Users\\you\\Projects\\my-project\\pyproject.toml"]),
    },
    "todo": {
        "pt": ("Tarefas", "CRUD completo de tarefas locais no SQLite.", "Use o painel Tarefas para criar, editar, excluir, concluir com um clique e cadastrar vários lembretes. Também é possível controlar tarefas por comandos.", ["/todo comprar leite", "/todo", "/todo edit 3 comprar café", "/todo done 3", "/todo rem 3"]),
        "en": ("Tasks", "Complete local task CRUD in SQLite.", "Use the Tasks panel to create, edit, delete, complete with one click, and add multiple reminders. Tasks can also be controlled through commands.", ["/todo buy milk", "/todo", "/todo edit 3 buy coffee", "/todo done 3", "/todo rem 3"]),
    },
    "web": {
        "pt": ("Pesquisa na web", "Pesquisa fontes públicas e responde com links.", "Busca páginas relacionadas à pergunta, lê trechos relevantes e mostra as fontes usadas. Respostas recentes com fontes podem vir da memória local. Não usa LLM.", ["/web o que é FastAPI?", "/web como funciona SQLite?"]),
        "en": ("Web search", "Searches public sources and returns linked answers.", "Searches pages relevant to the question, reads useful passages, and shows the sources. Recent sourced answers may come from local memory. No LLM is used.", ["/web what is FastAPI?", "/web how does SQLite work?"]),
    },
    "browser": {
        "pt": ("Navegador", "Lê páginas e captura telas com Playwright.", "Abre uma URL HTTP ou HTTPS no navegador local para extrair o título, o texto, até 25 links ou uma captura de tela. Para texto, aceite um seletor CSS após |.", ["/browser title https://example.com", "/browser text https://example.com | main", "/browser links https://example.com", "/browser screenshot https://example.com"]),
        "en": ("Browser", "Reads pages and takes screenshots with Playwright.", "Opens an HTTP or HTTPS URL in a local browser to get its title, text, up to 25 links, or a screenshot. For text, add a CSS selector after |.", ["/browser title https://example.com", "/browser text https://example.com | main", "/browser links https://example.com", "/browser screenshot https://example.com"]),
    },
    "create-graph": {
        "pt": ("Criar grafo", "Gera um mapa visual e um vault Obsidian.", "Para um tema, pesquisa três aspectos e cria notas com fontes. Para uma pasta configurada, mapeia diretórios, arquivos e imports detectáveis. A resposta inclui prévia interativa e um ZIP para abrir no Obsidian.", ["/create-graph javascript", "/create-graph C:\\Users\\voce\\Projects\\meu-projeto"]),
        "en": ("Create graph", "Builds a visual map and an Obsidian vault.", "For a topic, researches three aspects and creates sourced notes. For a configured folder, maps directories, files, and detectable imports. The response includes an interactive preview and an Obsidian ZIP.", ["/create-graph javascript", "/create-graph C:\\Users\\you\\Projects\\my-project"]),
    },
}


def skill(name: str):
    def register(handler: Callable):
        key = name.lower().lstrip("/")
        if key in ROUTES:
            raise ValueError(f"Duplicate skill: /{key}")
        ROUTES[key] = handler
        return handler
    return register


def load_skills() -> None:
    # Static imports make the built-in skills visible to frozen-app analyzers.
    from . import browser, compare, context, graph, health, hotspots, inspect, leaks, ports, standup, todo, web, wrapped  # noqa: F401
    # Frozen builds cannot enumerate modules stored in PyInstaller's archive.
    bundled = {"browser", "compare", "context", "graph", "health", "hotspots", "inspect", "leaks", "ports", "standup", "todo", "web", "wrapped"}
    discovered = {module.name for module in pkgutil.iter_modules(__path__)
                  if not module.name.startswith("_")}
    for name in sorted(bundled | discovered):
        importlib.import_module(f"{__name__}.{name}")


def catalog(language: str = "pt") -> list[dict]:
    load_skills()
    groups: dict[Callable, list[str]] = {}
    for name, handler in ROUTES.items():
        groups.setdefault(handler, []).append(name)
    entries = []
    for handler, names in groups.items():
        canonical = next((name for name in names if name in DESCRIPTIONS), names[0])
        description = DESCRIPTIONS.get(canonical, {}).get(language)
        if description is None:
            description = (canonical, (handler.__doc__ or "").strip().splitlines()[0] if handler.__doc__ else "", "", ["/" + canonical])
        title, summary, detail, examples = description
        entries.append({"name": canonical, "title": title, "summary": summary, "detail": detail,
                        "aliases": ["/" + name for name in names if name != canonical], "examples": examples})
    return sorted(entries, key=lambda item: item["name"])


def route(command: str, engine) -> dict:
    name, _, query = command[1:].partition(" ")
    handler = ROUTES.get(name.lower())
    if handler is None:
        raise ValueError(f"Unknown skill /{name}. Available: " + ", ".join("/" + key for key in sorted(ROUTES)))
    return handler(query.strip(), engine)

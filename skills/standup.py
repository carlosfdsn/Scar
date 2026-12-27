"""Ready-to-paste standup built from Git history and tasks."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.actions import result
from app.locale import current_language
from . import skill
from ._git import git


@skill("standup")
def standup(query: str, engine) -> dict:
    pt = current_language() == "pt"
    text = query.strip() or "1"
    if not (text.isascii() and text.isdigit() and 1 <= int(text) <= 30):
        raise ValueError("Use /standup [dias: 1-30]." if pt else "Use /standup [days: 1-30].")
    since = datetime.now(timezone.utc) - timedelta(days=int(text))
    done, progress = [], []
    for project in engine.projects.list()["projects"]:
        if not project["valid"]:
            continue
        repo, name = Path(project["path"]), project["name"]
        try:
            # --all includes feature branches. An empty repository has no commits.
            email = git(repo, "config", "--default", "", "--get", "user.email").strip()
            author = ["--fixed-strings", f"--author=<{email}>"] if email else []
            commits = git(repo, "log", "--all", "--no-merges", f"--since={since.isoformat()}",
                          "--pretty=%s", *author).splitlines()
            changed = git(repo, "status", "--porcelain").splitlines()
        except ValueError as error:
            progress.append(f"- {name}: {error}")
            continue
        done += [f"- {name}: {subject}" for subject in commits[:15]]
        if changed:
            progress.append(f"- {name}: {len(changed)} " + ("arquivos sem commit" if pt else "uncommitted files"))

    todos = getattr(engine, "todos", None)
    open_tasks = []
    if todos:
        cutoff = since.strftime("%Y-%m-%d %H:%M:%S")  # SQLite CURRENT_TIMESTAMP is UTC
        for task in todos.list():
            if not task["completed"]:
                open_tasks.append(f"- #{task['id']} {task['text']}")
            elif task["updated_at"] >= cutoff:
                done.append(f"- {'Tarefa' if pt else 'Task'}: {task['text']}")

    empty = "- nada registrado" if pt else "- nothing recorded"
    sections = [("Feito" if pt else "Done", done), ("Em andamento" if pt else "In progress", progress),
                ("Próximos" if pt else "Next", open_tasks[:8])]
    report = "\n\n".join(f"{title}:\n" + "\n".join(rows or [empty]) for title, rows in sections)
    return result("Seu standup está pronto" if pt else "Your standup is ready", output=report, state="coding")

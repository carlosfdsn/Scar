"""Context commands; suggestions never execute the suggested action."""
from app.actions import result
from app.locale import current_language
from . import skill


def service(engine):
    context = getattr(engine, "context", None)
    if context is None:
        raise ValueError("Context is unavailable.")
    return context


def lang():
    return current_language()


@skill("context")
def context(query, engine):
    data = service(engine).dashboard(lang())
    focus = data["focus"]
    items = list(data["suggestions"])
    if focus:
        items += [f"{focus['project']['name']} · {file['name']}" for file in focus["files"]]
        items += [f"#{task['id']} · {task['text']}" for task in focus["tasks"] if not task["completed"]]
        items += [note["title"] for note in focus["notes"]]
    return result("Scar Context", items=items, **({"graph":focus["graph"]} if focus else {}))


@skill("recent")
def recent(query, engine):
    rows = service(engine).recent()
    return result("Atividades recentes" if lang()=="pt" else "Recent activity",
                  items=[f"{row['at']} · {row['project'] or '—'} · {row['kind']} · {row['outcome']}"
                         + (f" · {row['detail']}" if row["detail"] else "") for row in rows])


@skill("suggest")
def suggest(query, engine):
    return result("Sugestões" if lang()=="pt" else "Suggestions", items=service(engine).dashboard(lang())["suggestions"])


@skill("habits")
def habits(query, engine):
    pt = lang()=="pt"
    rows = service(engine).habits()
    return result("Hábitos (30 dias)" if pt else "Habits (30 days)",
                  items=[f"{h['kind']} · {h['project'] or '—'} · {h['count']}× / {h['days']} "
                         + ("dias" if pt else "days") for h in rows] or
                        ["Ainda não há padrões suficientes." if pt else "Not enough evidence yet."])


@skill("resume")
def resume(query, engine):
    context = service(engine)
    target = query.strip()
    # An ID or exact registered name is accepted; no command string is executed.
    if target:
        registered, _ = context._registry()
        if target not in registered:
            matches = [p["id"] for p in registered.values() if p["name"].casefold()==target.casefold()]
            if len(matches)!=1:
                raise ValueError("Project not registered.")
            target = matches[0]
    data = context.resume(target or None)
    items = [f"#{task['id']} · {task['text']}" for task in data["tasks"] if not task["completed"]]
    items += [file["path"] for file in data["files"]]
    items += [note["title"] for note in data["notes"]]
    items += [f"plan show {plan['id']} · {plan['status']}" for plan in data["plans"]]
    report = data["summary"]
    explanation = (f"Definição: {report['definition']}\n\nPor quê: {report['why']}\n\nPara quê: {report['purpose']}")
    return result(("Projeto retomado: " if lang()=="pt" else "Project resumed: ")+data["project"]["name"],
                  items=items, output=explanation, graph=data["graph"])

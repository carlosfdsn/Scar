"""Explainable suggestions from real recent activity; no inferred facts or autonomous writes."""
from collections import Counter


def snapshot(projects,todos,timeline):
    with projects.lock:
        active=next((item for item in projects.projects if item["id"]==projects.active_id),None)
    activity=timeline.recent(100)
    pending=[task for task in todos.list() if not task["completed"]]
    recent_projects=Counter(entry["project"] for entry in activity if entry["project"])
    failures=Counter(entry["kind"] for entry in activity if not entry["ok"])
    habits=Counter(entry["kind"] for entry in activity if entry["ok"] and not entry["kind"].startswith("file.") and entry["kind"] not in {"context","timeline","knowledge"})
    suggestions=[]
    if active:
        suggestions.append("Active project: "+active["name"]+" — use dev status to review changes.")
    elif recent_projects:
        suggestions.append("Recently used project: "+recent_projects.most_common(1)[0][0]+".")
    if pending:
        suggestions.append(f"{len(pending)} unfinished task(s) — review /todo.")
    if habits and habits.most_common(1)[0][1]>=5:
        command,count=habits.most_common(1)[0]
        suggestions.append(f"You used {command} {count} times recently. Consider a shortcut or scheduled automation where supported.")
    if failures:
        suggestions.append("Recent unsuccessful or pending command: "+failures.most_common(1)[0][0]+". Use timeline to review.")
    if not suggestions:
        suggestions.append("No recent context yet. Register projects and add tasks to build context.")
    return {"active_project":active,"pending_tasks":len(pending),"recent_projects":dict(recent_projects),"suggestions":suggestions}

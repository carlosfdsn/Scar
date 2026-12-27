"""A year-in-review for the active project."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from app.actions import result
from app.locale import current_language
from . import skill
from ._git import git


def longest_streak(days: set[date]) -> int:
    best = run = 0
    previous = None
    for day in sorted(days):
        run = run + 1 if previous and day - previous == timedelta(days=1) else 1
        best, previous = max(best, run), day
    return best


@skill("wrapped")
def wrapped(query: str, engine) -> dict:
    pt = current_language() == "pt"
    text = query.strip() or "365"
    if not (text.isascii() and text.isdigit() and 1 <= int(text) <= 3650):
        raise ValueError("Use /wrapped [dias: 1-3650]." if pt else "Use /wrapped [days: 1-3650].")
    repo = engine.projects.active_path()
    since = datetime.now(timezone.utc) - timedelta(days=int(text))
    log = git(repo, "log", "--all", "--no-merges", f"--since={since.isoformat()}", "--numstat",
              "--pretty=format:%x01%h%x00%aI%x00%aN%x00%ae%x00%s")
    commits, authors = [], set()
    for block in filter(None, log.split("\x01")):
        header, *stats = block.split("\n")
        short, stamp, author, email, subject = header.split("\0", 4)
        authors.add(email.casefold())
        commit = {"hash": short, "at": stamp, "author": author, "subject": subject[:200],
                  "added": 0, "removed": 0, "files": []}
        for line in stats:
            if line.count("\t") == 2:
                plus, minus, name = line.split("\t")
                if plus.isdigit() and minus.isdigit():  # binary files show "-"
                    commit["added"] += int(plus)
                    commit["removed"] += int(minus)
                commit["files"].append(name)
        commits.append(commit)
    if not commits:
        return result("Nenhum commit no período." if pt else "No commits in this period.")

    # The page draws the dashboard; the message is what the quick bar shows.
    days = {date.fromisoformat(commit["at"][:10]) for commit in commits}
    message = (f"Scar Wrapped · {repo.name}: {len(commits)} commits, maior sequência de {longest_streak(days)} dia(s)"
               if pt else f"Scar Wrapped · {repo.name}: {len(commits)} commits, longest streak {longest_streak(days)} day(s)")
    data = {"period": int(text), "total": len(commits), "authors": len(authors),
            "streak": longest_streak(days), "active_days": len(days),
            "added": sum(c["added"] for c in commits), "removed": sum(c["removed"] for c in commits),
            "commits": [{**c, "files": c["files"][:30]} for c in commits[:500]]}
    return result(message, wrapped=data, state="coding")

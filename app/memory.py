"""Local, inspectable memory for notes and sourced web answers."""
from __future__ import annotations

import json
import re
import sqlite3
import unicodedata
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .config import DATA_DIR


STOP = {"para", "como", "qual", "quais", "sobre", "isso", "esta", "este", "uma", "uns", "das", "dos", "com", "que", "the", "and", "what", "from", "this", "have", "does", "using", "http", "https", "www"}
GRAPH_STOP = STOP | {"nota", "notas", "tem", "alto", "alta", "altos", "altas", "muito", "mais", "menos", "bem", "tambem", "pode", "podem", "usar", "usado", "usada", "utiliza", "utilizar", "fazer", "feito", "feita", "parte", "coisa", "coisas", "some", "more", "very", "high", "used", "use", "about", "with", "there", "their", "other"}


def terms(text: str) -> list[str]:
    folded = "".join(char for char in unicodedata.normalize("NFKD", text.casefold()) if not unicodedata.combining(char))
    return list(dict.fromkeys(word for word in re.findall(r"[a-z0-9]{3,}", folded) if word not in STOP))[:30]


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def web_key(query: str, language: str) -> str:
    # Bump the key when answer selection changes so older weak summaries are not reused.
    return "v4:" + language + ":" + re.sub(r"\s+", " ", unicodedata.normalize("NFKC", query).casefold().strip())


class MemoryStore:
    def __init__(self, path: Path | None = None):
        self.path = path or DATA_DIR / "memory.sqlite3"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("CREATE TABLE IF NOT EXISTS memories (id INTEGER PRIMARY KEY, kind TEXT NOT NULL, key TEXT NOT NULL, title TEXT NOT NULL, content TEXT NOT NULL, sources TEXT NOT NULL DEFAULT '[]', created_at TEXT NOT NULL, updated_at TEXT NOT NULL, expires_at TEXT, UNIQUE(kind,key))")
            db.execute("CREATE TABLE IF NOT EXISTS memory_terms (memory_id INTEGER NOT NULL, term TEXT NOT NULL, PRIMARY KEY(memory_id,term), FOREIGN KEY(memory_id) REFERENCES memories(id) ON DELETE CASCADE)")
            db.execute("CREATE INDEX IF NOT EXISTS memory_terms_term ON memory_terms(term,memory_id)")
            db.execute("CREATE INDEX IF NOT EXISTS memories_updated ON memories(updated_at DESC)")
            if "project_id" not in {row[1] for row in db.execute("PRAGMA table_info(memories)")}:
                db.execute("ALTER TABLE memories ADD COLUMN project_id TEXT NOT NULL DEFAULT ''")

    @contextmanager
    def _db(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA busy_timeout=10000")
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def save(self, kind: str, key: str, title: str, content: str, sources: list[dict] | None = None, ttl_minutes: int | None = None, project_id: str | None = None) -> int:
        if kind not in {"note", "web", "learned"}:
            raise ValueError("Unsupported memory type")
        stamp = now()
        expires = (datetime.now(timezone.utc) + timedelta(minutes=ttl_minutes)).isoformat(timespec="seconds") if ttl_minutes else None
        tags = terms(title + " " + content)
        with self._db() as db:
            row = db.execute("SELECT id FROM memories WHERE kind=? AND key=?", (kind, key)).fetchone()
            if row:
                memory_id = row["id"]
                db.execute("UPDATE memories SET title=?,content=?,sources=?,updated_at=?,expires_at=?,project_id=COALESCE(?,project_id) WHERE id=?", (title, content, json.dumps(sources or [], ensure_ascii=False), stamp, expires, project_id, memory_id))
                db.execute("DELETE FROM memory_terms WHERE memory_id=?", (memory_id,))
            else:
                memory_id = db.execute("INSERT INTO memories(kind,key,title,content,sources,created_at,updated_at,expires_at,project_id) VALUES(?,?,?,?,?,?,?,?,?)", (kind, key, title, content, json.dumps(sources or [], ensure_ascii=False), stamp, stamp, expires, project_id or "")).lastrowid
            db.executemany("INSERT INTO memory_terms(memory_id,term) VALUES(?,?)", ((memory_id, tag) for tag in tags))
            db.commit()
        return memory_id

    def import_notes(self, notes: list[dict]) -> None:
        for item in notes:
            content = str(item.get("text", "")).strip()
            if content:
                self.save("note", item.get("id") or item.get("at", "") + ":" + content, content[:64], content)

    def cached_web(self, query: str, language: str, project_id: str = "") -> dict | None:
        tags = terms(query)
        if not tags:
            return None
        key = web_key(query, language) + (":project:" + project_id if project_id else "")
        with self._db() as db:
            row = db.execute("SELECT content,sources,expires_at FROM memories WHERE kind='web' AND key=?", (key,)).fetchone()
        if not row or not row["expires_at"] or row["expires_at"] <= now():
            return None
        return {"ok": True, "message": row["content"], "sources": json.loads(row["sources"]), "state": "thinking", "cached": True}

    def save_web(self, query: str, language: str, answer: dict, project_id: str = "") -> None:
        if not answer.get("ok") or not answer.get("sources"):
            return
        tags = terms(query)
        if not tags:
            return
        key = web_key(query, language) + (":project:" + project_id if project_id else "")
        fresh = any(word in terms(query) for word in {"hoje", "agora", "noticia", "acidente", "tempo", "clima", "latest", "today", "news", "idade", "anos", "age"})
        self.save("web", key, query.strip()[:100], str(answer["message"]), answer["sources"], ttl_minutes=15 if fresh else 360, project_id=project_id)
        if not fresh:
            self.save("learned", key, query.strip()[:100], str(answer["message"]), answer["sources"], project_id=project_id)

    def search(self, query: str, limit: int = 20, project_id: str | None = None) -> list[dict]:
        tags = terms(query)
        if not tags:
            return []
        placeholders = ",".join("?" for _ in tags)
        with self._db() as db:
            rows = db.execute(f"SELECT m.id,m.kind,m.key,m.title,m.content,m.sources,m.updated_at,COUNT(*) AS score FROM memory_terms t JOIN memories m ON m.id=t.memory_id WHERE t.term IN ({placeholders}) AND (? IS NULL OR m.project_id=?) AND (m.expires_at IS NULL OR m.expires_at>?) GROUP BY m.id ORDER BY score DESC,m.updated_at DESC LIMIT ?", (*tags, project_id, project_id, now(), limit)).fetchall()
        return [{**dict(row), "sources": json.loads(row["sources"])} for row in rows]

    def context_notes(self, project_id: str, limit: int = 12) -> list[dict]:
        with self._db() as db:
            return [dict(row) for row in db.execute(
                "SELECT id,title,substr(content,1,500) AS content,updated_at FROM memories "
                "WHERE kind='note' AND project_id=? ORDER BY updated_at DESC,id DESC LIMIT ?",
                (project_id, limit))]

    def graph(self, limit: int | None = None) -> dict:
        with self._db() as db:
            sql = "SELECT id,kind,title,content,sources,updated_at,project_id FROM memories WHERE kind!='learned' ORDER BY updated_at DESC,id DESC"
            memories = db.execute(sql + (" LIMIT ?" if limit is not None else ""), (limit,) if limit is not None else ()).fetchall()
        # Graph links use subjects named in titles, not arbitrary words buried in bodies.
        tags_by_id: dict[int, list[str]] = {}
        counts: dict[str, int] = {}
        for row in memories:
            candidates = [tag for tag in terms(row["title"]) if len(tag) >= 4 and tag not in GRAPH_STOP and not tag.isdecimal()]
            # A note's title is its first 64 characters; later words are often mere descriptions.
            tags = candidates[:1] if row["kind"] == "note" else candidates[:2]
            tags_by_id[row["id"]] = tags
            for tag in tags:
                counts[tag] = counts.get(tag, 0) + 1
        nodes = [{"id": f"m{row['id']}", "type": row["kind"], "label": row["title"], "detail": row["content"], "sources": json.loads(row["sources"]), "updated_at": row["updated_at"], "project_id":row["project_id"]} for row in memories]
        edges = []
        used_topics = set()
        for row in memories:
            shared = sorted((tag for tag in tags_by_id.get(row["id"], []) if counts[tag] > 1), key=lambda tag: (counts[tag], tag))[:3]
            for tag in shared:
                used_topics.add(tag)
                edges.append({"source": f"m{row['id']}", "target": f"t:{tag}"})
        nodes.extend({"id": f"t:{tag}", "type": "topic", "label": tag, "detail": f"{counts[tag]} memórias relacionadas"} for tag in sorted(used_topics))
        return {"nodes": nodes, "edges": edges, "count": len(memories)}

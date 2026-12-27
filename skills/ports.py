"""Visual list of listening ports. Ending a process still goes through `kill` and its confirmation."""
from __future__ import annotations

import os

import psutil

from app.actions import result
from app.locale import current_language
from . import skill


@skill("ports")
def ports(query: str, engine) -> dict:
    pt = current_language() == "pt"
    try:
        connections = psutil.net_connections(kind="inet")
    except psutil.AccessDenied as error:
        raise ValueError("Sem permissão para listar portas." if pt else "Not allowed to list ports.") from error
    found = {}
    for conn in connections:
        if conn.status != psutil.CONN_LISTEN or not conn.laddr:
            continue
        item = found.setdefault((conn.laddr.port, conn.pid), {
            "port": conn.laddr.port, "pid": conn.pid, "process": "?", "memory": None,
            "exposed": False, "self": conn.pid == os.getpid()})
        # Anything not bound to loopback can be reachable from the network (firewall permitting).
        if not (conn.laddr.ip.startswith("127.") or conn.laddr.ip in {"::1", "::ffff:127.0.0.1"}):
            item["exposed"] = True
    for item in found.values():
        try:
            process = psutil.Process(item["pid"]) if item["pid"] else None
            if process:
                item["process"] = process.name()
                item["memory"] = round(process.memory_info().rss / 1048576)
        except psutil.Error:
            pass
    rows = sorted(found.values(), key=lambda item: item["port"])
    exposed = sum(item["exposed"] for item in rows)
    message = (f"Portas abertas: {len(rows)} (visíveis na rede: {exposed})" if pt
               else f"Open ports: {len(rows)} (network-visible: {exposed})")
    return result(message, panel={"type": "ports", "ports": rows}, state="thinking")

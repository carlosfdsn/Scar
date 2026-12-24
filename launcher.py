"""Start Scar's local server and keep it available from the Windows tray."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import threading
import time
import traceback
import webbrowser
from urllib.request import urlopen

import uvicorn

from app.desktop import SingleInstance, windows_available


HOST = "127.0.0.1"
PORT = 8765
URL = f"http://{HOST}:{PORT}"


def record_startup_error() -> None:
    data_dir = Path(os.environ.get("SCAR_DATA_DIR", Path.home() / ".scar"))
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "startup-error.log").write_text(traceback.format_exc(), encoding="utf-8")


def scar_is_ready() -> bool:
    try:
        with urlopen(f"{URL}/openapi.json", timeout=0.4) as response:
            return json.load(response).get("info", {}).get("title") == "Scar"
    except (OSError, ValueError):
        return False


def open_when_ready(server=None) -> None:
    for _ in range(100):
        if server is None or server.started:
            if scar_is_ready():
                webbrowser.open(URL)
                return
        time.sleep(0.1)


def run(background: bool = False) -> None:
    if not windows_available():
        from main import app

        if not background:
            threading.Thread(target=open_when_ready, daemon=True).start()
        uvicorn.run(app, host=HOST, port=PORT, log_level="warning", use_colors=False)
        return

    with SingleInstance() as instance:
        if not instance.acquire():
            if not background:
                open_when_ready()
            return

        from main import app, settings
        from app.tray import TrayApp

        server = uvicorn.Server(uvicorn.Config(app, host=HOST, port=PORT,
                                               log_level="warning", use_colors=False))
        def serve() -> None:
            try:
                server.run()
            except BaseException:
                record_startup_error()
                raise

        server_thread = threading.Thread(target=serve, name="scar-server", daemon=True)
        tray = TrayApp(settings, lambda: open_when_ready(server))
        stopping = threading.Event()

        def watch_server() -> None:
            while server_thread.is_alive() and not stopping.wait(0.25):
                pass
            if not stopping.is_set():
                tray.stop()

        try:
            server_thread.start()
            threading.Thread(target=watch_server, name="scar-server-watch", daemon=True).start()
            if not background:
                threading.Thread(target=open_when_ready, args=(server,), daemon=True).start()
            tray.run()
        finally:
            stopping.set()
            server.should_exit = True
            server_thread.join(timeout=10)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Scar in the Windows tray")
    parser.add_argument("--background", action="store_true", help="Do not open the browser at startup")
    try:
        run(background=parser.parse_args().background)
    except BaseException:
        record_startup_error()
        raise

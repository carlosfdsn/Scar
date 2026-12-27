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
PORT = int(os.environ.get("SCAR_PORT", "8765"))
if not 1 <= PORT <= 65535:
    raise ValueError("SCAR_PORT must be between 1 and 65535.")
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


class DeferredQuickBar:
    """Load Qt on the main thread only when the hotkey or tray requests it."""

    def __init__(self, factory):
        self._factory = factory
        self._condition = threading.Condition()
        self._requested = False
        self._stopping = False
        self._bar = None

    def request_show(self) -> None:
        with self._condition:
            if self._stopping:
                return
            if self._bar is not None:
                self._bar.request_show()
            else:
                self._requested = True
                self._condition.notify()

    def request_stop(self) -> None:
        with self._condition:
            self._stopping = True
            if self._bar is not None:
                self._bar.request_stop()
            self._condition.notify()

    def run(self) -> None:
        with self._condition:
            self._condition.wait_for(lambda: self._requested or self._stopping)
            if self._stopping:
                return
        # Construct Qt outside the lock, so exit can still be requested.
        bar = self._factory()
        try:
            with self._condition:
                if self._stopping:
                    return
                self._bar = bar
                bar.request_show()
            bar.run()
        finally:
            with self._condition:
                self._bar = None
                self._stopping = True
            bar.close()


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

        import main
        from main import app, settings
        from app.hotkey import HotkeyService
        from app.tray import TrayApp

        def build_quickbar():
            from app.quickbar import QuickBar
            return QuickBar(settings, lambda: open_when_ready(server), URL)

        quickbar = DeferredQuickBar(build_quickbar)
        hotkey = HotkeyService(settings.quickbar_hotkey, quickbar.request_show)
        hotkey.start()
        main.hotkey_service = hotkey
        server = uvicorn.Server(uvicorn.Config(app, host=HOST, port=PORT,
                                               log_level="warning", use_colors=False))
        def serve() -> None:
            try:
                server.run()
            except BaseException:
                record_startup_error()
                raise

        server_thread = threading.Thread(target=serve, name="scar-server", daemon=True)
        tray = TrayApp(settings, lambda: open_when_ready(server), quickbar.request_show)
        stopping = threading.Event()

        def watch_server() -> None:
            while server_thread.is_alive() and not stopping.wait(0.25):
                pass
            if not stopping.is_set():
                tray.stop()
                quickbar.request_stop()

        def watch_tray() -> None:
            tray_thread.join()
            quickbar.request_stop()

        try:
            server_thread.start()
            threading.Thread(target=watch_server, name="scar-server-watch", daemon=True).start()
            tray_thread = threading.Thread(target=tray.run, name="scar-tray", daemon=True)
            tray_thread.start()
            threading.Thread(target=watch_tray, name="scar-tray-watch", daemon=True).start()
            if not background:
                threading.Thread(target=open_when_ready, args=(server,), daemon=True).start()
            quickbar.run()
        finally:
            stopping.set()
            tray.stop()
            hotkey.stop()
            main.hotkey_service = None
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

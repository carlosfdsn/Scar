"""Start Cater's local server and open its interface in the default browser."""

from __future__ import annotations

import socket
import threading
import time
import webbrowser

import uvicorn
from main import app


HOST = "127.0.0.1"
PORT = 8765


def open_when_ready() -> None:
    for _ in range(100):
        try:
            with socket.create_connection((HOST, PORT), timeout=0.2):
                webbrowser.open(f"http://{HOST}:{PORT}")
                return
        except OSError:
            time.sleep(0.1)


if __name__ == "__main__":
    threading.Thread(target=open_when_ready, daemon=True).start()
    print(f"Cater: http://{HOST}:{PORT} (Ctrl+C para encerrar)", flush=True)
    uvicorn.run(app, host=HOST, port=PORT, log_level="warning")

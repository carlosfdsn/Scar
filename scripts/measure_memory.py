"""Measure Scar startup components in a clean process (MiB of RSS/working set)."""
import argparse
import os
import sys
import tempfile
from pathlib import Path

import psutil


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quickbar", action="store_true", help="Also construct the native Qt quick bar")
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    process = psutil.Process()

    def snapshot(label):
        print(f"{label:24s} {process.memory_info().rss / 1024**2:7.1f} MiB")

    # Never use the real user's settings or SQLite databases for this measurement.
    with tempfile.TemporaryDirectory(prefix="scar-memory-") as data_dir:
        os.environ["SCAR_DATA_DIR"] = data_dir
        if sys.platform.startswith("linux") and not os.environ.get("DISPLAY"):
            os.environ.setdefault("PYSTRAY_BACKEND", "dummy")
            os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        snapshot("Python")
        import main as scar
        snapshot("Local API imported")
        from app.tray import TrayApp
        tray = TrayApp(scar.settings, lambda: None, lambda: None)
        snapshot("API + tray object")
        if args.quickbar:
            from app.quickbar import QuickBar
            snapshot("Qt imported")
            bar = QuickBar(scar.settings, lambda: None, "http://127.0.0.1:8765")
            try:
                snapshot("Quick bar constructed")
            finally:
                bar.close()
        del tray


if __name__ == "__main__":
    main()

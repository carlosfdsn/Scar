"""Scar's Windows notification area menu."""

from __future__ import annotations

from pathlib import Path

import pystray
from PIL import Image


ICON_PATH = Path(__file__).resolve().parents[1] / "static" / "sprites" / "scar-idle.png"


class TrayApp:
    def __init__(self, settings, open_browser):
        self.settings = settings
        self.open_browser = open_browser
        with Image.open(ICON_PATH) as source:
            image = source.convert("RGBA").resize((64, 64), Image.Resampling.LANCZOS)
        self.icon = pystray.Icon("Scar", image, "Scar", menu=pystray.Menu(
            pystray.MenuItem("Abrir", self._open, default=True),
            pystray.MenuItem(
                lambda _: "Retomar avisos" if self.settings.alerts_paused else "Pausar avisos",
                self._toggle_alerts,
                checked=lambda _: self.settings.alerts_paused,
            ),
            pystray.MenuItem("Sair", self._exit),
        ))

    def _open(self, _icon, _item) -> None:
        self.open_browser()

    def _toggle_alerts(self, icon, _item) -> None:
        self.settings.set_alerts_paused(not self.settings.alerts_paused)
        icon.update_menu()

    def _exit(self, icon, _item) -> None:
        icon.stop()

    def run(self) -> None:
        self.icon.run()

    def stop(self) -> None:
        self.icon.stop()

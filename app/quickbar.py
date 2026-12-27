"""Small native search and command window, backed by Scar's local API."""

from __future__ import annotations

import json
import locale
import os
import queue
import threading
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import ProxyHandler, Request, build_opener

from PySide6.QtCore import (QEasingCurve, QEvent, QObject, QParallelAnimationGroup, QPoint,
                            QPropertyAnimation, Qt, QTimer, QVariantAnimation)
from PySide6.QtGui import QCursor, QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QLayout, QLineEdit,
                               QListWidget, QListWidgetItem, QPlainTextEdit, QVBoxLayout, QWidget)

from .quickbar_widgets import (ACCENT, DISPLAY_FONTS, MUTED, STYLE, Button, Card, Mascot, ModeIcon, ResultDelegate,
                               SearchBox, animations_enabled, font, icon)

SPRITES = Path(__file__).resolve().parents[1] / "static" / "sprites"
CARD_WIDTH = 690


def request_api(base_url: str, path: str, payload: dict | None = None, timeout: int | None = None) -> dict:
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = Request(base_url + path, data=body,
                      headers={"Content-Type": "application/json"} if body is not None else {})
    try:
        with build_opener(ProxyHandler({})).open(request, timeout=timeout or (45 if body else 5)) as response:
            return json.load(response)
    except HTTPError as error:
        try:
            detail = json.load(error).get("detail", str(error))
        except (ValueError, OSError):
            detail = str(error)
        raise RuntimeError(detail) from error


def display_item(item) -> str:
    if isinstance(item, dict):
        return str(item.get("title") or item.get("path") or item.get("name") or item)
    return str(item)


class _Window(Card):
    """Frameless window: Escape hides it and dragging the header moves it."""

    def __init__(self, on_escape):
        super().__init__()
        self.on_escape = on_escape
        self.drag_from: QPoint | None = None
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFont(font(12))
        self.setStyleSheet(STYLE)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key_Escape:
            self.on_escape()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and event.position().y() < 90:
            self.drag_from = event.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, event) -> None:
        if self.drag_from is not None:
            self.move(event.globalPosition().toPoint() - self.drag_from)

    def mouseReleaseEvent(self, _event) -> None:
        self.drag_from = None


class _InputFilter(QObject):
    """Arrow keys move through results without leaving the search field."""

    def __init__(self, bar):
        super().__init__()
        self.bar = bar

    def eventFilter(self, watched, event) -> bool:
        if event.type() in (QEvent.FocusIn, QEvent.FocusOut):
            watched.parentWidget().set_focused(event.type() == QEvent.FocusIn)
        if event.type() == QEvent.KeyPress and event.key() in (Qt.Key_Up, Qt.Key_Down):
            self.bar._move_selection(1 if event.key() == Qt.Key_Down else -1)
            return True
        return False


class _HelpClicks(QObject):
    """A click on a row's "?" badge opens its help."""

    def __init__(self, bar):
        super().__init__()
        self.bar = bar

    def eventFilter(self, watched, event) -> bool:
        if event.type() == QEvent.MouseButtonRelease and event.position().x() >= watched.width() - 48:
            index = self.bar.list.indexAt(event.position().toPoint()).row()
            if 0 <= index < len(self.bar.rows) and self.bar.rows[index].get("help"):
                self.bar._request_help(self.bar.rows[index]["help"])
                return True
        return False


class QuickBar:
    # "running", "paused" or None when there is no live monitor.
    live_state: str | None = None
    live_id = 0
    help_id = 0

    def __init__(self, settings, open_browser, base_url: str):
        self.settings = settings
        self.open_browser = open_browser
        self.base_url = base_url
        system_language = locale.getlocale()[0] or ""
        self.language = "pt" if system_language.lower().startswith("pt") else "en"
        self.pt = self.language == "pt"
        self.events: queue.Queue = queue.Queue()
        self.rows: list[dict] = []
        self.mode = "files"
        self.search_id = 0
        self.command_id = 0
        self.confirm_token: str | None = None
        self.conversation_id: str | None = None

        self.app = QApplication.instance() or QApplication([])
        self.app.setQuitOnLastWindowClosed(False)
        self.animate = animations_enabled()
        self._build()

        self.search_timer = QTimer(singleShot=True, interval=180)
        self.search_timer.timeout.connect(
            lambda: self._search(self.input.text().strip(), self.search_id))
        self.poll_timer = QTimer(interval=40)
        self.poll_timer.timeout.connect(self._poll)
        self.poll_timer.start()
        self.live_timer = QTimer(singleShot=True, interval=2000)
        self.live_timer.timeout.connect(self._fetch_system)

    def _tr(self, portuguese: str, english: str) -> str:
        return portuguese if self.pt else english

    def _build(self) -> None:
        self.window = _Window(self.hide)
        self.window.setWindowTitle(self._tr("Scar · Barra rápida", "Scar · Quick bar"))
        layout = QVBoxLayout(self.window)
        margin = Card.MARGIN + 18
        ring = SearchBox.RING
        layout.setContentsMargins(margin - ring, Card.MARGIN + 12, margin - ring, Card.MARGIN + 14)
        layout.setSpacing(0)
        layout.setSizeConstraint(QLayout.SetFixedSize)

        header = QHBoxLayout()
        header.setSpacing(10)
        header.setContentsMargins(ring, 0, ring, 0)
        self.mascot = Mascot(SPRITES, self.animate)
        header.addWidget(self.mascot)
        titles = QVBoxLayout()
        titles.setSpacing(1)
        titles.addStretch()
        title = QLabel("SCAR")
        title.setObjectName("title")
        title.setFont(font(19, families=DISPLAY_FONTS))
        titles.addWidget(title)
        subtitle = QLabel(self._tr("Busque arquivos ou use > para comandos",
                                   "Search files or use > for commands"))
        subtitle.setObjectName("subtitle")
        titles.addWidget(subtitle)
        titles.addStretch()
        header.addLayout(titles)
        header.addStretch()
        close = self._button("", "fa6s.xmark", self.hide, "close", MUTED)
        close.setToolTip(self._tr("Fechar (Esc)", "Close (Esc)"))
        close.setAccessibleName(self._tr("Fechar", "Close"))
        header.addWidget(close, 0, Qt.AlignTop)
        layout.addLayout(header)
        layout.addSpacing(10 - ring)

        # The box paints a focus ring inside its edges, so it is slightly wider than the content.
        search = SearchBox(self.animate)
        search.setFixedSize(CARD_WIDTH - 36 + 2 * ring, 58)
        row = QHBoxLayout(search)
        row.setContentsMargins(19, 0, 15, 0)
        row.setSpacing(12)
        self.mode_icon = ModeIcon(self.animate)
        row.addWidget(self.mode_icon)
        self.input = QLineEdit()
        self.input.setPlaceholderText(self._tr("Nome do arquivo ou > comando", "File name or > command"))
        self.input.setMaxLength(500)
        self.input.textEdited.connect(self._on_type)
        self.input.returnPressed.connect(self._submit)
        self.input_filter = _InputFilter(self)
        self.input.installEventFilter(self.input_filter)
        row.addWidget(self.input)
        keycap = QLabel("ESC")
        keycap.setObjectName("keycap")
        keycap.setFixedHeight(22)
        row.addWidget(keycap, 0, Qt.AlignVCenter)
        layout.addWidget(search)
        self._set_mode_icon()

        layout.addSpacing(8 - ring)

        self.status = QLabel()
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        self.status.setFixedWidth(CARD_WIDTH - 36)
        self.status.setIndent(4)
        layout.addWidget(self.status, 0, Qt.AlignHCenter)
        self.status_opacity = QGraphicsOpacityEffect(self.status)
        self.status_opacity.setEnabled(False)
        self.status.setGraphicsEffect(self.status_opacity)
        self.status_fade = QPropertyAnimation(self.status_opacity, b"opacity", self.window)
        self.status_fade.setDuration(260 if self.animate else 0)
        self.status_fade.setStartValue(0.0)
        self.status_fade.setEndValue(1.0)
        # The effect is only active while fading, so resting text stays sharp.
        self.status_fade.finished.connect(lambda: self.status_opacity.setEnabled(False))
        layout.addSpacing(8)

        self.list = QListWidget()
        self.list.setFixedWidth(CARD_WIDTH - 36)
        self.list.setFixedHeight(0)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setMouseTracking(True)
        self.delegate = ResultDelegate(self.list, self.animate)
        self.list.setItemDelegate(self.delegate)
        self.list.itemActivated.connect(lambda _: self._open_folder())
        layout.addWidget(self.list, 0, Qt.AlignHCenter)
        self.resize_animation = QVariantAnimation(self.window, duration=220 if self.animate else 0)
        self.resize_animation.setEasingCurve(QEasingCurve.OutCubic)
        self.resize_animation.valueChanged.connect(self.list.setFixedHeight)

        self.help_clicks = _HelpClicks(self)
        self.list.viewport().installEventFilter(self.help_clicks)
        self.help_view = QPlainTextEdit()
        self.help_view.setReadOnly(True)
        self.help_view.setFixedSize(CARD_WIDTH - 36, 280)
        self.help_view.setStyleSheet("QPlainTextEdit { background: #292928; color: #f1f0ec; border: 1px solid #3c3b39;"
                                     " border-radius: 10px; padding: 8px; font-size: 12px; }")
        self.help_view.hide()
        layout.addWidget(self.help_view, 0, Qt.AlignHCenter)

        divider = QFrame()
        divider.setObjectName("divider")
        divider.setFixedSize(CARD_WIDTH - 36, 1)
        layout.addWidget(divider, 0, Qt.AlignHCenter)
        layout.addSpacing(12)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        actions.setContentsMargins(ring, 0, ring, 0)
        self.primary = self._button(self._tr("Abrir pasta", "Open folder"), "fa6s.folder-open",
                                    self._submit, "primary")
        actions.addWidget(self.primary)
        actions.addWidget(self._button(self._tr("Copiar caminho", "Copy path"), "fa6s.copy", self._copy_path))
        self.confirm_button = self._button(self._tr("Confirmar", "Confirm"), "fa6s.check",
                                           self._confirm, "confirm")
        self.cancel_button = self._button(self._tr("Cancelar", "Cancel"), "fa6s.ban", self._cancel_confirm)
        for button in (self.confirm_button, self.cancel_button):
            actions.addWidget(button)
            button.hide()
        self.pause_button = self._button(self._tr("Pausar", "Pause"), "fa6s.pause", self._toggle_live)
        self.stop_button = self._button(self._tr("Parar", "Stop"), "fa6s.stop", self._stop_live)
        self.sys_help_button = self._button(self._tr("Ajuda", "Help"), "fa6s.question",
                                            lambda: self._request_help("sys"))
        self.close_help_button = self._button(self._tr("Fechar ajuda", "Close help"), "fa6s.xmark", self._close_help)
        for button in (self.pause_button, self.stop_button, self.sys_help_button, self.close_help_button):
            actions.addWidget(button)
            button.hide()
        actions.addStretch()
        actions.addWidget(self._button(self._tr("Abrir Scar", "Open Scar"),
                                       "fa6s.arrow-up-right-from-square", self.open_browser))
        layout.addLayout(actions)
        QShortcut(QKeySequence("Ctrl+Shift+C"), self.window, activated=self._copy_path)
        QShortcut(QKeySequence("F1"), self.window, activated=self._help_selected)

        self.fade = QPropertyAnimation(self.window, b"windowOpacity")
        self.slide = QPropertyAnimation(self.window, b"pos")
        self.entrance = QParallelAnimationGroup()
        for animation in (self.fade, self.slide):
            animation.setEasingCurve(QEasingCurve.OutCubic)
            self.entrance.addAnimation(animation)
        self.closing = False
        self.entrance.finished.connect(self._after_animation)
        self._set_status(self._tr("Digite um nome de arquivo.", "Type a file name."))

    def _button(self, label, icon_id, action, name="", color="#f1f0ec"):
        button = Button(label, name, self.animate)
        button.setObjectName(name)
        button.setIcon(icon(icon_id, "#ffffff" if name in {"primary", "confirm"} else color))
        button.setCursor(Qt.PointingHandCursor)
        button.setFocusPolicy(Qt.TabFocus)
        button.setAutoDefault(False)
        button.clicked.connect(lambda _checked=False: action())
        return button

    def request_show(self) -> None:
        self.events.put(("show", None))

    def request_stop(self) -> None:
        self.events.put(("stop", None))

    def run(self) -> None:
        self.app.exec()

    def close(self) -> None:
        self._stop_live()
        self.poll_timer.stop()
        self.window.close()
        self.window.deleteLater()

    def hide(self) -> None:
        if not self.window.isVisible() or self.closing:
            return
        if self.live_state == "running":
            self._toggle_live()  # No polling while hidden; Resume is offered on return.
        self.closing = True
        position = self.window.pos()
        self._animate_window(self.window.windowOpacity(), 0.0, position, position + QPoint(0, -10), 120)

    def _show(self) -> None:
        self.poll_timer.setInterval(40)
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        area = screen.availableGeometry()
        self.closing = False
        self.window.adjustSize()
        target = QPoint(area.x() + (area.width() - self.window.sizeHint().width()) // 2,
                        area.y() + max(20, area.height() // 6))
        self.window.setWindowOpacity(0.0 if self.animate else 1.0)
        self.window.move(target)
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()
        self.mascot.start()
        self.mascot.hop()
        self.input.setFocus()
        self.input.selectAll()
        self.delegate.replay()
        self._animate_window(0.0, 1.0, target + QPoint(0, -18), target, 220)

    def _animate_window(self, start, end, from_pos, to_pos, duration) -> None:
        self.entrance.stop()
        duration = duration if self.animate else 0
        for animation, first, last in ((self.fade, start, end), (self.slide, from_pos, to_pos)):
            animation.setDuration(duration)
            animation.setStartValue(first)
            animation.setEndValue(last)
        self.entrance.start()

    def _after_animation(self) -> None:
        if self.closing:
            self.closing = False
            self.mascot.stop()
            self.window.hide()
            self.poll_timer.setInterval(250)

    def _poll(self) -> None:
        try:
            while True:
                kind, payload = self.events.get_nowait()
                if kind == "stop":
                    self.app.quit()
                    return
                if kind == "show":
                    self._show()
                elif kind == "search" and payload[0] == self.search_id:
                    self._show_search(payload[1])
                elif kind == "command" and payload[0] == self.command_id:
                    self._show_command(payload[1])
                elif kind == "system" and payload[0] == self.live_id:
                    self._show_system(payload[1])
                elif kind == "help" and payload[0] == self.help_id:
                    self._show_help(payload[1])
        except queue.Empty:
            pass

    def _set_status(self, message: str) -> None:
        self.status.setText(message)
        self.status.ensurePolished()
        self.status.setFixedHeight(min(240, max(18, self.status.heightForWidth(CARD_WIDTH - 36))))

    def _set_busy(self, busy: bool) -> None:
        self.mascot.set_busy(busy)

    def _reveal_status(self) -> None:
        self.status_fade.stop()
        self.status_opacity.setOpacity(0.0)
        self.status_opacity.setEnabled(True)
        self.status_fade.start()

    def _set_mode_icon(self) -> None:
        name = "fa6s.terminal" if self.mode == "command" else "fa6s.magnifying-glass"
        self.mode_icon.set_icon(name)

    def _set_rows(self, rows: list[dict]) -> None:
        self.rows = rows
        self.list.clear()
        for row in rows:
            item = QListWidgetItem()
            item.setData(Qt.UserRole, row)
            self.list.addItem(item)
        if rows:
            self.list.setCurrentRow(0)
            self.delegate.replay()
        self.resize_animation.stop()
        self.resize_animation.setStartValue(self.list.height())
        self.resize_animation.setEndValue(min(len(rows), 6) * ResultDelegate.ROW)
        self.resize_animation.start()

    def _move_selection(self, step: int) -> None:
        if self.rows:
            self.list.setCurrentRow((self.list.currentRow() + step) % len(self.rows))

    def _on_type(self, _text: str) -> None:
        self.search_timer.stop()
        self.search_id += 1
        self._stop_live()
        self._close_help()
        self.confirm_token = None
        self._set_confirm_buttons(False)
        self._set_busy(False)
        value = self.input.text().strip()
        self.mode = "command" if value.startswith(">") else "files"
        self._set_mode_icon()
        command = self.mode == "command"
        self.primary.setText(self._tr("Executar", "Run") if command else self._tr("Abrir pasta", "Open folder"))
        self.primary.setIcon(icon("fa6s.play" if command else "fa6s.folder-open", "#ffffff"))
        self._set_rows([])
        if command:
            self._set_status(self._tr("Enter executa o comando existente.", "Enter runs an existing command."))
        elif value:
            self._set_status(self._tr("Buscando…", "Searching…"))
            self._set_busy(True)
            self.search_timer.start()
        else:
            self._set_status(self._tr("Digite um nome de arquivo.", "Type a file name."))

    def _search(self, value: str, token: int) -> None:
        def work():
            try:
                result = request_api(self.base_url, "/api/quick-search?" + urlencode({"q": value}))
                self.events.put(("search", (token, result)))
            except (OSError, RuntimeError, ValueError) as error:
                self.events.put(("search", (token, {"error": str(error)})))
        threading.Thread(target=work, name="scar-quick-search", daemon=True).start()

    def _show_search(self, result: dict) -> None:
        self._set_busy(False)
        if "error" in result:
            self._set_status(result["error"])
            self._reveal_status()
            return
        self._set_rows(result.get("results", [])[:30])
        count = len(self.rows)
        if count:
            self.mascot.hop()
        self._set_status(self._tr(f"{count} resultado(s). Enter abre a pasta, sem executar o arquivo.",
                                  f"{count} result(s). Enter opens the folder without running the file."))
        self._reveal_status()

    def _selected_row(self) -> dict | None:
        index = self.list.currentRow()
        if not 0 <= index < len(self.rows):
            return None
        return self.rows[index]

    def _open_folder(self) -> None:
        if self.mode != "files":
            return
        row = self._selected_row()
        if row is None:
            return
        try:
            folder = Path(row["path"] if row["kind"] == "folder" else row["folder"])
            allowed = self.settings.allowed(folder)
            if not allowed.is_dir():
                raise ValueError("Folder is no longer available.")
            os.startfile(str(allowed))
            self.hide()
        except (OSError, ValueError) as error:
            self._set_status(str(error))

    def _copy_path(self) -> None:
        row = self._selected_row()
        if not row:
            return
        QGuiApplication.clipboard().setText(row.get("path") or display_item(row))
        self._set_status(self._tr("Caminho copiado.", "Path copied."))
        self._reveal_status()
        self.mascot.hop(sparkle=True)

    def _submit(self) -> None:
        if self.mode == "files":
            self._open_folder()
            return
        command = self.input.text().strip()[1:].strip()
        if not command:
            return
        self._stop_live()
        self._close_help()
        self.command_id += 1
        token = self.command_id
        self._set_status(self._tr("Executando…", "Running…"))
        self._set_rows([])
        self._set_confirm_buttons(False)
        self._set_busy(True)

        def work():
            try:
                result = request_api(self.base_url, "/api/command", {"command": command, "language": self.language})
            except (OSError, RuntimeError, ValueError) as error:
                result = {"ok": False, "message": str(error)}
            self.events.put(("command", (token, result)))
        threading.Thread(target=work, name="scar-quick-command", daemon=True).start()

    def _show_command(self, result: dict) -> None:
        self._set_busy(False)
        if result.get("ok", True):
            self.mascot.hop(sparkle=True)
        self._set_status(str(result.get("message", ""))[:500])
        self._reveal_status()
        self.conversation_id = result.get("conversation_id", self.conversation_id)
        self.confirm_token = result.get("confirm")
        self._set_confirm_buttons(self.confirm_token is not None)
        items = result.get("items") or result.get("options") or []
        if isinstance(items, dict):
            items = [f"{key}: {value}" for key, value in items.items()]
        if result.get("item_style") == "commands":
            self._set_rows([{"path": str(item), **({} if str(item).startswith("Português:") else {"help": str(item)})}
                            for item in items])
            return
        self._set_rows([{"path": display_item(item)[:500]} for item in items[:30]])
        if result.get("live") == "sys":
            self._start_live()

    def _start_live(self) -> None:
        self.live_state = "running"
        self.live_id += 1
        self._set_live_buttons()
        self.live_timer.start()

    def _toggle_live(self) -> None:
        self.live_id += 1  # Discards any sample still in flight.
        self.live_timer.stop()
        if self.live_state == "running":
            self.live_state = "paused"
        else:
            self.live_state = "running"
            self._fetch_system()
        self._set_live_buttons()

    def _stop_live(self) -> None:
        if self.live_state is None:
            return
        self.live_state = None
        self.live_id += 1
        self.live_timer.stop()
        self._set_live_buttons()

    def _set_live_buttons(self) -> None:
        live = self.live_state is not None
        for button in (self.pause_button, self.stop_button, self.sys_help_button):
            button.setVisible(live)
        paused = self.live_state == "paused"
        self.pause_button.setText(self._tr("Retomar", "Resume") if paused else self._tr("Pausar", "Pause"))
        self.pause_button.setIcon(icon("fa6s.play" if paused else "fa6s.pause", "#f1f0ec"))

    def _fetch_system(self) -> None:
        token = self.live_id

        def work():
            try:
                sample = request_api(self.base_url, "/api/system?" + urlencode({"language": self.language}))
            except (OSError, RuntimeError, ValueError) as error:
                sample = {"ok": False, "message": str(error)}
            self.events.put(("system", (token, sample)))
        threading.Thread(target=work, name="scar-quick-system", daemon=True).start()

    def _show_system(self, sample: dict) -> None:
        """Update in place, so rows do not replay their entrance on every sample."""
        if self.live_state != "running":
            return
        self._set_status(str(sample.get("message", ""))[:500])
        rows = [{"path": str(item)} for item in sample.get("items", [])]
        if rows and len(rows) == self.list.count():
            self.rows = rows
            for index, row in enumerate(rows):
                self.list.item(index).setData(Qt.UserRole, row)
        elif rows:
            self._set_rows(rows)
        # Scheduled only after a reply, so requests never pile up.
        self.live_timer.start()

    def _help_selected(self) -> None:
        row = self._selected_row()
        if row and row.get("help"):
            self._request_help(row["help"])
        elif self.live_state is not None:
            self._request_help("sys")

    def _request_help(self, command: str) -> None:
        if self.live_state == "running":
            self._toggle_live()
        self.help_id += 1
        token = self.help_id

        def work():
            query = urlencode({"command": command, "language": self.language})
            try:
                info = request_api(self.base_url, "/api/command-help?" + query, timeout=10)
            except (OSError, RuntimeError, ValueError) as error:
                info = {"error": str(error)}
            self.events.put(("help", (token, info)))
        threading.Thread(target=work, name="scar-quick-help", daemon=True).start()

    def _show_help(self, info: dict) -> None:
        if "error" in info:
            text = info["error"]
        else:
            lines = [info["command"], "",
                     self._tr("Pra que serve", "What it is for"), info["purpose"], "",
                     self._tr("Como usar", "How to use"), info["how"]]
            if info["examples"]:
                lines += ["", self._tr("Exemplos para digitar", "Examples to type")]
                for example in info["examples"]:
                    lines += ["", example["command"], example["text"]]
            text = "\n".join(lines)
        self.list.hide()
        self.help_view.setPlainText(text)
        self.help_view.show()
        self.close_help_button.show()

    def _close_help(self) -> None:
        if not hasattr(self, "help_view") or self.help_view.isHidden():
            return
        self.help_id += 1
        self.help_view.hide()
        self.close_help_button.hide()
        self.list.show()

    def _set_confirm_buttons(self, visible: bool) -> None:
        self.confirm_button.setVisible(visible)
        self.cancel_button.setVisible(visible)

    def _confirm(self) -> None:
        if not self.confirm_token:
            return
        token, conversation_id = self.confirm_token, self.conversation_id
        self.confirm_token = None
        self._set_confirm_buttons(False)
        self.command_id += 1
        request_id = self.command_id
        self._set_status(self._tr("Confirmando…", "Confirming…"))
        self._set_busy(True)

        def work():
            try:
                result = request_api(self.base_url, "/api/confirm", {"token": token, "conversation_id": conversation_id})
            except (OSError, RuntimeError, ValueError) as error:
                result = {"ok": False, "message": str(error)}
            self.events.put(("command", (request_id, result)))
        threading.Thread(target=work, name="scar-quick-confirm", daemon=True).start()

    def _cancel_confirm(self) -> None:
        self.confirm_token = None
        self._set_confirm_buttons(False)
        self._set_status(self._tr("Ação cancelada.", "Action canceled."))
        self._reveal_status()

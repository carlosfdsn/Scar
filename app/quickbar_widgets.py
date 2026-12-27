"""Painted widgets and theme for the quick bar."""

from __future__ import annotations

import ctypes
import math
import os
from pathlib import Path

os.environ.setdefault("QT_API", "pyside6")

import qtawesome as qta
from PySide6.QtCore import QEasingCurve, QPointF, QRect, QRectF, QSize, Qt, QTimer, QVariantAnimation
from PySide6.QtGui import QColor, QFont, QFontMetrics, QImageReader, QLinearGradient, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QFrame, QPushButton, QStyle, QStyledItemDelegate, QWidget

BG, PANEL, TEXT, MUTED, ACCENT = "#20201f", "#292928", "#f1f0ec", "#a19e99", "#e9473e"
BORDER, FAINT = "#3c3b39", "#85827e"
# Windows 11 ships the Variable family; Windows 10 falls back to Segoe UI.
TEXT_FONTS = ["Segoe UI Variable Text", "Segoe UI"]
DISPLAY_FONTS = ["Segoe UI Variable Display", "Segoe UI"]

STYLE = f"""
QLabel {{ color: {MUTED}; font-size: 12px; background: transparent; }}
QLabel#title {{ color: {TEXT}; font-size: 19px; font-weight: 700; letter-spacing: 4px; }}
QLabel#subtitle {{ color: {MUTED}; font-size: 12px; }}
QLabel#keycap {{ color: {MUTED}; font-size: 10px; font-weight: 600; letter-spacing: 1px;
                 background: #313130; border: 1px solid #3c3b39; border-bottom-width: 2px;
                 border-radius: 5px; padding: 2px 6px; }}
QLineEdit {{ background: transparent; border: none; padding: 0; color: {TEXT}; font-size: 17px;
             placeholder-text-color: {FAINT}; selection-background-color: {ACCENT}; }}
QFrame#divider {{ background: #3c3b39; border: none; }}
QListWidget {{ background: transparent; border: none; outline: none; }}
QScrollBar:vertical {{ width: 6px; background: transparent; }}
QScrollBar::handle:vertical {{ background: #55534f; border-radius: 3px; min-height: 24px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
"""


def font(pixels: int, weight=QFont.Normal, families=TEXT_FONTS) -> QFont:
    result = QFont()
    result.setFamilies(families)
    result.setPixelSize(pixels)
    result.setWeight(weight)
    return result


def mix(start: QColor, end: QColor, amount: float) -> QColor:
    return QColor.fromRgbF(*(a + (b - a) * amount
                             for a, b in zip(start.getRgbF(), end.getRgbF())))


FILE_ICONS = {
    "fa6s.file-pdf": {".pdf"},
    "fa6s.file-image": {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp"},
    "fa6s.file-video": {".mp4", ".mkv", ".mov", ".avi", ".webm"},
    "fa6s.file-audio": {".mp3", ".wav", ".flac", ".ogg", ".m4a"},
    "fa6s.file-zipper": {".zip", ".rar", ".7z", ".tar", ".gz", ".tgz"},
    "fa6s.file-code": {".py", ".js", ".ts", ".go", ".cs", ".html", ".css", ".json", ".yml", ".toml", ".sh"},
    "fa6s.file-word": {".doc", ".docx", ".odt"},
    "fa6s.file-excel": {".xls", ".xlsx", ".csv", ".ods"},
    "fa6s.file-powerpoint": {".ppt", ".pptx"},
    "fa6s.file-lines": {".txt", ".md", ".log"},
    "fa6s.gear": {".exe", ".msi", ".bat", ".cmd", ".ps1"},
}


def icon_name(row: dict) -> str:
    kind = row.get("kind")
    if kind == "folder":
        return "fa6s.folder"
    if kind != "file":
        return "fa6s.angle-right"
    suffix = Path(row.get("path", "")).suffix.lower()
    return next((name for name, group in FILE_ICONS.items() if suffix in group), "fa6s.file")


def icon(name: str, color: str = TEXT):
    return qta.icon(name, color=color)


def animations_enabled() -> bool:
    """Follow the Windows 'Animation effects' accessibility setting."""
    if os.name != "nt":
        return True
    enabled = ctypes.c_int(1)
    ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(enabled), 0)
    return bool(enabled.value)


class Card(QFrame):
    """Rounded panel with a soft shadow, painted once per size to keep child animations cheap."""

    MARGIN = 18
    RADIUS = 16

    def __init__(self):
        super().__init__()
        self._cache: QPixmap | None = None

    def paintEvent(self, _event) -> None:
        ratio = self.devicePixelRatioF()
        size = self.size() * ratio
        if self._cache is None or self._cache.size() != size:
            self._cache = QPixmap(size)
            self._cache.setDevicePixelRatio(ratio)
            self._cache.fill(Qt.transparent)
            self._render(self._cache)
        QPainter(self).drawPixmap(0, 0, self._cache)

    def _render(self, target: QPixmap) -> None:
        painter = QPainter(target)
        painter.setRenderHint(QPainter.Antialiasing)
        body = QRectF(self.rect()).adjusted(self.MARGIN, self.MARGIN, -self.MARGIN, -self.MARGIN)
        painter.setPen(Qt.NoPen)
        # One-pixel layers give a gradual falloff without visible rings.
        for spread in range(self.MARGIN - 4, 0, -1):
            painter.setBrush(QColor(0, 0, 0, 1 + (self.MARGIN - 4 - spread) // 2))
            painter.drawRoundedRect(body.adjusted(-spread, -spread + 4, spread, spread + 4),
                                    self.RADIUS + spread, self.RADIUS + spread)
        painter.setBrush(QColor(BG))
        painter.setPen(QPen(QColor(BORDER), 1))
        painter.drawRoundedRect(body.adjusted(0.5, 0.5, -0.5, -0.5), self.RADIUS, self.RADIUS)
        painter.end()


class _Transition:
    """A 0..1 value that eases towards its target."""

    def __init__(self, widget: QWidget, animate: bool, duration: int = 150,
                 curve=QEasingCurve.OutCubic):
        self.value = 0.0
        self.animation = QVariantAnimation(widget, duration=duration if animate else 0)
        self.animation.setEasingCurve(curve)
        self.animation.valueChanged.connect(lambda value: (setattr(self, "value", value), widget.update()))

    def to(self, target: float) -> None:
        self.animation.stop()
        self.animation.setStartValue(float(self.value))
        self.animation.setEndValue(float(target))
        self.animation.start()


class SearchBox(QFrame):
    """Search field background with a soft red ring that fades in on focus."""

    RING = 3

    def __init__(self, animate: bool):
        super().__init__()
        self.focus = _Transition(self, animate)

    def set_focused(self, focused: bool) -> None:
        self.focus.to(1.0 if focused else 0.0)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        inset = self.RING + 0.5
        body = QRectF(self.rect()).adjusted(inset, inset, -inset, -inset)
        if self.focus.value > 0:
            painter.setPen(QPen(QColor(233, 71, 62, int(36 * self.focus.value)), self.RING))
            painter.setBrush(Qt.NoBrush)
            painter.drawRoundedRect(body.adjusted(-2, -2, 2, 2), 14, 14)
        painter.setBrush(QColor(PANEL))
        painter.setPen(QPen(mix(QColor(BORDER), QColor("#b9433c"), self.focus.value), 1))
        painter.drawRoundedRect(body, 12, 12)


class Button(QPushButton):
    """Push button whose hover and press colors fade instead of jumping."""

    # variant: (rest fill, hover fill, rest border, hover border)
    VARIANTS = {
        "primary": ("#e9473e", "#f25a51", "#e9473e", "#f25a51"),
        "confirm": ("#e9473e", "#f25a51", "#e9473e", "#f25a51"),
        "": ("#00f1f0ec", "#12f1f0ec", BORDER, "#6a6762"),
        "close": ("#00e9473e", "#2ee9473e", "#00e9473e", "#55e9473e"),
    }

    def __init__(self, label: str, variant: str, animate: bool):
        super().__init__(label)
        self.variant = variant
        self.hover = _Transition(self, animate)
        self.press = _Transition(self, animate, 110)
        self.appear = _Transition(self, animate, 240)
        self.appear.value = 1.0
        self.pressed.connect(lambda: self.press.to(1.0))
        self.released.connect(lambda: self.press.to(0.0))
        self.setFont(font(12, QFont.DemiBold))

    def enterEvent(self, event) -> None:
        self.hover.to(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self.hover.to(0.0)
        super().leaveEvent(event)

    def showEvent(self, event) -> None:
        self.appear.value = 0.0
        self.appear.to(1.0)
        super().showEvent(event)

    def hideEvent(self, event) -> None:
        self.hover.animation.stop()
        self.hover.value = 0.0
        self.press.animation.stop()
        self.press.value = 0.0
        super().hideEvent(event)

    def sizeHint(self) -> QSize:
        if self.variant == "close":
            return QSize(28, 28)
        return QSize(QFontMetrics(self.font()).horizontalAdvance(self.text()) + 50, 34)

    minimumSizeHint = sizeHint

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        fill, fill_hover, edge, edge_hover = map(QColor, self.VARIANTS[self.variant])
        amount = self.hover.value
        background = mix(fill, fill_hover, amount)
        if self.isDown():
            background = background.darker(125)
        painter.setOpacity(self.appear.value)
        scale = 1 - 0.05 * self.press.value
        painter.translate(self.width() / 2, self.height() / 2 + (1 - self.appear.value) * 6)
        painter.scale(scale, scale)
        painter.translate(-self.width() / 2, -self.height() / 2)
        body = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        keyboard_focus = self.hasFocus()
        painter.setBrush(background)
        painter.setPen(QPen(QColor("#ff948d") if keyboard_focus else mix(edge, edge_hover, amount), 1))
        painter.drawRoundedRect(body, 9, 9)

        side = 14 if self.variant == "close" else 13
        width = QFontMetrics(self.font()).horizontalAdvance(self.text())
        total = side + (8 + width if self.text() else 0)
        left = (self.width() - total) // 2
        if self.variant == "close":
            painter.setOpacity(self.appear.value * (0.65 + 0.35 * amount))
        self.icon().paint(painter, QRect(left, (self.height() - side) // 2, side, side))
        painter.setFont(self.font())
        painter.setPen(QColor(TEXT))
        painter.drawText(QRect(left + side + 8, 0, width + 2, self.height()), Qt.AlignVCenter, self.text())


class Mascot(QWidget):
    """Scar's sprite: breathes when idle, types while working, hops when something goes well."""

    def __init__(self, sprites: Path, animate: bool):
        super().__init__()
        self.animate = animate
        self.setFixedSize(60, 60)
        names = ["scar-idle.png"] + [f"scar-working-{n:02d}.png" for n in range(1, 5)]
        self.sources = [sprites / name for name in names]
        self.frames: list[QPixmap] = []
        self.ratio = 0.0
        self.busy = False
        self.tick = 0
        self.hop_started: int | None = None
        self.sparkle = False
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._step)

    def start(self) -> None:
        if self.animate:
            self.timer.start(33)

    def stop(self) -> None:
        self.timer.stop()

    def set_busy(self, busy: bool) -> None:
        self.busy = busy
        self.update()

    def hop(self, sparkle: bool = False) -> None:
        self.hop_started, self.sparkle = self.tick, sparkle

    def _step(self) -> None:
        self.tick += 1
        if self.hop_started is not None and self.tick - self.hop_started > 18:
            self.hop_started = None
        self.update()

    def _frames(self) -> list[QPixmap]:
        """Sprites resampled once, straight to the screen's physical pixels."""
        ratio = self.devicePixelRatioF()
        if ratio != self.ratio:
            self.ratio = ratio
            box = round(52 * ratio)
            self.frames = []
            for source in self.sources:
                reader = QImageReader(str(source))
                reader.setScaledSize(reader.size().scaled(box, box, Qt.KeepAspectRatio))
                frame = QPixmap.fromImage(reader.read())
                frame.setDevicePixelRatio(ratio)
                self.frames.append(frame)
        return self.frames

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        frames = self._frames()
        pixmap = frames[1 + (self.tick // 4) % 4] if self.busy else frames[0]
        width, height = pixmap.width() / self.ratio, pixmap.height() / self.ratio
        dy = math.sin(self.tick / 14) * 2 if self.animate else 0.0
        progress = None if self.hop_started is None else (self.tick - self.hop_started) / 18
        if progress is not None:
            dy -= math.sin(min(1.0, progress * 1.25) * math.pi) * 6
        # Whole physical pixels, so the pixel art is never resampled while moving.
        x = round(((self.width() - width) / 2) * self.ratio) / self.ratio
        y = round(((self.height() - height) / 2 + dy) * self.ratio) / self.ratio
        painter.drawPixmap(QPointF(x, y), pixmap)
        if progress is not None and self.sparkle:
            self._paint_sparkles(painter, progress)

    def _paint_sparkles(self, painter: QPainter, progress: float) -> None:
        """Small pixel crosses that drift away from the cat and fade."""
        painter.setOpacity(max(0.0, 1 - progress))
        for x, y, color in ((9, 16, TEXT), (51, 11, ACCENT), (53, 38, TEXT), (7, 40, ACCENT)):
            x = round(x + (x - 30) * 0.15 * progress)
            y = round(y - 8 * progress)
            painter.fillRect(x - 3, y - 1, 6, 2, QColor(color))
            painter.fillRect(x - 1, y - 3, 2, 6, QColor(color))


class ModeIcon(QWidget):
    """Search / terminal icon that pops and turns into place when the mode changes."""

    def __init__(self, animate: bool):
        super().__init__()
        self.setFixedSize(22, 22)
        self.name = ""
        self.pop = _Transition(self, animate, 260, QEasingCurve.OutBack)

    def set_icon(self, name: str) -> None:
        if name == self.name:
            return
        self.name = name
        self.pop.value = 0.0
        self.pop.to(1.0)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.translate(11, 11)
        painter.rotate((1 - self.pop.value) * -60)
        scale = 0.4 + 0.6 * self.pop.value
        painter.scale(scale, scale)
        icon(self.name, ACCENT).paint(painter, QRect(-10, -10, 20, 20))


class ResultDelegate(QStyledItemDelegate):
    """Two-line rows with an icon tile that slide in one after another."""

    ROW = 52

    def __init__(self, view, animate: bool):
        super().__init__(view)
        self.elapsed = 1000.0
        self.animate = animate
        self.timeline = QVariantAnimation(self, startValue=0.0, endValue=520.0, duration=520)
        self.timeline.valueChanged.connect(lambda value: (setattr(self, "elapsed", value),
                                                          view.viewport().update()))
        self.highlight = 0.0
        self.glide = QVariantAnimation(self, duration=160 if animate else 0)
        self.glide.setEasingCurve(QEasingCurve.OutCubic)
        self.glide.valueChanged.connect(lambda value: (setattr(self, "highlight", value),
                                                       view.viewport().update()))
        view.currentRowChanged.connect(self._follow)

    def _follow(self, row: int) -> None:
        if row >= 0:
            self.glide.stop()
            self.glide.setStartValue(float(self.highlight))
            self.glide.setEndValue(float(row * self.ROW))
            self.glide.start()

    def replay(self) -> None:
        self.glide.stop()
        self.highlight = 0.0
        if self.animate:
            self.elapsed = 0.0
            self.timeline.stop()
            self.timeline.start()

    def sizeHint(self, _option, _index) -> QSize:
        return QSize(100, self.ROW)

    def paint(self, painter: QPainter, option, index) -> None:
        row = index.data(Qt.UserRole) or {}
        progress = min(1.0, max(0.0, (self.elapsed - min(index.row(), 8) * 35) / 220))
        eased = 1 - (1 - progress) ** 3
        selected = bool(option.state & QStyle.State_Selected)
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setOpacity(eased)
        area = option.rect.adjusted(2, 2, -2, -2).translated(int((1 - eased) * 26), 0)
        painter.setPen(Qt.NoPen)
        if option.state & QStyle.State_MouseOver and not selected:
            painter.setBrush(QColor(PANEL))
            painter.drawRoundedRect(area, 10, 10)
        # Every row paints its own slice of the gliding highlight.
        glow = area.translated(0, int(self.highlight) - index.row() * self.ROW)
        if glow.intersects(option.rect):
            painter.save()
            painter.setClipRect(option.rect)
            painter.setBrush(QColor("#3d2b29"))
            painter.drawRoundedRect(glow, 10, 10)
            painter.setBrush(QColor(ACCENT))
            painter.drawRoundedRect(QRect(glow.left(), glow.top() + 12, 3, glow.height() - 24), 1.5, 1.5)
            painter.restore()
        tile = QRect(area.left() + 12, area.top() + 7, 34, 34)
        painter.setBrush(QColor(ACCENT if selected else "#313130"))
        painter.drawRoundedRect(tile, 9, 9)
        icon(icon_name(row), "#ffffff").paint(painter, tile.adjusted(8, 8, -8, -8))

        left = tile.right() + 13
        width = area.right() - left - 12
        if row.get("help"):
            width -= 34
            badge = QRect(area.right() - 34, area.top() + 13, 22, 22)
            painter.setPen(QPen(QColor(ACCENT), 1))
            painter.setBrush(Qt.NoBrush)
            painter.drawEllipse(badge)
            painter.setFont(font(12, QFont.Bold))
            painter.drawText(badge, Qt.AlignCenter, "?")
        subtitle = row.get("folder", "")
        title = row.get("name") or row.get("path", "")
        for text, face, color, top, height in (
            (title, font(13, QFont.DemiBold), TEXT, area.top() + (5 if subtitle else 14), 20),
            (subtitle, font(11), MUTED, area.top() + 25, 17),
        ):
            painter.setFont(face)
            painter.setPen(QColor(color))
            painter.drawText(QRect(left, top, width, height), Qt.AlignVCenter,
                             QFontMetrics(face).elidedText(text, Qt.ElideMiddle, width))
        painter.restore()

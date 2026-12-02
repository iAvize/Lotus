"""Animated launch splash: the Lotus reactor on a navy glass card while the
app starts (also used while a staged update is applied). Frameless, always
on top, closes when the main window is ready after a short minimum so the
animation is glimpsed."""
from __future__ import annotations

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QLinearGradient, QPainter, QPen, QRadialGradient
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from .. import __version__
from . import theme
from .widgets import ReactorWidget


class LotusSplash(QWidget):
    def __init__(self, min_ms: int = 1400, message: str = "Starting…"):
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.SplashScreen)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(380, 440)
        pal = theme.current()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 28, 28, 26)
        layout.setSpacing(8)
        layout.addStretch(1)
        row = QHBoxLayout()
        row.addStretch(1)
        self._reactor = ReactorWidget(self, size=220)
        row.addWidget(self._reactor)
        row.addStretch(1)
        layout.addLayout(row)
        layout.addSpacing(6)

        def label(text: str, css: str) -> QLabel:
            lab = QLabel(text)
            lab.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lab.setStyleSheet(css + " background: transparent;")
            layout.addWidget(lab)
            return lab

        label("LOTUS", f"color: {pal['text']}; font-size: 26px; font-weight: 700;"
                       f" letter-spacing: 9px; font-family: {pal['font_display']};")
        label("Cybersecurity AI", f"color: {pal['accent_glow']}; font-size: 12px; letter-spacing: 2px;")
        layout.addStretch(1)
        self.status = label(message, f"color: {pal['muted']}; font-size: 11px;")
        label(f"v{__version__} · beta", f"color: {pal['dim']}; font-size: 10px;")
        self._min_ms = min_ms

    def set_message(self, text: str):
        self.status.setText(text)

    def paintEvent(self, event):
        pal = theme.current()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        bg = QColor(pal["window"])
        bg.setAlpha(250)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(bg)
        p.drawRoundedRect(rect, 22, 22)
        glow = QRadialGradient(QPointF(rect.center().x(), rect.top() + rect.height() * 0.36), rect.width() * 0.7)
        c = QColor(pal["accent_to"])
        c.setAlpha(60)
        glow.setColorAt(0.0, c)
        c.setAlpha(0)
        glow.setColorAt(1.0, c)
        p.setBrush(glow)
        p.drawRoundedRect(rect, 22, 22)
        edge = QLinearGradient(rect.topLeft(), rect.bottomRight())
        a, b = QColor(pal["accent_glow"]), QColor(pal["border_strong"])
        a.setAlpha(140)
        edge.setColorAt(0.0, a)
        edge.setColorAt(0.6, b)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(edge, 1.2))
        p.drawRoundedRect(rect, 22, 22)
        p.end()

    def show(self):
        super().show()
        screen = self.screen()
        if screen:
            g = screen.availableGeometry()
            self.move(g.center() - self.rect().center())

    def finish(self, main_window=None):
        QTimer.singleShot(self._min_ms, self.close)

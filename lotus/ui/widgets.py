"""The Lotus reactor animation (splash screen), colored by the active theme."""
from __future__ import annotations

from PyQt6.QtCore import QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QPainter, QPen, QRadialGradient
from PyQt6.QtWidgets import QWidget

from . import theme


class ReactorWidget(QWidget):
    def __init__(self, parent=None, size: int = 280):
        super().__init__(parent)
        self._tick = 0
        self._size = size
        self.setFixedSize(size, size)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._advance)
        self._timer.start(50)

    def _advance(self):
        self._tick += 1
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = self.width()
        h = self.height()
        center = QRectF(0, 0, w, h).center()

        pal = theme.current()
        glow = QRadialGradient(center, w * 0.48)
        c = QColor(pal["glow1"]); c.setAlpha(70)
        glow.setColorAt(0.0, c)
        c = QColor(pal["glow2"]); c.setAlpha(45)
        glow.setColorAt(0.45, c)
        c = QColor(pal["window"]); c.setAlpha(0)
        glow.setColorAt(1.0, c)
        painter.setBrush(glow)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QRectF(center.x() - w * 0.48, center.y() - w * 0.48, w * 0.96, w * 0.96))

        rings = [
            (0.46, 8, 26, 120, QColor(pal["ring1"])),
            (0.40, 5, -18, 90, QColor(pal["ring2"])),
            (0.34, 12, 14, 70, QColor(pal["ring3"])),
            (0.28, 7, -32, 140, QColor(pal["ring4"])),
        ]
        for radius_frac, width, speed, span, color in rings:
            radius = w * radius_frac
            rect = QRectF(center.x() - radius, center.y() - radius, radius * 2, radius * 2)
            start = (self._tick * speed) % 360
            painter.setPen(QPen(color, width))
            painter.drawArc(rect, int(start * 16), int(span * 16))
            painter.drawArc(rect, int(((start + 180) % 360) * 16), int(span * 8))

        core_radius = w * 0.19
        core_rect = QRectF(center.x() - core_radius, center.y() - core_radius,
                           core_radius * 2, core_radius * 2)
        core_grad = QRadialGradient(core_rect.center(), core_radius)
        c = QColor(pal["core1"]); c.setAlpha(235)
        core_grad.setColorAt(0.0, c)
        c = QColor(pal["core2"]); c.setAlpha(210)
        core_grad.setColorAt(0.55, c)
        c = QColor(pal["core3"]); c.setAlpha(180)
        core_grad.setColorAt(1.0, c)
        painter.setBrush(core_grad)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(core_rect)

        font = QFont(["Segoe UI", "SF Pro Text", "Helvetica Neue", "sans-serif"],
                     max(54, int(w * 0.22)), QFont.Weight.Bold)
        painter.setFont(font)
        painter.setPen(QColor(pal["on_accent"]))
        painter.drawText(core_rect, Qt.AlignmentFlag.AlignCenter, "L")
        painter.end()

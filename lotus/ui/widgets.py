"""The Lotus reactor, the same design as the phone app's Reactor
(mobile/src/ui.tsx): a glowing gradient core inside counter-rotating partial
rings, with a slow breathing pulse. Colours come from the active theme.

Clicking it fires a short, playful pulse on top of the ambient animation.
Every click restarts the pulse, so rapid clicks always respond.
"""
from __future__ import annotations

import math

from PyQt6.QtCore import QElapsedTimer, QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen, QRadialGradient
from PyQt6.QtWidgets import QWidget

from . import theme

SPIN_MS = 9000        # one full ring turn (mobile: 9000)
BREATH_MS = 3200      # one breathe in + out (mobile: 1600 + 1600)
CLICK_MS = 380        # the click pulse


def _ease_in_out_quad(t: float) -> float:
    return 2 * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 2 / 2


def click_bump(t: float) -> float:
    """0..1 elapsed -> extra scale. A quick overshoot that settles back to 0."""
    if t <= 0 or t >= 1:
        return 0.0
    return 0.24 * math.sin(math.pi * t) * (1 - t) ** 0.6


def paint_reactor(p: QPainter, size: float, pal: dict, spin: float, breath: float,
                  bump: float = 0.0, label: str = "") -> None:
    """Draw the reactor in a size x size square at the painter's origin.
    spin and breath are 0..1 phases; bump is the click pulse's extra scale."""
    c = QPointF(size / 2, size / 2)
    glow = QColor(pal["accent_glow"])
    acc_to = QColor(pal["accent_to"])
    acc_from = QColor(pal["accent_from"])
    w = max(1.2, size / 60)

    # Outer hairline.
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(pal["border"]), max(1.0, size / 120)))
    p.drawEllipse(c, size / 2 - 1, size / 2 - 1)

    def arc(diam: float, width: float, color: QColor, start_deg: float, span_deg: float):
        r = diam / 2
        pen = QPen(color, width)
        pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        p.setPen(pen)
        p.drawArc(QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r), int(start_deg * 16), int(span_deg * 16))

    cw = -spin * 360       # Qt angles run counter-clockwise
    ccw = spin * 360
    # Each coloured quarter matches one coloured border side on mobile.
    d1 = size * 0.92 - w
    arc(d1, w, glow, 45 + cw, 90)            # top
    arc(d1, w, acc_to, -45 + cw, 90)         # right
    d2 = size * 0.72 - w
    arc(d2, w, acc_to, 225 + ccw, 90)        # bottom
    arc(d2, w, glow, 135 + ccw, 90)          # left
    d3 = size * 0.54 - w
    arc(d3, w * 0.75, acc_from, 45 + cw, 90)   # top
    arc(d3, w * 0.75, glow, 225 + cw, 90)      # bottom

    scale = 0.92 + 0.14 * _ease_in_out_quad(breath) + bump
    core = size * 0.34 * scale
    r = core / 2

    # Soft glow behind the core (mobile: shadow in the glow colour).
    halo_r = r * 1.9
    halo = QRadialGradient(c, halo_r)
    g = QColor(glow); g.setAlpha(min(255, int(120 + 400 * bump)))
    halo.setColorAt(0.0, g)
    g = QColor(glow); g.setAlpha(0)
    halo.setColorAt(1.0, g)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(halo)
    p.drawEllipse(c, halo_r, halo_r)

    grad = QLinearGradient(c.x(), c.y() - r, c.x(), c.y() + r)
    grad.setColorAt(0.0, glow)
    grad.setColorAt(0.5, acc_to)
    grad.setColorAt(1.0, acc_from)
    p.setBrush(grad)
    p.drawEllipse(c, r, r)
    if bump > 0:
        flash = QColor(255, 255, 255, min(255, int(260 * bump)))
        p.setBrush(flash)
        p.drawEllipse(c, r, r)

    if label:
        font = QFont(["Segoe UI", "SF Pro Text", "Helvetica Neue", "sans-serif"])
        font.setPixelSize(max(8, int(core * 0.42)))
        font.setWeight(QFont.Weight.ExtraBold)
        p.setFont(font)
        p.setPen(QColor(pal["on_accent"]))
        p.drawText(QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r), Qt.AlignmentFlag.AlignCenter, label)


class ReactorWidget(QWidget):
    """Animated reactor. Runs only while visible; any click pulses it."""

    def __init__(self, parent=None, size: int = 280, label: str = "L"):
        super().__init__(parent)
        self._label = label
        self.setFixedSize(size, size)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName("Lotus reactor")
        self._clock = QElapsedTimer()
        self._clock.start()
        self._click_at = -1
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self.update)

    def showEvent(self, event):
        self._timer.start()
        super().showEvent(event)

    def hideEvent(self, event):
        self._timer.stop()
        super().hideEvent(event)

    def pulse(self) -> None:
        """Fire the click pulse (restarts if one is already running)."""
        self._click_at = self._clock.elapsed()
        self.update()

    def mousePressEvent(self, event):
        self.pulse()
        super().mousePressEvent(event)

    def _bump(self, now: int) -> float:
        if self._click_at < 0:
            return 0.0
        t = (now - self._click_at) / CLICK_MS
        if t >= 1:
            self._click_at = -1
            return 0.0
        return click_bump(t)

    def paintEvent(self, event):
        now = self._clock.elapsed()
        spin = (now % SPIN_MS) / SPIN_MS
        half = BREATH_MS / 2
        b = now % BREATH_MS
        breath = b / half if b < half else 2 - b / half
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        paint_reactor(p, self.width(), theme.current(), spin, breath, self._bump(now), self._label)
        p.end()

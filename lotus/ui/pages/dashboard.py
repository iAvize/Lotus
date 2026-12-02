"""Dashboard: the landing section. Protection checklist with a reactor-style
ring, this week's real scan numbers, a 7-day threat chart and recent alerts.

All numbers come from lotus.insights (this device's own data). When there is
nothing yet, the cards say so instead of showing made-up figures.
"""
from __future__ import annotations

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
from PyQt6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget,
)

from ... import insights
from .. import icons, theme
from .base import Page, clear_layout


def _card(title: str, hint: str = "") -> tuple[QFrame, QVBoxLayout, QHBoxLayout]:
    card = QFrame()
    card.setObjectName("card")
    layout = QVBoxLayout(card)
    layout.setContentsMargins(20, 18, 20, 18)
    layout.setSpacing(12)
    head = QHBoxLayout()
    head.setSpacing(8)
    t = QLabel(title)
    t.setObjectName("cardTitle")
    head.addWidget(t)
    if hint:
        h = QLabel(hint)
        h.setObjectName("cardHint")
        head.addWidget(h)
    head.addStretch(1)
    layout.addLayout(head)
    return card, layout, head


class ProtectionRing(QWidget):
    """Reactor-style ring: the bright arc covers the share of protections on."""

    def __init__(self, size: int = 168, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self._on, self._total = 0, 0

    def set_value(self, on: int, total: int):
        self._on, self._total = on, total
        self.update()

    def paintEvent(self, event):
        pal = theme.current()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = self.width()
        c = QPointF(s / 2, s / 2)
        r = s * 0.42
        rect = QRectF(c.x() - r, c.y() - r, r * 2, r * 2)

        p.setPen(QPen(QColor(pal["border_strong"]), 10, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawEllipse(rect)
        if self._total and self._on:
            grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
            grad.setColorAt(0.0, QColor(pal["accent_glow"]))
            grad.setColorAt(1.0, QColor(pal["accent_to"]))
            pen = QPen(grad, 10)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            span = int(-360 * 16 * self._on / self._total)
            p.drawArc(rect, 90 * 16, span)

        inner = r * 0.74
        dash = QPen(QColor(pal["accent_glow"]), 1.2)
        dash.setDashPattern([2.0, 4.0])
        p.setPen(dash)
        p.drawEllipse(c, inner, inner)

        p.setPen(QColor(pal["text"]))
        font = QFont(self.font())
        font.setPointSizeF(26)
        font.setWeight(QFont.Weight.DemiBold)
        p.setFont(font)
        p.drawText(QRectF(0, s * 0.30, s, s * 0.26), Qt.AlignmentFlag.AlignCenter,
                   f"{self._on}/{self._total}" if self._total else "–")
        font.setPointSizeF(9.5)
        font.setWeight(QFont.Weight.Normal)
        p.setFont(font)
        p.setPen(QColor(pal["muted"]))
        p.drawText(QRectF(0, s * 0.56, s, s * 0.14), Qt.AlignmentFlag.AlignCenter, "protections on")
        p.end()


class DayChart(QWidget):
    """Files scanned per day as bars; days with flagged items get a red count."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(190)
        self._series: list[dict] = []

    def set_series(self, series: list[dict]):
        self._series = series
        self.update()

    def paintEvent(self, event):
        pal = theme.current()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        if not self._series:
            p.end()
            return
        label_h, top_pad = 22, 22
        plot_h = h - label_h - top_pad
        peak = max(max(d["files"] for d in self._series), 1)
        n = len(self._series)
        slot = w / n
        bar_w = min(34.0, slot * 0.5)

        grid = QColor(pal["border"])
        p.setPen(QPen(grid, 1, Qt.PenStyle.DashLine))
        for frac in (0.0, 0.5, 1.0):
            y = top_pad + plot_h * (1 - frac)
            p.drawLine(QPointF(0, y), QPointF(w, y))

        small = QFont(self.font())
        small.setPointSizeF(9)
        p.setFont(small)
        for i, day in enumerate(self._series):
            x = slot * i + (slot - bar_w) / 2
            bar_h = plot_h * day["files"] / peak if day["files"] else 0
            if bar_h:
                rect = QRectF(x, top_pad + plot_h - bar_h, bar_w, bar_h)
                grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
                grad.setColorAt(0.0, QColor(pal["accent_glow"]))
                grad.setColorAt(1.0, QColor(pal["accent_from"]))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(grad)
                p.drawRoundedRect(rect, 6, 6)
            if day["flagged"]:
                p.setPen(QColor(pal["danger_strong"]))
                y = top_pad + plot_h - bar_h - 18
                p.drawText(QRectF(slot * i, y, slot, 16), Qt.AlignmentFlag.AlignCenter,
                           f"● {day['flagged']}")
            p.setPen(QColor(pal["muted"]))
            p.drawText(QRectF(slot * i, h - label_h, slot, label_h), Qt.AlignmentFlag.AlignCenter, day["day"])
        p.setPen(QColor(pal["dim"]))
        p.drawText(QRectF(0, 0, w, top_pad - 4), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                   f"{peak:,} files")
        p.end()


class StatTile(QFrame):
    def __init__(self, label: str, parent=None):
        super().__init__(parent)
        self.setObjectName("tile")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(2)
        self.value = QLabel("–")
        self.value.setObjectName("statValue")
        self.label = QLabel(label)
        self.label.setObjectName("statLabel")
        self.note = QLabel("")
        self.note.setObjectName("cardHint")
        layout.addWidget(self.value)
        layout.addWidget(self.label)
        layout.addWidget(self.note)

    def set(self, value, note: str = ""):
        self.value.setText(f"{value:,}" if isinstance(value, int) else str(value))
        self.note.setText(note)


class DashboardPage(Page):
    key = "dashboard"
    title = "Dashboard"
    subtitle = "Your device at a glance. Every number here comes from this computer's own scans and settings."
    icon = "dashboard"

    def build(self):
        self._data: dict | None = None
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(14)
        self.body.addLayout(grid, 1)

        # Protection status
        card, layout, _ = _card("Protection status")
        row = QHBoxLayout()
        row.setSpacing(20)
        self.ring = ProtectionRing()
        row.addWidget(self.ring, 0, Qt.AlignmentFlag.AlignTop)
        self.checklist = QVBoxLayout()
        self.checklist.setSpacing(6)
        row.addLayout(self.checklist, 1)
        layout.addLayout(row)
        layout.addStretch(1)
        grid.addWidget(card, 0, 0)

        # This week
        card, layout, _ = _card("This week", "last 7 days")
        tiles = QGridLayout()
        tiles.setSpacing(10)
        self.tile_files = StatTile("Files scanned")
        self.tile_quarantine = StatTile("Items in quarantine")
        self.tile_alerts = StatTile("Open alerts")
        self.tile_tokens = StatTile("Lotus tokens this month")
        for i, tile in enumerate((self.tile_files, self.tile_quarantine, self.tile_alerts, self.tile_tokens)):
            tiles.addWidget(tile, i // 2, i % 2)
        layout.addLayout(tiles)
        layout.addStretch(1)
        grid.addWidget(card, 0, 1)

        # Threat analytics
        card, layout, head = _card("Threat analytics", "files scanned per day")
        legend = QLabel()
        legend.setObjectName("cardHint")
        self._legend = legend
        head.addWidget(legend)
        self.chart = DayChart()
        self.chart_empty = QLabel("No scans in the last 7 days. Run one from Scan and it shows up here.")
        self.chart_empty.setObjectName("emptyState")
        self.chart_empty.setWordWrap(True)
        self.chart_empty.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self.chart, 1)
        layout.addWidget(self.chart_empty, 1)
        grid.addWidget(card, 1, 0)

        # Recent alerts
        card, layout, head = _card("Recent alerts")
        view_all = QPushButton("View all")
        view_all.setObjectName("linkButton")
        view_all.setCursor(Qt.CursorShape.PointingHandCursor)
        view_all.clicked.connect(lambda: self.win._show_section("alerts"))
        head.addWidget(view_all)
        self.alert_list = QVBoxLayout()
        self.alert_list.setSpacing(8)
        layout.addLayout(self.alert_list)
        layout.addStretch(1)
        grid.addWidget(card, 1, 1)

        grid.setColumnStretch(0, 3)
        grid.setColumnStretch(1, 2)
        grid.setRowStretch(1, 1)
        self.apply_theme()

    def on_show(self):
        self.win.refresh_insights()

    # Called by MainWindow.refresh_insights() with insights.snapshot().
    def render(self, data: dict):
        self._data = data
        pal = theme.current()
        checks = data["protections"]
        self.ring.set_value(sum(1 for c in checks if c["on"]), len(checks))
        clear_layout(self.checklist)
        for check in checks:
            self.checklist.addWidget(self._check_row(check, pal))

        week = data["week"]
        self.tile_files.set(week["files"], f"{week['scans']} scan(s)" if week["scans"] else "No scans yet")
        self.tile_quarantine.set(data["quarantine"], "Nothing deleted, ever")
        self.tile_alerts.set(len(data["alerts"]), "")
        self.tile_tokens.set(data["tokens"], "Gemini usage, display only")

        series = data["series"]
        has_data = any(d["files"] or d["flagged"] for d in series)
        self.chart.set_series(series if has_data else [])
        self.chart.setVisible(has_data)
        self.chart_empty.setVisible(not has_data)

        clear_layout(self.alert_list)
        if not data["alerts"]:
            empty = QLabel("No open alerts.")
            empty.setObjectName("emptyState")
            self.alert_list.addWidget(empty)
        for alert in data["alerts"][:4]:
            self.alert_list.addWidget(self._alert_row(alert, pal))

    def _check_row(self, check: dict, pal: dict) -> QWidget:
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        mark = QLabel()
        colour = pal["success"] if check["on"] else (pal["dim"] if check["on"] is None else pal["warning"])
        mark.setPixmap(icons.pixmap("check" if check["on"] else "dot", colour, 16, 2.2))
        layout.addWidget(mark)
        text = QLabel(f"<b>{check['label']}</b><br><span style='color:{pal['muted']}'>{check['detail']}</span>")
        layout.addWidget(text, 1)
        if check["on"] is False:
            fix = QPushButton("Open")
            fix.setObjectName("linkButton")
            fix.setCursor(Qt.CursorShape.PointingHandCursor)
            fix.clicked.connect(lambda _c=False, a=check["action"]: self.win.open_action(a))
            layout.addWidget(fix)
        return row

    def _alert_row(self, alert: dict, pal: dict) -> QWidget:
        colour = {"danger": pal["danger_strong"], "warning": pal["warning"]}.get(alert["level"], pal["info"])
        row = QPushButton()
        row.setObjectName("linkButton")
        row.setCursor(Qt.CursorShape.PointingHandCursor)
        row.setText(f"●  {alert['title']}  ·  {insights.ago(alert['when'])}")
        row.setStyleSheet(f"color: {colour}; text-align: left;")
        row.setToolTip(alert["body"])
        row.clicked.connect(lambda _c=False, a=alert["action"]: self.win.open_action(a))
        return row

    def apply_theme(self):
        pal = theme.current()
        self._legend.setText(f"<span style='color:{pal['danger_strong']}'>●</span> items flagged")
        self.ring.update()
        self.chart.update()
        if self._data:
            self.render(self._data)

"""Alerts: real events from the last two weeks (threats found or quarantined,
code-scan findings, scanner/Lab/update errors, a ready update).
Wording is fixed and professional; personality never applies here."""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

from ... import insights
from .base import Page, clear_layout

_LEVEL_NAMES = {"danger": "Action needed", "warning": "Handled", "info": "Info"}
_ACTION_TEXT = {"scan": "Open Scan", "protected": "View protected files", "devbox": "Open Lotus-Lab",
                "update": "Install update", "settings": "Open Settings"}


class AlertsPage(Page):
    key = "alerts"
    title = "Alerts"
    subtitle = f"Security events from the last {insights.ALERT_DAYS} days on this device. Dismissing hides an alert; it doesn't change any files."
    icon = "alerts"

    def build(self):
        self._alerts: list[dict] = []
        bar = QHBoxLayout()
        self.count_label = QLabel("")
        self.count_label.setObjectName("status")
        bar.addWidget(self.count_label)
        bar.addStretch(1)
        self.dismiss_all = QPushButton("Dismiss all")
        self.dismiss_all.clicked.connect(self._dismiss_all)
        bar.addWidget(self.dismiss_all)
        self.body.addLayout(bar)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setObjectName("plainScroll")
        holder = QWidget()
        holder.setObjectName("scrollHolder")
        self.list = QVBoxLayout(holder)
        self.list.setContentsMargins(0, 0, 6, 0)
        self.list.setSpacing(10)
        scroll.setWidget(holder)
        self.body.addWidget(scroll, 1)

    def on_show(self):
        self.win.refresh_insights()

    def render(self, alerts: list[dict]):
        self._alerts = alerts
        clear_layout(self.list)
        n = len(alerts)
        self.count_label.setText(f"{n} open alert{'s' if n != 1 else ''}" if n else "All clear")
        self.dismiss_all.setEnabled(bool(n))
        if not alerts:
            empty = QLabel("No open alerts. Threats, quarantines and errors from scans show up here.")
            empty.setObjectName("emptyState")
            empty.setWordWrap(True)
            self.list.addWidget(empty)
        for alert in alerts:
            self.list.addWidget(self._card(alert))
        self.list.addStretch(1)

    def _card(self, alert: dict) -> QFrame:
        card = QFrame()
        card.setObjectName("alertCard")
        card.setProperty("level", alert["level"])
        layout = QHBoxLayout(card)
        layout.setContentsMargins(18, 14, 14, 14)
        layout.setSpacing(14)
        text = QVBoxLayout()
        text.setSpacing(3)
        title = QLabel(alert["title"])
        title.setObjectName("cardTitle")
        title.setWordWrap(True)
        body = QLabel(alert["body"])
        body.setObjectName("subtitle")
        body.setWordWrap(True)
        when = QLabel(f"{_LEVEL_NAMES.get(alert['level'], '')}  ·  {insights.ago(alert['when'])}")
        when.setObjectName("cardHint")
        text.addWidget(title)
        text.addWidget(body)
        text.addWidget(when)
        layout.addLayout(text, 1)
        action = QPushButton(_ACTION_TEXT.get(alert["action"], "Open"))
        action.clicked.connect(lambda _c=False, a=alert["action"]: self.win.open_action(a))
        dismiss = QPushButton("Dismiss")
        dismiss.clicked.connect(lambda _c=False, i=alert["id"]: self._dismiss([i]))
        layout.addWidget(action, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(dismiss, 0, Qt.AlignmentFlag.AlignVCenter)
        return card

    def _dismiss(self, ids):
        insights.dismiss_alerts(ids)
        self.win.refresh_insights()

    def _dismiss_all(self):
        self._dismiss([a["id"] for a in self._alerts])

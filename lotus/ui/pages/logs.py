"""Logs & memory: Activity / Requests / Memory tables, My usage, and the
dev-only Global minutes view."""
from __future__ import annotations

import html

from PyQt6.QtWidgets import (
    QComboBox, QHBoxLayout, QLabel, QMessageBox, QPushButton, QTableWidgetItem,
    QTabWidget, QTextBrowser,
)

from ... import db, usage
from .base import Page, make_table


def _stamp(created) -> str:
    created = str(created or "")
    return created[11:19] if len(created) >= 19 else created


class LogsPage(Page):
    key = "logs"
    title = "Logs & memory"
    subtitle = "What Lotus did, what it was asked, and what it remembers."
    icon = "logs"

    def build(self):
        view_row = QHBoxLayout()
        view_row.addWidget(QLabel("View:"))
        self.log_view = QComboBox()
        self.log_view.addItem("Activity", "logs")
        self.log_view.addItem("My usage", "usage")
        if usage.is_dev_build():
            self.log_view.addItem("Global minutes", "global")
        self.log_view.currentIndexChanged.connect(self._on_log_view)
        view_row.addWidget(self.log_view)
        view_row.addStretch(1)
        self.body.addLayout(view_row)

        self.log_tabs = QTabWidget()
        self.logs_table = make_table(["Time", "Level", "Source", "Message"])
        self.requests_table = make_table(["Time", "Model", "Search", "Prompt", "Response"])
        self.memory_table = make_table(["Category", "Key", "Value"])
        self.log_tabs.addTab(self.logs_table, "Activity")
        self.log_tabs.addTab(self.requests_table, "Requests")
        self.log_tabs.addTab(self.memory_table, "Memory")
        self.log_tabs.setMinimumHeight(160)
        self.body.addWidget(self.log_tabs, 1)

        self.usage_view = QTextBrowser()
        self.usage_view.hide()
        self.body.addWidget(self.usage_view, 1)

        buttons = QHBoxLayout()
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.refresh)
        clear = QPushButton("Clear activity")
        clear.setObjectName("dangerButton")
        clear.clicked.connect(self._clear_logs)
        buttons.addWidget(refresh)
        buttons.addWidget(clear)
        buttons.addStretch(1)
        self.body.addLayout(buttons)

    def on_show(self):
        self.refresh()

    def _on_log_view(self, _i: int):
        show_logs = self.log_view.currentData() == "logs"
        self.log_tabs.setVisible(show_logs)
        self.usage_view.setVisible(not show_logs)
        if not show_logs:
            self._refresh_usage_view()

    def _refresh_usage_view(self):
        if not self.usage_view.isVisible():
            return
        if self.log_view.currentData() == "global":
            rows = usage.global_rollup()
            parts = ["<b>Global minutes — all installs on this machine</b><br><br>"]
            if not rows:
                parts.append("<i>No installs reporting yet.</i>")
            for r in rows:
                parts.append(
                    f"<div style='margin:6px 0;'><b>{html.escape(r['install'])}</b> "
                    f"(install <i>{html.escape(r['id'])}</i>)<br>"
                    f"&nbsp;&nbsp;tokens: {r['tokens']:,.0f} &nbsp;·&nbsp; "
                    f"VM minutes: {r['vm_minutes']:,.1f}</div>")
            tt = sum(r["tokens"] for r in rows)
            tv = sum(r["vm_minutes"] for r in rows)
            parts.append(f"<br><b>Totals — tokens: {tt:,.0f} · VM minutes: {tv:,.1f}</b>")
            self.usage_view.setHtml("".join(parts))
        else:
            s = usage.summary()

            def fmt(p):
                return f"tokens <b>{p['tokens']:,.0f}</b> · VM <b>{p['vm_minutes']:,.1f}</b> min"
            self.usage_view.setHtml(
                f"<b>My usage</b> <i>(install {html.escape(s['install_id'])})</i><br><br>"
                f"Today:&nbsp;&nbsp;{fmt(s['today'])}<br>"
                f"This month:&nbsp;&nbsp;{fmt(s['month'])}<br>"
                f"All time:&nbsp;&nbsp;{fmt(s['all_time'])}<br><br>"
                "<i>Counts Gemini tokens reported by the API and minutes the "
                "Lotus-Lab VM was running. Beta metering is display-only — "
                "nothing limits your usage.</i>")

    def refresh(self):
        rows = db.recent_logs(300)
        self.logs_table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            values = [_stamp(row.get("created")), row.get("level", ""), row.get("source", ""), row.get("message", "")]
            for col, value in enumerate(values):
                self.logs_table.setItem(i, col, QTableWidgetItem(str(value)))
        self.logs_table.scrollToBottom()
        self._refresh_usage_view()

        requests = db.recent_requests(200)
        self.requests_table.setRowCount(len(requests))
        for i, row in enumerate(requests):
            response = str(row.get("response", "")).replace("\n", " ")[:500]
            values = [
                _stamp(row.get("created")),
                row.get("model", ""),
                "yes" if row.get("used_search") else "no",
                str(row.get("prompt", ""))[:500],
                response,
            ]
            for col, value in enumerate(values):
                self.requests_table.setItem(i, col, QTableWidgetItem(value))
        self.requests_table.scrollToBottom()

    def refresh_memories(self):
        rows = db.list_memories(limit=500)
        self.memory_table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            values = [row.get("category", ""), row.get("key", ""), row.get("value", "")]
            for col, value in enumerate(values):
                self.memory_table.setItem(i, col, QTableWidgetItem(str(value)))

    def _clear_logs(self):
        answer = QMessageBox.question(
            self, "Clear activity log", "Delete all activity log rows? Requests and memories will remain.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            db.clear_logs()
            self.refresh()

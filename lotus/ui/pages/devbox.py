"""Devbox: Lotus-Lab status, VM/sync/test/revert actions and the experiments table."""
from __future__ import annotations

import html

from PyQt6.QtWidgets import QHBoxLayout, QPushButton, QTableWidgetItem, QTextBrowser

from ... import db, devbox
from .. import theme
from .base import Page, make_table


class DevboxPage(Page):
    key = "devbox"
    title = "Devbox"
    subtitle = "Lotus-Lab: the sandbox where Lotus tests changes to its own code before promoting them."
    icon = "devbox"

    def build(self):
        self._last_status: dict | None = None
        self._last_error = ""

        self.devbox_status = QTextBrowser()
        self.devbox_status.setMaximumHeight(150)
        self.devbox_status.setHtml("<i>Refresh to check the Lotus-Lab VM.</i>")
        self.body.addWidget(self.devbox_status)

        buttons = QHBoxLayout()
        for label, fn in (
            ("Refresh", self.refresh),
            ("Boot VM", lambda: self._devbox_action(devbox.ensure_running)),
            ("Sync source", lambda: self._devbox_action(devbox.sync)),
            ("Run checks", lambda: self._devbox_action(devbox.test)),
            ("Revert to clean", lambda: self._devbox_action(devbox.revert)),
        ):
            b = QPushButton(label)
            b.clicked.connect(lambda checked=False, f=fn: f())
            buttons.addWidget(b)
        buttons.addStretch(1)
        self.body.addLayout(buttons)

        self.experiments_table = make_table(["Time", "Kind", "Result", "Secs", "Goal"])
        self.body.addWidget(self.experiments_table, 1)

    def refresh(self):
        self.win._run_bg(devbox.status, on_ok=self._on_status, on_err=self._on_status_error)
        self._refresh_experiments()

    def _on_status(self, st: dict):
        self._last_status, self._last_error = st, ""
        self._render_status()
        if st.get("mode") == "local":
            self.win.sidebar.set_lab_state("Local lab ready", True)
        elif st.get("vm_state") == "running":
            self.win.sidebar.set_lab_state("VM running", True)
        else:
            self.win.sidebar.set_lab_state(f"VM {st.get('vm_state', 'unknown')}", False)

    def _on_status_error(self, exc: Exception):
        self._last_status, self._last_error = None, str(exc)
        self._render_status()
        self.win.sidebar.set_lab_state("Unavailable", False)

    def _render_status(self):
        pal = theme.current()
        if self._last_error:
            self.devbox_status.setHtml(
                f"<span style='color:{pal['danger_strong']}'>{html.escape(self._last_error)}</span>")
            return
        st = self._last_status
        if not st:
            return
        state = html.escape(str(st.get("vm_state", "?")))
        if st.get("mode") == "local":
            state = "local lab (host)"
        ok = st.get("vm_state") == "running" or st.get("mode") == "local"
        colour = pal["success"] if ok else pal["warning_text"]
        self.devbox_status.setHtml("".join([
            f"<b>{html.escape(str(st.get('vm', 'Lotus-Lab')))}</b> — "
            f"<span style='color:{colour}'>{state}</span><br>",
            f"VirtualBox: {'yes' if st.get('virtualbox') else '<b>not found</b>'} · "
            f"credentials: {'saved' if st.get('configured') else '<b>missing</b>'}<br>",
            f"staging: {html.escape(str(st.get('staging', '')))} "
            f"({st.get('staged_files', 0)} files)<br>",
            f"<span style='color:{pal['muted']}'>Ask Lotus to work in the devbox: “edit your code”/"
            f"“sandbox test” — it edits staging, tests in the VM, then promotes.</span>",
        ]))

    def _devbox_action(self, fn):
        self.devbox_status.setHtml("<i>working…</i>")
        self.win._run_bg(
            fn,
            on_ok=lambda res: (self.refresh(), db.log("info", "devbox", str(res)[:300])),
            on_err=lambda exc: (self.refresh(), db.log("error", "devbox", str(exc)[:300])),
        )

    def _refresh_experiments(self):
        try:
            rows = db.recent_experiments(100)
        except Exception:
            return
        self.experiments_table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            created = str(row.get("created", ""))
            stamp = created[11:19] if len(created) >= 19 else created
            values = [
                stamp,
                row.get("kind", ""),
                "ok" if row.get("ok") else "failed",
                f"{float(row.get('duration_s') or 0):.0f}",
                str(row.get("goal", ""))[:200],
            ]
            for col, value in enumerate(values):
                self.experiments_table.setItem(i, col, QTableWidgetItem(str(value)))
        self.experiments_table.scrollToBottom()

    def apply_theme(self):
        self._render_status()

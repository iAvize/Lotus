"""Privacy Sweep (Pro): breach check, data-broker opt-out tracking and
removal-request drafts. Packaged builds show the 'Available at launch' card."""
from __future__ import annotations

from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPushButton, QTableWidget,
    QTableWidgetItem, QTextEdit,
)

from ... import audit, db, privacy
from .base import Page, launch_gate


class PrivacyPage(Page):
    key = "privacy"
    title = "Privacy sweep"
    subtitle = "Find where your details leaked or were sold, and track each removal request."
    icon = "privacy"

    def build(self):
        if not audit.pro_enabled():
            launch_gate(self.body,
                        "Find where your email and phone have leaked or been sold, "
                        "then Lotus drafts legal removal requests to data brokers on "
                        "your behalf and tracks each opt-out until it is confirmed.")
            return
        row = QHBoxLayout()
        self.privacy_email = QLineEdit()
        self.privacy_email.setPlaceholderText("email@you.com")
        self.privacy_email.setText(db.get_setting("privacy_email"))
        self.privacy_name = QLineEdit()
        self.privacy_name.setPlaceholderText("Full name (for requests)")
        self.privacy_name.setText(db.get_setting("privacy_name"))
        self.privacy_phone = QLineEdit()
        self.privacy_phone.setPlaceholderText("Phone (optional)")
        self.privacy_phone.setText(db.get_setting("privacy_phone"))
        save = QPushButton("Save")
        save.clicked.connect(self._privacy_save)
        scan = QPushButton("Scan breaches")
        scan.setObjectName("primary")
        scan.clicked.connect(self._privacy_scan)
        row.addWidget(self.privacy_email, 2)
        row.addWidget(self.privacy_name, 2)
        row.addWidget(self.privacy_phone, 1)
        row.addWidget(save)
        row.addWidget(scan)
        self.body.addLayout(row)

        self.privacy_results = QTextEdit()
        self.privacy_results.setReadOnly(True)
        self.privacy_results.setMaximumHeight(90)
        self.privacy_results.setPlaceholderText("Breach scan results appear here.")
        self.body.addWidget(self.privacy_results)

        self.broker_table = QTableWidget(0, 3)
        self.broker_table.setHorizontalHeaderLabels(["Data broker", "Status", "Opt-out page"])
        self.broker_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.broker_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.broker_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.broker_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.broker_table.verticalHeader().setVisible(False)
        self.broker_table.setShowGrid(False)
        self.body.addWidget(self.broker_table, 1)
        self._privacy_reload_brokers()

        btns = QHBoxLayout()
        for label, fn in (("Draft removal email", self._privacy_draft),
                          ("Open opt-out page", self._privacy_optout),
                          ("Mark requested", lambda: self._privacy_mark("requested")),
                          ("Mark confirmed", lambda: self._privacy_mark("confirmed"))):
            b = QPushButton(label)
            b.clicked.connect(lambda checked=False, f=fn: f())
            btns.addWidget(b)
        btns.addStretch(1)
        self.privacy_status = QLabel("")
        self.privacy_status.setObjectName("subtitle")
        btns.addWidget(self.privacy_status)
        self.body.addLayout(btns)

    def _privacy_reload_brokers(self):
        state = privacy.load_state()
        self.broker_table.setRowCount(len(privacy.BROKERS))
        for i, br in enumerate(privacy.BROKERS):
            self.broker_table.setItem(i, 0, QTableWidgetItem(br[0]))
            status = state.get(br[0], "not started").replace("_", " ")
            self.broker_table.setItem(i, 1, QTableWidgetItem(status))
            self.broker_table.setItem(i, 2, QTableWidgetItem(privacy.optout_url(br)))

    def _privacy_save(self):
        db.set_setting("privacy_email", self.privacy_email.text().strip())
        db.set_setting("privacy_name", self.privacy_name.text().strip())
        db.set_setting("privacy_phone", self.privacy_phone.text().strip())
        self.privacy_status.setText("Saved.")

    def _privacy_scan(self):
        email = self.privacy_email.text().strip()
        if not email:
            self.privacy_results.setPlainText("Enter an email address first.")
            return
        self._privacy_save()
        self.privacy_results.setPlainText("Scanning breach databases…")
        self.win._run_bg(lambda: privacy.breach_check(email), on_ok=self._privacy_scan_done)

    def _privacy_scan_done(self, res: dict):
        if "error" in res:
            self.privacy_results.setPlainText(f"Scan unavailable: {res['error']}")
            return
        breaches, pastes = res["breaches"], res["pastes"]
        if not breaches and not pastes:
            self.privacy_results.setPlainText("No known breaches or pastes for this email.")
        else:
            self.privacy_results.setPlainText(
                f"Found in {len(breaches)} breaches, {pastes} pastes.\n"
                + ", ".join(breaches[:40]))

    def _privacy_selected(self):
        row = self.broker_table.currentRow()
        if row < 0:
            self.privacy_status.setText("Select a broker row first.")
            return None
        return privacy.BROKERS[row]

    def _privacy_draft(self):
        br = self._privacy_selected()
        if not br:
            return
        self._privacy_save()
        QDesktopServices.openUrl(QUrl(privacy.removal_mailto(
            self.privacy_name.text(), self.privacy_email.text(),
            self.privacy_phone.text(), br)))

    def _privacy_optout(self):
        br = self._privacy_selected()
        if br:
            QDesktopServices.openUrl(QUrl(privacy.optout_url(br)))

    def _privacy_mark(self, status: str):
        br = self._privacy_selected()
        if not br:
            return
        privacy.mark(br[0], status)
        self._privacy_reload_brokers()
        self.privacy_status.setText(f"{br[0]}: {status.replace('_', ' ')}")

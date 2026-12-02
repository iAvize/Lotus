"""Report / feedback: one-tap crash report (silent relay, mail-app fallback),
copy report, and feedback through the mail app."""
from __future__ import annotations

from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QApplication, QHBoxLayout, QLabel, QPushButton, QTextEdit

from ... import crashlog, db, report
from .base import Page


class ReportPage(Page):
    key = "report"
    title = "Report / feedback"
    subtitle = "Send a crash report or tell the developer what you think."
    group = "support"
    icon = "report"

    def build(self):
        report_lbl = QLabel("REPORT AN ERROR OR CRASH")
        report_lbl.setObjectName("section")
        self.body.addWidget(report_lbl)
        report_sub = QLabel(
            "Nothing to write — the report already carries your version, install ID, "
            "system info, and the recent error log. Paste an error code or message "
            "below if you have one, then send.")
        report_sub.setObjectName("subtitle")
        report_sub.setWordWrap(True)
        self.body.addWidget(report_sub)
        self.report_paste = QTextEdit()
        self.report_paste.setPlaceholderText("Paste an error code or crash text here (optional)")
        self.report_paste.setMaximumHeight(90)
        self.body.addWidget(self.report_paste)
        report_row = QHBoxLayout()
        send = QPushButton("Send crash report")
        send.setObjectName("primary")
        send.clicked.connect(self._send_crash_report)
        copy_report = QPushButton("Copy report")
        copy_report.clicked.connect(self._copy_crash_report)
        report_row.addWidget(send)
        report_row.addWidget(copy_report)
        report_row.addStretch(1)
        self.body.addLayout(report_row)

        feedback_lbl = QLabel("SEND FEEDBACK")
        feedback_lbl.setObjectName("section")
        self.body.addWidget(feedback_lbl)
        feedback_sub = QLabel(
            "For detailed feedback — ideas, bugs with steps, suggestions. "
            "Screenshots and videos are optional: attach them in your mail app "
            "before sending.")
        feedback_sub.setObjectName("subtitle")
        feedback_sub.setWordWrap(True)
        self.body.addWidget(feedback_sub)
        self.feedback_text = QTextEdit()
        self.feedback_text.setPlaceholderText("What's on your mind? (optional — you can also send a blank ping)")
        self.feedback_text.setMinimumHeight(110)
        self.body.addWidget(self.feedback_text, 1)
        feedback_row = QHBoxLayout()
        email_feedback = QPushButton("Email feedback")
        email_feedback.clicked.connect(self._email_feedback)
        feedback_row.addWidget(email_feedback)
        feedback_row.addStretch(1)
        self.body.addLayout(feedback_row)

        self.report_status = QLabel("")
        self.report_status.setObjectName("subtitle")
        self.report_status.setWordWrap(True)
        self.body.addWidget(self.report_status)

    def _send_crash_report(self):
        self.report_status.setText("Sending report…")
        text = self.report_paste.toPlainText()
        self.win._run_bg(
            lambda: report.send_report(text),
            on_ok=self._crash_report_sent,
            on_err=lambda exc: self._crash_report_failed(exc),
        )
        db.log("info", "report", "crash report submitted")

    def _crash_report_sent(self, ok: bool):
        if ok:
            self.report_status.setText("Sent — the developer will review it as soon as possible.")
            self.report_paste.clear()
        else:
            self._crash_report_failed("relay unavailable")

    def _crash_report_failed(self, _exc):
        QDesktopServices.openUrl(QUrl(report.report_mailto(self.report_paste.toPlainText())))
        self.report_status.setText(
            "Couldn't send directly — opened your mail app instead, just press Send. "
            "(Or use 'Copy report'.)")

    def _copy_crash_report(self):
        QApplication.clipboard().setText(crashlog.build_report())
        self.report_status.setText("Report copied — paste it into an email, chat, or GitHub issue.")

    def _email_feedback(self):
        QDesktopServices.openUrl(QUrl(report.feedback_mailto(self.feedback_text.toPlainText())))
        self.report_status.setText(
            "Feedback opened in your mail app — attach screenshots/videos if you want, then Send.")
        db.log("info", "report", "feedback emailed (mailto)")

"""Scan: folder scan (Downloads, home, drives/volumes) or GitHub repo scan,
with an auto-scan schedule. Suspicious files are quarantined, never deleted.
Result text is fixed and professional (personality never applies here)."""
from __future__ import annotations

import html
import re
import sys
from pathlib import Path

import psutil
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (
    QComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
    QTextBrowser, QVBoxLayout, QWidget,
)

from ... import ai, config, db, github, scanner
from .. import theme
from .base import Page


def scan_target_options() -> list[tuple[str, str]]:
    options = [("Downloads", str(Path.home() / "Downloads"))]
    try:
        partitions = psutil.disk_partitions(all=True)
    except Exception:
        partitions = []
    if sys.platform != "win32":
        options.append(("Home folder", str(Path.home())))
        seen = {options[0][1], str(Path.home())}
        mounts = []
        for part in partitions:
            mount = part.mountpoint
            if mount in seen:
                continue
            if mount == "/":
                label = "Macintosh HD" if sys.platform == "darwin" else "System root"
                kind = "local"
            elif mount.startswith(("/Volumes/", "/media/", "/run/media/", "/mnt/")):
                label = mount.rstrip("/").rsplit("/", 1)[-1] or mount
                kind = "external"
            else:
                continue
            seen.add(mount)
            try:
                free_gb = psutil.disk_usage(mount).free / (1024 ** 3)
            except Exception:
                free_gb = 0.0
            mounts.append((f"{label} — {kind} ({free_gb:.0f} GB free)", mount))
        options.extend(sorted(mounts, key=lambda item: item[0].lower()))
        return options
    seen = set()
    drives = []
    for part in partitions:
        mount = part.mountpoint
        if not re.match(r"^[A-Za-z]:\\$", mount):
            continue
        key = mount.upper()
        if key in seen:
            continue
        seen.add(key)
        try:
            free_gb = psutil.disk_usage(mount).free / (1024 ** 3)
        except Exception:
            free_gb = 0.0
        opts = (part.opts or "").lower()
        kind = "external" if "removable" in opts or "cdrom" in opts else "local"
        drives.append((mount, kind, free_gb))
    for mount, kind, free_gb in sorted(drives, key=lambda item: item[0].lower()):
        drive_letter = mount.split(":", 1)[0] + ":"
        options.append((f"{drive_letter} — {kind} ({free_gb:.0f} GB free)", mount))
    return options


def scan_report_html(report: dict) -> str:
    pal = theme.current()

    def card(bg: str, border: str, inner: str) -> str:
        return (f"<table width='100%' cellspacing='0' cellpadding='10' style='margin:6px 0'>"
                f"<tr><td bgcolor='{bg}' style='border:1px solid {border}'>{inner}</td></tr></table>")

    if report.get("kind") == "code":
        sev_colour = {"high": pal["danger_strong"], "medium": pal["warning_text"], "low": pal["accent_glow"]}
        lines = [
            f"<b>{html.escape(str(report.get('repo') or report.get('target') or 'repo'))}</b><br>",
            f"<span style='color:{pal['muted']}'>Files scanned: {report.get('files_scanned', 0)} · "
            f"Findings: {report.get('findings_total', 0)}</span><br>",
        ]
        for finding in report.get("findings", [])[:80]:
            sev = str(finding.get("severity", ""))
            colour = sev_colour.get(sev.lower(), pal["accent_glow"])
            lines.append(card(
                pal["surface_hi"], pal["border"],
                f"<b style='color:{colour}'>{html.escape(sev.upper())}</b> "
                f"{html.escape(finding.get('rule', ''))} — {html.escape(finding.get('file', ''))}:{finding.get('line', '')}<br>"
                f"<span style='color:{pal['text_soft']}'>{html.escape(finding.get('message', ''))}</span><br>"
                f"<code style='color:{pal['code']}'>{html.escape(finding.get('excerpt', ''))}</code>"))
        return "".join(lines)

    lines = [
        f"<b>{html.escape(str(report.get('target', '')))}</b><br>",
        f"<span style='color:{pal['muted']}'>Files scanned: {report.get('files_scanned', 0)} · "
        f"Threat files: {report.get('threat_files', 0)} · Warnings: {report.get('warning_files', 0)} · "
        f"Cleaned: {report.get('cleaned', 0)}</span><br>",
    ]
    findings = report.get("findings", [])
    if not findings:
        lines.append(f"<p style='color:{pal['success']}'>no suspicious files found</p>")
    for finding in findings[:80]:
        threats = finding.get("threats", [])
        if threats:
            bg, border = pal["danger_bg"], pal["danger_border"]
            badge = (f"<span style='background-color:{pal['danger_badge_bg']}; color:{pal['danger_text']}'>"
                     "&nbsp;THREAT&nbsp;</span>")
        else:
            bg, border = pal["warning_bg"], pal["warning_border"]
            badge = (f"<span style='background-color:{pal['warning_badge_bg']}; color:{pal['warning_badge_text']}'>"
                     "&nbsp;WARNING&nbsp;</span>")
        lines.append(card(
            bg, border,
            f"{badge}&nbsp; <b>{html.escape(finding.get('name', ''))}</b> — "
            f"<span style='color:{pal['muted']}'>{html.escape(finding.get('path', ''))}</span><br>"
            f"Threats: {html.escape('; '.join(threats))}<br>"
            f"Warnings: {html.escape('; '.join(finding.get('warnings', [])))}<br>"
            f"<span style='color:{pal['warning_text']}'>Action: "
            f"{html.escape(finding.get('quarantined', 'clean'))}</span>"))
    return "".join(lines)


class ScanPage(Page):
    key = "scan"
    title = "Scan"
    subtitle = "Check a folder, drive or GitHub repository. Suspicious files go to quarantine; nothing is deleted."
    icon = "scan"

    def build(self):
        self._last_report: dict | None = None
        self._last_error = ""

        controls = QFrame()
        controls.setObjectName("card")
        row = QHBoxLayout(controls)
        row.setContentsMargins(16, 14, 16, 14)
        row.setSpacing(12)

        self.scan_mode = QComboBox()
        self.scan_mode.addItem("Folder scan", "folder")
        self.scan_mode.addItem("GitHub repo scan", "github")
        self.scan_mode.currentIndexChanged.connect(self._on_scan_mode_changed)
        row.addWidget(self._labelled("Mode", self.scan_mode), 1)

        self.scan_target_choice = QComboBox()
        self.scan_target_choice_widget = QWidget()
        tc = QHBoxLayout(self.scan_target_choice_widget)
        tc.setContentsMargins(0, 0, 0, 0)
        tc.setSpacing(8)
        tc.addWidget(self.scan_target_choice, 1)
        refresh_targets = QPushButton("Refresh drives")
        refresh_targets.clicked.connect(self._refresh_scan_targets)
        tc.addWidget(refresh_targets)
        self.target_box = self._labelled("Target", self.scan_target_choice_widget)
        row.addWidget(self.target_box, 3)

        self.github_target = QLineEdit()
        self.github_target.setPlaceholderText("github.com/owner/repo")
        self.github_box = self._labelled("Repository", self.github_target)
        row.addWidget(self.github_box, 3)

        self.scan_schedule = QComboBox()
        for label, mins in (("Off", 0), ("Every 30 minutes", 30),
                            ("Every hour", 60), ("Every 2 hours", 120)):
            self.scan_schedule.addItem(label, mins)
        saved = int(db.get_setting("scan_interval_min", "0") or 0)
        for i in range(self.scan_schedule.count()):
            if self.scan_schedule.itemData(i) == saved:
                self.scan_schedule.setCurrentIndex(i)
        self.scan_schedule.currentIndexChanged.connect(self._apply_scan_schedule)
        row.addWidget(self._labelled("Auto-scan", self.scan_schedule), 1)

        self.scan_button = QPushButton("Scan")
        self.scan_button.setObjectName("primary")
        self.scan_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.scan_button.clicked.connect(self.run_scan)
        row.addWidget(self.scan_button, 0, Qt.AlignmentFlag.AlignBottom)
        self.body.addWidget(controls)

        self.scan_details = QTextBrowser()
        self.scan_details.setMinimumHeight(140)
        self.scan_details.setPlaceholderText("Scan results appear here.")
        self.body.addWidget(self.scan_details, 1)

        self.explain_view = QTextBrowser()
        self.explain_view.setOpenExternalLinks(True)
        self.explain_view.setMinimumHeight(120)
        self.explain_view.hide()
        self.body.addWidget(self.explain_view, 1)

        status_row = QHBoxLayout()
        self.scan_status = QLabel("no viruses detected")
        self.scan_status.setObjectName("status")
        status_row.addWidget(self.scan_status, 1)
        self.explain_button = QPushButton("Explain these results")
        self.explain_button.setToolTip("Lotus explains the findings in plain English and suggests safe next steps.")
        self.explain_button.setEnabled(False)
        self.explain_button.clicked.connect(self.explain_results)
        status_row.addWidget(self.explain_button)
        self.body.addLayout(status_row)

        self._scan_timer = QTimer(self)
        self._scan_timer.timeout.connect(self._scan_tick)
        self._apply_scan_schedule(self.scan_schedule.currentIndex())
        self._refresh_scan_targets()
        self._on_scan_mode_changed()

    @staticmethod
    def _labelled(text: str, widget: QWidget) -> QWidget:
        box = QWidget()
        col = QVBoxLayout(box)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(5)
        label = QLabel(text)
        label.setObjectName("subtitle")
        col.addWidget(label)
        col.addWidget(widget)
        return box

    def set_schedule(self, mins: int):
        """Pick an auto-scan interval (used by onboarding)."""
        index = self.scan_schedule.findData(int(mins))
        if index >= 0:
            if index == self.scan_schedule.currentIndex():
                self._apply_scan_schedule(index)
            else:
                self.scan_schedule.setCurrentIndex(index)

    def _apply_scan_schedule(self, _i: int):
        mins = int(self.scan_schedule.currentData() or 0)
        db.set_setting("scan_interval_min", str(mins))
        self._scan_timer.stop()
        if mins > 0:
            self._scan_timer.start(mins * 60 * 1000)

    def _scan_tick(self):
        if self.scan_button.isEnabled():
            self.run_scan()

    def _refresh_scan_targets(self):
        current = self.scan_target_choice.currentData()
        self.scan_target_choice.blockSignals(True)
        self.scan_target_choice.clear()
        for label, path in scan_target_options():
            self.scan_target_choice.addItem(label, path)
        index = self.scan_target_choice.findData(current) if current else 0
        self.scan_target_choice.setCurrentIndex(max(index, 0))
        self.scan_target_choice.blockSignals(False)

    def _on_scan_mode_changed(self):
        is_folder = self.scan_mode.currentData() == "folder"
        self.target_box.setVisible(is_folder)
        self.github_box.setVisible(not is_folder)

    def run_scan(self):
        mode = self.scan_mode.currentData()
        if mode == "github":
            target = self.github_target.text().strip()
            if not target:
                QMessageBox.warning(self, "Scan target", "Enter a GitHub repository first.")
                return
        else:
            target = self.scan_target_choice.currentData() or ""
            if not target:
                QMessageBox.warning(self, "Scan target", "Choose a scan target first.")
                return
        self.scan_button.setEnabled(False)
        self.explain_button.setEnabled(False)
        self.explain_view.hide()
        self.scan_status.setText("Scanning…")
        self.scan_details.setHtml("<i>Scanning…</i>")

        if mode == "github":
            fn = lambda: github.scan_github_repository(target, token=config.get_github_token())
        else:
            fn = lambda: scanner.scan_folder(target, clean=True)
        self.win._run_bg(fn, on_ok=self._on_scan_done, on_err=self._on_scan_error)

    def _on_scan_done(self, report: dict):
        self.scan_button.setEnabled(True)
        self._last_report, self._last_error = report, ""
        if report.get("kind") == "code":
            self.scan_status.setText(
                f"code scan complete — {report.get('findings_total', 0)} findings "
                f"({report.get('high', 0)} high, {report.get('medium', 0)} medium, {report.get('low', 0)} low)")
        else:
            self.scan_status.setText(str(report.get("final_status") or report.get("initial_status") or "scan complete"))
        self.scan_details.setHtml(scan_report_html(report))
        self.explain_button.setEnabled(True)
        self.win.refresh_logs()
        self.win.refresh_insights()

    def _on_scan_error(self, exc: Exception):
        self.scan_button.setEnabled(True)
        self._last_report, self._last_error = None, str(exc)
        self.scan_status.setText("scan failed")
        db.log("error", "scanner", f"scan failed: {exc}")
        self._render_error()
        self.win.refresh_logs()
        self.win.refresh_insights()

    def explain_results(self):
        """Plain-English explanation of the last report (fixed professional
        prompt; personality never applies to scan results)."""
        report = self._last_report
        if not report:
            return
        self.explain_button.setEnabled(False)
        self.explain_button.setText("Explaining…")
        self.explain_view.show()
        self.explain_view.setPlainText("Lotus is reading the report…")

        def done(text: str):
            self.explain_button.setText("Explain these results")
            self.explain_button.setEnabled(True)
            self.explain_view.setMarkdown(text)

        def failed(exc: Exception):
            self.explain_button.setText("Explain these results")
            self.explain_button.setEnabled(True)
            self.explain_view.setPlainText(f"Couldn't explain the results: {exc}")

        self.win._run_bg(lambda: ai.explain_scan(report), on_ok=done, on_err=failed)

    def _render_error(self):
        pal = theme.current()
        self.scan_details.setHtml(
            f"<span style='color:{pal['danger_strong']}'>{html.escape(self._last_error)}</span>")

    def apply_theme(self):
        if self._last_report:
            self.scan_details.setHtml(scan_report_html(self._last_report))
        elif self._last_error:
            self._render_error()

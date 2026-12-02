"""Project Audit (Pro): scan a project, AI findings, reviewable patches,
apply with backup. Packaged builds show the 'Available at launch' card
until audit.pro_enabled() is true."""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtWidgets import (
    QFileDialog, QHBoxLayout, QHeaderView, QLabel, QMessageBox, QPushButton,
    QTableWidget, QTableWidgetItem, QTextEdit,
)

from ... import audit, db
from .base import Page, launch_gate


class AuditPage(Page):
    key = "audit"
    title = "Project audit"
    subtitle = "Audit a codebase, review AI findings, and approve patches before anything changes."
    icon = "audit"

    def build(self):
        if not audit.pro_enabled():
            launch_gate(self.body,
                        "Audit real codebases, validate findings with AI, review "
                        "proposed patches, and apply approved changes - all verified "
                        "in Lotus's own lab before anything touches your project.")
            return
        self._audit_path: Path | None = None
        self._audit_findings: list[dict] = []
        self._patch_diff = ""

        row = QHBoxLayout()
        pick = QPushButton("Choose project…")
        pick.clicked.connect(self._audit_pick)
        self.audit_path_label = QLabel("No project selected")
        self.audit_path_label.setObjectName("subtitle")
        self.audit_btn = QPushButton("Audit project")
        self.audit_btn.setObjectName("primary")
        self.audit_btn.clicked.connect(self._run_audit)
        row.addWidget(pick)
        row.addWidget(self.audit_path_label, 1)
        row.addWidget(self.audit_btn)
        self.body.addLayout(row)

        self.audit_table = QTableWidget(0, 4)
        self.audit_table.setHorizontalHeaderLabels(["Severity", "File", "Line", "Finding"])
        self.audit_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.audit_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.audit_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.audit_table.verticalHeader().setVisible(False)
        self.audit_table.setShowGrid(False)
        self.body.addWidget(self.audit_table, 1)

        mid = QHBoxLayout()
        self.patch_btn = QPushButton("Suggest patch")
        self.patch_btn.clicked.connect(self._suggest_patch)
        mid.addWidget(self.patch_btn)
        mid.addStretch(1)
        self.audit_status = QLabel("")
        self.audit_status.setObjectName("subtitle")
        mid.addWidget(self.audit_status)
        self.body.addLayout(mid)

        self.patch_view = QTextEdit()
        self.patch_view.setReadOnly(True)
        self.patch_view.setPlaceholderText(
            "Select a finding and choose Suggest patch - the proposed diff appears here for review.")
        self.body.addWidget(self.patch_view, 1)

        actions = QHBoxLayout()
        actions.addStretch(1)
        self.apply_btn = QPushButton("Approve + apply")
        self.apply_btn.setObjectName("primary")
        self.apply_btn.clicked.connect(self._apply_patch)
        reject = QPushButton("Reject")
        reject.clicked.connect(self.patch_view.clear)
        actions.addWidget(self.apply_btn)
        actions.addWidget(reject)
        self.body.addLayout(actions)

    def _audit_pick(self):
        folder = QFileDialog.getExistingDirectory(self, "Choose project folder", str(Path.home()))
        if folder:
            self._audit_path = Path(folder)
            self.audit_path_label.setText(folder)

    def _run_audit(self):
        path = self._audit_path
        if not path:
            QMessageBox.information(self, "Project Audit", "Choose a project folder first.")
            return
        self.audit_status.setText("Auditing…")
        self.win._run_bg(lambda: audit.audit(path), on_ok=self._audit_done)

    def _audit_done(self, report: dict):
        self._audit_findings = report.get("audit_findings", [])
        self.audit_status.setText(
            f"{report['files_scanned']} files · {len(self._audit_findings)} findings")
        self.audit_table.setRowCount(len(self._audit_findings))
        for i, f in enumerate(self._audit_findings):
            for col, val in enumerate((f["severity"].upper(), f["file"],
                                       str(f.get("line") or ""), f["title"])):
                self.audit_table.setItem(i, col, QTableWidgetItem(val))

    def _suggest_patch(self):
        row = self.audit_table.currentRow()
        if row < 0 or not self._audit_findings:
            self.audit_status.setText("Select a finding first.")
            return
        finding = self._audit_findings[row]
        path = self._audit_path
        self.audit_status.setText("Drafting patch…")
        self.win._run_bg(lambda: audit.propose_patch(path, finding), on_ok=self._patch_ready)

    def _patch_ready(self, diff: str):
        self._patch_diff = diff
        self.patch_view.setPlainText(diff)
        self.audit_status.setText("Review the patch, then Approve or Reject.")

    def _apply_patch(self):
        diff = self._patch_diff
        if not diff.strip():
            self.audit_status.setText("No patch to apply.")
            return
        try:
            files = audit.apply_diff(self._audit_path, diff)
            self.audit_status.setText(
                f"Applied {', '.join(files) or 'nothing'} - backup in .lotus-backup/")
            db.log("info", "audit", f"patch applied: {files}")
            self.patch_view.clear()
            self._patch_diff = ""
        except Exception as exc:  # noqa: BLE001
            self.win._show_error(exc)

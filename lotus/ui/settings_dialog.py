"""Settings dialog for Lotus secrets, appearance, and integrations."""
from __future__ import annotations

from PyQt6.QtCore import QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QLineEdit,
    QMessageBox, QPushButton, QVBoxLayout,
)

from .. import ai, config, crashlog, db, pinlock, report, startup, touchid
from . import theme


def _section(text: str) -> QLabel:
    label = QLabel(text.upper())
    label.setObjectName("section")
    label.setContentsMargins(0, 8, 0, 0)
    return label


class SettingsDialog(QDialog):
    _touch_reply = pyqtSignal(bool)   # Touch ID reply, delivered on the UI thread

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Lotus Settings")
        self.setMinimumWidth(560)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 24, 26, 22)
        layout.setSpacing(10)

        title = QLabel("Settings")
        title.setObjectName("dialogTitle")
        layout.addWidget(title)

        layout.addWidget(_section("Gemini API key"))
        self.gemini_edit = QLineEdit()
        self.gemini_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.gemini_edit.setPlaceholderText("Stored locally — enter a new key to replace it")
        layout.addWidget(self.gemini_edit)

        gemini_row = QHBoxLayout()
        import_btn = QPushButton("Import from Jarvis")
        import_btn.clicked.connect(self._import_jarvis)
        test_btn = QPushButton("Test Gemini")
        test_btn.clicked.connect(self._test_gemini)
        gemini_row.addWidget(import_btn)
        gemini_row.addWidget(test_btn)
        gemini_row.addStretch(1)
        layout.addLayout(gemini_row)

        layout.addWidget(_section("GitHub token (optional, for private repo scans)"))
        self.github_edit = QLineEdit()
        self.github_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.github_edit.setPlaceholderText("Stored locally — enter a new token to replace it")
        layout.addWidget(self.github_edit)

        layout.addWidget(_section("Accent colour (applies instantly)"))
        theme_row = QHBoxLayout()
        for name in theme.THEME_NAMES:
            pal = theme.PALETTES[name]
            b = QPushButton(name.title())
            b.setStyleSheet(
                f"background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {pal['accent_from']}, "
                f"stop:1 {pal['accent_to']}); color: {pal['on_accent']}; "
                f"border: 1px solid {pal['accent_glow']};")
            b.clicked.connect(lambda checked=False, n=name: self._pick_theme(n))
            theme_row.addWidget(b)
        theme_row.addStretch(1)
        layout.addLayout(theme_row)

        layout.addWidget(_section("Security"))
        pin_row = QHBoxLayout()
        self.pin_state = QLabel("")
        self.pin_state.setObjectName("subtitle")
        self.pin_state.setWordWrap(True)
        pin_row.addWidget(self.pin_state, 1)
        self.pin_button = QPushButton("Set PIN")
        self.pin_button.clicked.connect(self._set_pin)
        self.pin_off_button = QPushButton("Turn off")
        self.pin_off_button.clicked.connect(self._pin_off)
        pin_row.addWidget(self.pin_button)
        pin_row.addWidget(self.pin_off_button)
        layout.addLayout(pin_row)
        self.touch_box = QCheckBox("Unlock with Touch ID (your PIN still works)")
        self.touch_box.setVisible(touchid.available())
        self.touch_box.toggled.connect(self._set_touch)
        self._touch_reply.connect(self._touch_done)
        layout.addWidget(self.touch_box)
        idle_row = QHBoxLayout()
        idle_label = QLabel("Lock after idle")
        idle_label.setObjectName("subtitle")
        idle_row.addWidget(idle_label)
        self.idle_choice = QComboBox()
        for mins in pinlock.IDLE_CHOICES:
            self.idle_choice.addItem("Never (only at launch)" if mins == 0 else f"{mins} minutes", mins)
        current = pinlock.idle_minutes()
        self.idle_choice.setCurrentIndex(max(0, self.idle_choice.findData(current)))
        self.idle_choice.currentIndexChanged.connect(self._set_idle)
        idle_row.addWidget(self.idle_choice)
        idle_row.addStretch(1)
        layout.addLayout(idle_row)
        self._refresh_pin()

        self.startup_check = QCheckBox(startup.checkbox_label())
        self.startup_check.setChecked(startup.is_enabled())
        self.startup_check.toggled.connect(self._toggle_startup)
        layout.addWidget(self.startup_check)

        layout.addWidget(_section("Support"))

        report_row = QHBoxLayout()
        email_report_btn = QPushButton("Send crash report")
        email_report_btn.clicked.connect(self._email_report)
        copy_report_btn = QPushButton("Copy error report")
        copy_report_btn.clicked.connect(self._copy_report)
        report_row.addWidget(email_report_btn)
        report_row.addWidget(copy_report_btn)
        report_row.addStretch(1)
        layout.addLayout(report_row)

        feedback_btn = QPushButton("Send feedback")
        feedback_btn.clicked.connect(self._send_feedback)
        layout.addWidget(feedback_btn)

        self.status = QLabel("")
        self.status.setWordWrap(True)
        self.status.setObjectName("thinking")
        layout.addWidget(self.status)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Close)
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Save")
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    # ── PIN lock ────────────────────────────────────────────────────────────
    def _refresh_pin(self):
        on = pinlock.is_enabled()
        self.pin_state.setText(
            "PIN lock is on. Lotus asks for it at launch and after the idle time below."
            if on else "No PIN set. Anyone at this computer can open Lotus.")
        self.pin_button.setText("Change PIN" if on else "Set PIN")
        self.pin_off_button.setVisible(on)
        self.idle_choice.setEnabled(on)
        self.touch_box.blockSignals(True)
        self.touch_box.setEnabled(on)
        self.touch_box.setChecked(pinlock.touch_id_enabled())
        self.touch_box.blockSignals(False)

    def _verify_pin(self, reason: str) -> bool:
        from .lock import PinVerifyDialog
        return PinVerifyDialog(self, reason).exec() == QDialog.DialogCode.Accepted

    def _set_pin(self):
        if pinlock.is_enabled() and not self._verify_pin("Enter your current PIN to change it."):
            return
        window = self.parent()
        if hasattr(window, "set_pin_dialog"):
            window.set_pin_dialog()
        else:
            from .lock import PinSetupDialog
            PinSetupDialog(self).exec()
        self._refresh_pin()

    def _pin_off(self):
        if not self._verify_pin("Enter your current PIN to turn the lock off."):
            return
        pinlock.clear_pin()
        window = self.parent()
        if hasattr(window, "refresh_lock_ui"):
            window.refresh_lock_ui()
            window.refresh_insights()
        self.status.setText("PIN lock turned off.")
        self._refresh_pin()

    def _set_touch(self, on: bool):
        if not on:
            pinlock.set_touch_id(False)
            return
        # Turning it on needs one successful Touch ID first. The reply comes
        # from a background thread, so hand it back to the UI thread.
        self.touch_box.setEnabled(False)
        touchid.authenticate("turn on Touch ID unlock for Lotus",
                             self._touch_reply.emit)

    def _touch_done(self, ok: bool):
        pinlock.set_touch_id(ok)
        self._refresh_pin()

    def _set_idle(self, _i: int):
        pinlock.set_idle_minutes(int(self.idle_choice.currentData() or 0))
        window = self.parent()
        if hasattr(window, "refresh_insights"):
            window.refresh_insights()

    def _pick_theme(self, name: str):
        window = self.parent()
        if hasattr(window, "apply_theme"):
            window.apply_theme(name)
        self.status.setText(f"Accent: {name}")
        db.log("info", "settings", f"theme switched to {name}")

    def _bg(self, fn, on_ok, on_err):
        """Run slow work off the UI thread through the main window's job pump."""
        window = self.parent()
        if hasattr(window, "_run_bg"):
            window._run_bg(fn, on_ok=on_ok, on_err=on_err)
            return
        try:
            on_ok(fn())
        except Exception as exc:  # noqa: BLE001
            on_err(exc)

    def _email_report(self):
        self.status.setText("Sending crash report…")
        self._bg(report.send_report, on_ok=self._report_done,
                 on_err=lambda _exc: self._report_done(False))

    def _report_done(self, ok: bool):
        if ok:
            self.status.setText("Sent — the developer will review it as soon as possible.")
        else:
            QDesktopServices.openUrl(QUrl(report.report_mailto()))
            self.status.setText(
                "Couldn't send directly — opened your mail app instead, just press Send.")

    def _copy_report(self):
        from PyQt6.QtWidgets import QApplication
        QApplication.clipboard().setText(crashlog.build_report())
        QMessageBox.information(
            self, "Error report",
            "Error report copied — paste it when reporting a bug to the developers.")

    def _send_feedback(self):
        if not report.feedback_email():
            QMessageBox.information(self, "Feedback",
                                    "Feedback email isn't configured yet.")
            return
        QDesktopServices.openUrl(QUrl(report.feedback_mailto()))

    def _toggle_startup(self, checked: bool):
        if startup.set_enabled(checked):
            self.status.setText(
                "Lotus will start at login." if checked
                else "Lotus will no longer start at login.")
        else:
            self.status.setText("Could not update the login startup entry.")
            self.startup_check.blockSignals(True)
            self.startup_check.setChecked(startup.is_enabled())
            self.startup_check.blockSignals(False)

    def _import_jarvis(self):
        for path in config.jarvis_config_candidates():
            key = config.read_jarvis_gemini_key(path)
            if key:
                self.gemini_edit.setText(key)
                self.status.setText(f"Loaded Gemini key from {path}.")
                return
        self.status.setText("No Jarvis Gemini key was found.")

    def _test_gemini(self):
        replacement = self.gemini_edit.text().strip()
        if replacement:
            config.save_gemini_key(replacement)
        self.status.setText("Testing Gemini connection…")
        self._bg(ai.ping,
                 on_ok=lambda reply: self.status.setText(f"Gemini answered: {reply[:80]}"),
                 on_err=lambda exc: self.status.setText(f"Gemini test failed: {exc}"))

    def _save(self):
        gemini = self.gemini_edit.text().strip()
        github = self.github_edit.text().strip()
        if gemini:
            config.save_gemini_key(gemini)
        if github:
            config.save_github_token(github)
        db.log("info", "settings", "settings saved")
        QMessageBox.information(self, "Saved", "Lotus settings were saved locally.")
        self.accept()

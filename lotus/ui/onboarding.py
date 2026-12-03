"""First-run onboarding: welcome, Gemini key, protection choices, optional
PIN, optional account, done. Replaces the old single-screen SetupDialog on a fresh install.

Every choice is optional and can be changed later in Settings or Scan.
Start-at-login is an OS-level change, so it is an unticked box the user must
tick themselves.
"""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QStackedWidget, QVBoxLayout, QWidget,
)

from .. import account, ai, config, db, startup
from . import theme
from .lock import PinSetupWidget
from .widgets import ReactorWidget

DONE_KEY = "onboarding_done"
SCAN_CHOICES = (("Off", 0), ("Every 30 minutes", 30), ("Every hour", 60), ("Every 2 hours", 120))


def needed() -> bool:
    """Show onboarding on a fresh install only (existing users keep going)."""
    return db.get_setting(DONE_KEY, "") != "1" and not config.is_configured()


def _text(text: str, name: str = "subtitle") -> QLabel:
    label = QLabel(text)
    label.setObjectName(name)
    label.setWordWrap(True)
    return label


class OnboardingDialog(QDialog):
    STEPS = ("Welcome", "Gemini key", "Protection", "PIN", "Account", "Ready")
    READY = 5

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Welcome to Lotus")
        self.setModal(True)
        self.setFixedSize(760, 560)
        self._pin_set = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(26, 24, 26, 22)
        outer.setSpacing(16)

        dots = QHBoxLayout()
        dots.setSpacing(6)
        self._dots: list[QLabel] = []
        for _ in self.STEPS:
            d = QLabel()
            d.setObjectName("stepDot")
            dots.addWidget(d)
            self._dots.append(d)
        dots.addStretch(1)
        self.step_name = QLabel("")
        self.step_name.setObjectName("cardHint")
        dots.addWidget(self.step_name)
        outer.addLayout(dots)

        self.pages = QStackedWidget()
        for build in (self._welcome, self._gemini, self._protection, self._pin, self._account, self._ready):
            page = QWidget()
            col = QVBoxLayout(page)
            col.setContentsMargins(0, 0, 0, 0)
            col.setSpacing(12)
            build(col)
            self.pages.addWidget(page)
        outer.addWidget(self.pages, 1)

        nav = QHBoxLayout()
        self.back_button = QPushButton("Back")
        self.back_button.clicked.connect(lambda: self._go(self.pages.currentIndex() - 1))
        self.skip_button = QPushButton("Skip for now")
        self.skip_button.clicked.connect(self._skip)
        self.next_button = QPushButton("Get started")
        self.next_button.setObjectName("primary")
        self.next_button.clicked.connect(self._next)
        nav.addWidget(self.back_button)
        nav.addStretch(1)
        nav.addWidget(self.skip_button)
        nav.addWidget(self.next_button)
        outer.addLayout(nav)
        self._go(0)

    # ── Pages ───────────────────────────────────────────────────────────────
    def _welcome(self, col: QVBoxLayout):
        row = QHBoxLayout()
        row.setSpacing(28)
        row.addWidget(ReactorWidget(self, size=220), 0, Qt.AlignmentFlag.AlignVCenter)
        text = QVBoxLayout()
        text.setSpacing(10)
        text.addStretch(1)
        text.addWidget(_text("Meet Lotus", "heroTitle"))
        text.addWidget(_text("Your cybersecurity AI. It runs on this computer, keeps its memory "
                             "here, and answers with Google Gemini using your own key."))
        pal = theme.current()
        for line in ("Scans folders, drives and GitHub repos; quarantines threats, never deletes",
                     "Explains findings and answers security questions in plain English",
                     "Dashboard and alerts built only from your own scans",
                     "Optional PIN lock when you step away"):
            text.addWidget(_text(f"<span style='color:{pal['accent_glow']}'>●</span>&nbsp; {line}", "feature"))
        text.addStretch(1)
        row.addLayout(text, 1)
        col.addLayout(row, 1)

    def _gemini(self, col: QVBoxLayout):
        col.addWidget(_text("Connect Gemini", "dialogTitle"))
        col.addWidget(_text(
            "Lotus answers with Google Gemini using your own API key. The key stays in this app's "
            "local config folder and is never uploaded anywhere else."))
        link = QLabel('Need one? <a href="https://aistudio.google.com/apikey">Create a free Gemini '
                      'API key in Google AI Studio</a>.')
        link.setOpenExternalLinks(True)
        link.setWordWrap(True)
        col.addWidget(link)
        self.key_edit = QLineEdit()
        self.key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.key_edit.setPlaceholderText("Paste your Gemini API key")
        self.key_edit.setAccessibleName("Gemini API key")
        col.addWidget(self.key_edit)
        row = QHBoxLayout()
        jarvis = QPushButton("Import from Jarvis")
        jarvis.clicked.connect(self._import_jarvis)
        test = QPushButton("Test key")
        test.clicked.connect(self._test_key)
        row.addWidget(jarvis)
        row.addWidget(test)
        row.addStretch(1)
        col.addLayout(row)
        self.key_status = _text("", "thinking")
        col.addWidget(self.key_status)
        col.addStretch(1)

    def _protection(self, col: QVBoxLayout):
        col.addWidget(_text("Protection", "dialogTitle"))
        col.addWidget(_text("Pick how Lotus watches this computer. You can change any of this later."))
        card = QFrame()
        card.setObjectName("card")
        c = QVBoxLayout(card)
        c.setContentsMargins(18, 16, 18, 16)
        c.setSpacing(10)
        row = QHBoxLayout()
        row.addWidget(_text("Scan automatically (Downloads unless you pick another target in Scan)"), 1)
        self.scan_choice = QComboBox()
        for label, mins in SCAN_CHOICES:
            self.scan_choice.addItem(label, mins)
        self.scan_choice.setCurrentIndex(2)
        row.addWidget(self.scan_choice)
        c.addLayout(row)
        self.startup_box = QCheckBox(startup.checkbox_label())
        self.startup_box.setChecked(False)  # OS-level change: only if the user ticks it
        c.addWidget(self.startup_box)
        col.addWidget(card)

        col.addWidget(_text("Accent colour", "section"))
        accents = QHBoxLayout()
        for name in theme.THEME_NAMES:
            pal = theme.PALETTES[name]
            b = QPushButton(name.title())
            b.setStyleSheet(
                f"background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {pal['accent_from']}, "
                f"stop:1 {pal['accent_to']}); color: {pal['on_accent']}; border: 1px solid {pal['accent_glow']};")
            b.clicked.connect(lambda _c=False, n=name: self._pick_theme(n))
            accents.addWidget(b)
        accents.addStretch(1)
        col.addLayout(accents)
        col.addStretch(1)

    def _pin(self, col: QVBoxLayout):
        col.addWidget(_text("Lock Lotus with a PIN", "dialogTitle"))
        col.addWidget(_text("Optional. The PIN locks the Lotus window at launch and after 10 minutes idle "
                            "(you can change that in Settings). It doesn't encrypt files on disk."))
        self.pin_setup = PinSetupWidget()
        self.pin_setup.recovery.confirmed.connect(lambda _ok: self._sync_buttons())
        col.addWidget(self.pin_setup, 1)

    def _account(self, col: QVBoxLayout):
        from .pages.account import DEV_ACCESS, NEVER, AuthForm
        col.addWidget(_text("Sync across devices", "dialogTitle"))
        col.addWidget(_text("Optional. With a free Lotus account, your accent colour, auto-scan setting, "
                            f"Lotus's personality and memories follow you to your other computers. {NEVER}"))
        col.addWidget(_text(DEV_ACCESS, "cardHint"))
        run_bg = getattr(self.parent(), "_run_bg", None) or (
            lambda fn, ok, err: self._run_inline(fn, ok, err))
        self.auth_form = AuthForm(run_bg)
        self.auth_form.signed_in.connect(self._on_signed_in)
        col.addWidget(self.auth_form)
        col.addStretch(1)

    @staticmethod
    def _run_inline(fn, ok, err):
        try:
            ok(fn())
        except Exception as exc:  # noqa: BLE001
            err(exc)

    def _on_signed_in(self):
        window = self.parent()
        if hasattr(window, "account_sync"):
            window.account_sync(manual=True)
        self._go(self.READY)

    def _ready(self, col: QVBoxLayout):
        col.addStretch(1)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(ReactorWidget(self, size=150))
        row.addStretch(1)
        col.addLayout(row)
        title = _text("You're set", "heroTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        col.addWidget(title)
        self.summary = _text("")
        self.summary.setAlignment(Qt.AlignmentFlag.AlignCenter)
        col.addWidget(self.summary)
        col.addStretch(1)

    # ── Navigation ──────────────────────────────────────────────────────────
    def _go(self, index: int):
        index = max(0, min(index, self.pages.count() - 1))
        self.pages.setCurrentIndex(index)
        for i, d in enumerate(self._dots):
            d.setProperty("active", i == index)
            d.style().unpolish(d)
            d.style().polish(d)
        self.step_name.setText(f"Step {index + 1} of {len(self.STEPS)} · {self.STEPS[index]}")
        if index == self.READY:
            self.summary.setText(self._summary())
        self._sync_buttons()

    def _sync_buttons(self):
        i = self.pages.currentIndex()
        showing_code = i == 3 and self.pin_setup.showing_code
        self.back_button.setVisible(0 < i < self.READY and not showing_code)
        self.skip_button.setVisible(i in (1, 3) and not showing_code)
        self.next_button.setText({0: "Get started", 3: "Set PIN", self.READY: "Open Lotus"}.get(i, "Continue"))
        if i == 4 and not account.is_signed_in():
            self.next_button.setText("Continue without account")
        if showing_code:
            self.next_button.setText("Continue")
            self.next_button.setEnabled(self.pin_setup.recovery.saved.isChecked())
        else:
            self.next_button.setEnabled(True)

    def _next(self):
        i = self.pages.currentIndex()
        if i == 1:
            key = self.key_edit.text().strip()
            if key and len(key) <= 15:
                self.key_status.setText("That doesn't look like a Gemini API key.")
                return
            if key:
                config.save_gemini_key(key)
                db.log("info", "setup", "Gemini API key saved")
        elif i == 2:
            self._apply_protection()
        elif i == 3 and not self.pin_setup.showing_code:
            if not self.pin_setup.submit():
                return
            self._pin_set = True
            self._sync_buttons()
            return
        elif i == self.READY:
            self._finish()
            return
        self._go(i + 1)

    def _skip(self):
        self._go(self.pages.currentIndex() + 1)

    def reject(self):
        """Closing early still counts as done; nothing half-set is left behind
        except a PIN whose code hasn't been confirmed, which blocks closing."""
        if self.pages.currentIndex() == 3 and self.pin_setup.showing_code \
                and not self.pin_setup.recovery.saved.isChecked():
            return
        db.set_setting(DONE_KEY, "1")
        super().reject()

    def _finish(self):
        db.set_setting(DONE_KEY, "1")
        db.log("info", "setup", "onboarding finished")
        self.accept()

    # ── Actions ─────────────────────────────────────────────────────────────
    def _import_jarvis(self):
        for path in config.jarvis_config_candidates():
            key = config.read_jarvis_gemini_key(path)
            if key:
                self.key_edit.setText(key)
                self.key_status.setText("Imported the Gemini key Jarvis uses on this computer.")
                db.log("info", "setup", f"imported Gemini key candidate from {path}")
                return
        self.key_status.setText("No Jarvis Gemini key was found on this computer.")

    def _test_key(self):
        key = self.key_edit.text().strip()
        if len(key) <= 15:
            self.key_status.setText("Paste a Gemini API key first.")
            return
        config.save_gemini_key(key)
        self.key_status.setText("Testing…")
        ok = lambda reply: self.key_status.setText(f"Gemini answered: {reply[:80]}")
        err = lambda exc: self.key_status.setText(f"Gemini test failed: {exc}")
        window = self.parent()
        if hasattr(window, "_run_bg"):
            window._run_bg(ai.ping, on_ok=ok, on_err=err)
        else:
            try:
                ok(ai.ping())
            except Exception as exc:  # noqa: BLE001
                err(exc)

    def _pick_theme(self, name: str):
        window = self.parent()
        if hasattr(window, "apply_theme"):
            window.apply_theme(name)
        else:
            config.save_setting("ui_theme", name)
            theme.set_current(name)
        self.setStyleSheet(theme.stylesheet(name))
        self.update()

    def _apply_protection(self):
        mins = int(self.scan_choice.currentData() or 0)
        window = self.parent()
        scan = window.page("scan") if hasattr(window, "page") else None
        if scan is not None and hasattr(scan, "set_schedule"):
            scan.set_schedule(mins)
        else:
            db.set_setting("scan_interval_min", str(mins))
        if self.startup_box.isChecked() and not startup.is_enabled():
            if not startup.set_enabled(True):
                db.log("warning", "setup", "could not enable start at login")

    def _summary(self) -> str:
        bits = ["Gemini connected" if config.is_configured() else "Gemini not set (add it in Settings)"]
        mins = int(self.scan_choice.currentData() or 0)
        bits.append(f"auto-scan every {mins} minutes" if mins else "auto-scan off")
        bits.append("PIN lock on" if self._pin_set else "no PIN")
        me = account.current()
        bits.append(f"syncing as {me['email']}" if me else "no account")
        return " · ".join(bits) + ".\nYour Dashboard shows what's on and what's left."

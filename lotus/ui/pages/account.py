"""Account (optional): sign in or create a Lotus account to sync settings,
personality and memories across devices, and see the device list.
Lotus works fully without an account."""
from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
    QStackedWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from ... import account, cloudsync, insights
from .base import Page, make_table

SYNCS = "Accent colour and auto-scan setting · Lotus's personality profile · Memories"
DEV_ACCESS = ("During the beta, synced items are stored as plain cloud documents on Google Firebase. "
              "Other users can't read them, but the Lotus developer can see them in the Firebase "
              "console, which makes fixing sync problems easier while Lotus is in development.")
NEVER = "API keys, GitHub token, PIN, chat history, scans, logs and quarantined files stay on this computer."


def _text(text: str, name: str = "subtitle") -> QLabel:
    label = QLabel(text)
    label.setObjectName(name)
    label.setWordWrap(True)
    return label


def _link(text: str) -> QPushButton:
    b = QPushButton(text)
    b.setObjectName("linkButton")
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    return b


class AuthForm(QWidget):
    """Sign in / create account form. `run_bg(fn, on_ok, on_err)` keeps the
    network calls off the UI thread."""

    signed_in = pyqtSignal()

    def __init__(self, run_bg, parent=None):
        super().__init__(parent)
        self._run_bg = run_bg
        self._creating = False
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(10)
        self.heading = _text("", "cardTitle")
        col.addWidget(self.heading)
        self.email = QLineEdit()
        self.email.setPlaceholderText("Email")
        self.email.setAccessibleName("Email")
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.setPlaceholderText("Password")
        self.password.setAccessibleName("Password")
        self.confirm = QLineEdit()
        self.confirm.setEchoMode(QLineEdit.EchoMode.Password)
        self.confirm.setPlaceholderText(f"Confirm password (at least {account.MIN_PASSWORD} characters)")
        self.confirm.setAccessibleName("Confirm password")
        for field in (self.email, self.password, self.confirm):
            field.returnPressed.connect(self.submit)
            col.addWidget(field)
        self.submit_button = QPushButton("")
        self.submit_button.setObjectName("primary")
        self.submit_button.clicked.connect(self.submit)
        col.addWidget(self.submit_button)
        links = QHBoxLayout()
        self.switch = _link("")
        self.switch.clicked.connect(lambda: self.set_mode(not self._creating))
        self.forgot = _link("Forgot password?")
        self.forgot.clicked.connect(self._forgot)
        links.addWidget(self.switch)
        links.addStretch(1)
        links.addWidget(self.forgot)
        col.addLayout(links)
        self.status = _text("", "thinking")
        col.addWidget(self.status)
        self.set_mode(False)

    def set_mode(self, creating: bool):
        self._creating = creating
        self.heading.setText("Create a Lotus account" if creating else "Sign in to Lotus")
        self.confirm.setVisible(creating)
        self.forgot.setVisible(not creating)
        self.submit_button.setText("Create account" if creating else "Sign in")
        self.switch.setText("I already have an account" if creating else "Create an account")
        self.status.setText("")

    def _busy(self, busy: bool, text: str = ""):
        for w in (self.email, self.password, self.confirm, self.submit_button, self.switch, self.forgot):
            w.setEnabled(not busy)
        self.status.setText(text)

    def submit(self):
        email, password = self.email.text().strip(), self.password.text()
        if self._creating and password != self.confirm.text():
            self.status.setText("The two passwords don't match.")
            return
        fn = account.sign_up if self._creating else account.sign_in
        self._busy(True, "Creating your account…" if self._creating else "Signing in…")

        def ok(_me):
            self._busy(False)
            self.password.clear()
            self.confirm.clear()
            self.signed_in.emit()

        def err(exc):
            self._busy(False, str(exc))

        self._run_bg(lambda: fn(email, password), ok, err)

    def _forgot(self):
        email = self.email.text().strip()
        if not email:
            self.status.setText("Type your email above, then press Forgot password? again.")
            return
        self._busy(True, "Sending…")
        self._run_bg(lambda: account.send_password_reset(email),
                     lambda _r: self._busy(False, "If that email has an account, a reset link is on its way."),
                     lambda exc: self._busy(False, str(exc)))


class DeleteAccountDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Delete account")
        self.setModal(True)
        self.setMinimumWidth(420)
        col = QVBoxLayout(self)
        col.setContentsMargins(26, 24, 26, 22)
        col.setSpacing(12)
        col.addWidget(_text("Delete your Lotus account?", "dialogTitle"))
        col.addWidget(_text("This permanently deletes the account and everything synced to it "
                            "(settings, personality, memories, device list). It can't be undone. "
                            "Data on this computer is kept."))
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.setPlaceholderText("Password")
        self.password.setAccessibleName("Password")
        col.addWidget(self.password)
        row = QHBoxLayout()
        row.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        delete = QPushButton("Delete account")
        delete.setObjectName("dangerButton")
        delete.clicked.connect(lambda: self.password.text() and self.accept())
        row.addWidget(cancel)
        row.addWidget(delete)
        col.addLayout(row)


class AccountPage(Page):
    key = "account"
    title = "Account"
    subtitle = "Optional. Sign in to keep Lotus in sync across your devices. Everything works without an account."
    icon = "account"
    group = "support"

    def build(self):
        self._devices: list[dict] = []
        self.stack = QStackedWidget()
        self.body.addWidget(self.stack, 1)

        # Signed out
        out = QWidget()
        oc = QHBoxLayout(out)
        oc.setContentsMargins(0, 0, 0, 0)
        oc.setSpacing(14)
        card = QFrame()
        card.setObjectName("card")
        card.setMaximumWidth(460)
        cc = QVBoxLayout(card)
        cc.setContentsMargins(22, 20, 22, 20)
        self.form = AuthForm(self.win._run_bg)
        self.form.signed_in.connect(self._on_signed_in)
        cc.addWidget(self.form)
        cc.addStretch(1)
        oc.addWidget(card, 1)
        info = QFrame()
        info.setObjectName("card")
        ic = QVBoxLayout(info)
        ic.setContentsMargins(22, 20, 22, 20)
        ic.setSpacing(10)
        ic.addWidget(_text("What syncs", "cardTitle"))
        ic.addWidget(_text(SYNCS))
        ic.addWidget(_text("What never leaves this computer", "cardTitle"))
        ic.addWidget(_text(NEVER))
        ic.addWidget(_text("Who can see synced items", "cardTitle"))
        ic.addWidget(_text(DEV_ACCESS))
        ic.addStretch(1)
        oc.addWidget(info, 1)
        self.stack.addWidget(out)

        # Signed in
        signed = QWidget()
        sc = QVBoxLayout(signed)
        sc.setContentsMargins(0, 0, 0, 0)
        sc.setSpacing(12)
        top = QFrame()
        top.setObjectName("card")
        tc = QHBoxLayout(top)
        tc.setContentsMargins(22, 18, 22, 18)
        names = QVBoxLayout()
        self.email_label = _text("", "cardTitle")
        self.sync_label = _text("", "cardHint")
        names.addWidget(self.email_label)
        names.addWidget(self.sync_label)
        names.addWidget(_text(f"Syncs: {SYNCS}.", "cardHint"))
        names.addWidget(_text(DEV_ACCESS, "cardHint"))
        tc.addLayout(names, 1)
        self.sync_button = QPushButton("Sync now")
        self.sync_button.setObjectName("primary")
        self.sync_button.clicked.connect(lambda: self.win.account_sync(manual=True))
        sign_out = QPushButton("Sign out")
        sign_out.clicked.connect(self._sign_out)
        tc.addWidget(self.sync_button, 0, Qt.AlignmentFlag.AlignVCenter)
        tc.addWidget(sign_out, 0, Qt.AlignmentFlag.AlignVCenter)
        sc.addWidget(top)

        bar = QHBoxLayout()
        bar.addWidget(_text("Devices", "cardTitle"))
        bar.addStretch(1)
        self.forget_button = QPushButton("Remove from list")
        self.forget_button.setToolTip("Removes a device you no longer use. If it syncs again, it reappears.")
        self.forget_button.clicked.connect(self._forget)
        bar.addWidget(self.forget_button)
        sc.addLayout(bar)
        self.table = make_table(["Device", "System", "Lotus", "Last seen"])
        self.table.itemSelectionChanged.connect(self._sync_buttons)
        sc.addWidget(self.table, 1)
        bottom = QHBoxLayout()
        self.status = _text("", "thinking")
        bottom.addWidget(self.status, 1)
        delete = QPushButton("Delete account")
        delete.setObjectName("dangerButton")
        delete.clicked.connect(self._delete)
        bottom.addWidget(delete)
        sc.addLayout(bottom)
        self.stack.addWidget(signed)
        self.render()

    def on_show(self):
        self.render()
        if account.is_signed_in():
            self.refresh_devices()

    def render(self):
        me = account.current()
        self.stack.setCurrentIndex(1 if me else 0)
        if not me:
            return
        self.email_label.setText(me["email"])
        last = insights.parse_time(cloudsync.last_sync()) if cloudsync.last_sync() else None
        self.sync_label.setText(f"Last synced {insights.ago(last)}" if last else "Not synced yet")
        self._sync_buttons()

    def set_status(self, text: str):
        self.status.setText(text)

    def set_syncing(self, busy: bool):
        self.sync_button.setEnabled(not busy)
        self.sync_button.setText("Syncing…" if busy else "Sync now")

    def refresh_devices(self):
        self.win._run_bg(cloudsync.devices, on_ok=self._show_devices,
                         on_err=lambda exc: self.set_status(str(exc)))

    def _show_devices(self, devices: list[dict]):
        self._devices = devices
        self.table.setRowCount(len(devices))
        for row, d in enumerate(devices):
            seen = insights.parse_time(d.get("last_seen", ""))
            name = d.get("name", "") + ("  (this device)" if d.get("this_device") else "")
            for col, text in enumerate((name, d.get("platform", ""), d.get("app_version", ""),
                                        insights.ago(seen) if seen else "")):
                self.table.setItem(row, col, QTableWidgetItem(text))
        self._sync_buttons()

    def _selected(self) -> dict | None:
        rows = self.table.selectionModel().selectedRows() if self.table.selectionModel() else []
        return self._devices[rows[0].row()] if rows and rows[0].row() < len(self._devices) else None

    def _sync_buttons(self):
        d = self._selected()
        self.forget_button.setEnabled(bool(d and not d.get("this_device")))

    def _forget(self):
        d = self._selected()
        if not d or d.get("this_device"):
            return
        self.win._run_bg(lambda: cloudsync.forget_device(d["id"]),
                         on_ok=lambda _r: self.refresh_devices(),
                         on_err=lambda exc: self.set_status(str(exc)))

    def _on_signed_in(self):
        self.render()
        self.set_status("Signed in. Syncing…")
        self.win.account_sync(manual=True)

    def _sign_out(self):
        answer = QMessageBox.question(
            self, "Sign out",
            "Sign out of your Lotus account on this computer?\n\n"
            "Your settings, personality and memories stay here; they just stop syncing.")
        if answer == QMessageBox.StandardButton.Yes:
            account.sign_out()
            self.render()

    def _delete(self):
        dialog = DeleteAccountDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        password = dialog.password.text()
        self.set_status("Deleting your account…")

        def done(_r):
            self.render()
            QMessageBox.information(self, "Account deleted",
                                    "Your Lotus account and its synced data were deleted. "
                                    "Everything on this computer is still here.")

        self.win._run_bg(lambda: account.delete_account(password), on_ok=done,
                         on_err=lambda exc: self.set_status(f"Couldn't delete the account: {exc}"))

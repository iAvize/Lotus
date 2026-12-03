"""PIN lock UI: the full-window lock screen, the set-PIN dialog (with the
one-time recovery code) and a small verify-PIN dialog for Settings.
Storage and attempt limits live in lotus/pinlock.py."""
from __future__ import annotations

from PyQt6.QtCore import QRegularExpression, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QRegularExpressionValidator
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QStackedWidget, QVBoxLayout, QWidget,
)

from .. import pinlock, touchid
from .shell import Backdrop
from .widgets import ReactorWidget


class PinField(QLineEdit):
    def __init__(self, placeholder: str = "PIN", parent=None):
        super().__init__(parent)
        self.setObjectName("pinField")
        self.setEchoMode(QLineEdit.EchoMode.Password)
        self.setMaxLength(pinlock.MAX_LEN)
        self.setValidator(QRegularExpressionValidator(QRegularExpression(r"\d{0,8}"), self))
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setPlaceholderText(placeholder)
        self.setAccessibleName(placeholder)
        self.setInputMethodHints(Qt.InputMethodHint.ImhDigitsOnly)


def _label(text: str, name: str, centre: bool = True, wrap: bool = True) -> QLabel:
    label = QLabel(text)
    label.setObjectName(name)
    label.setWordWrap(wrap)
    if centre:
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return label


def _link(text: str) -> QPushButton:
    b = QPushButton(text)
    b.setObjectName("linkButton")
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    return b


class LockScreen(Backdrop):
    """Covers the whole window while Lotus is locked."""

    unlocked = pyqtSignal()
    recovered = pyqtSignal()   # PIN was cleared with the recovery code
    _touch_result = pyqtSignal(bool)   # Touch ID reply, delivered on the UI thread

    def __init__(self, parent=None):
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.addStretch(1)
        card = QFrame()
        card.setObjectName("lockCard")
        card.setFixedWidth(400)
        col = QVBoxLayout(card)
        col.setContentsMargins(32, 30, 32, 28)
        col.setSpacing(12)
        self.reactor = ReactorWidget(card, size=120)
        col.addWidget(self.reactor, 0, Qt.AlignmentFlag.AlignHCenter)
        col.addWidget(_label("Lotus is locked", "lockTitle"))

        self.modes = QStackedWidget()
        # PIN mode
        pin_page = QWidget()
        pc = QVBoxLayout(pin_page)
        pc.setContentsMargins(0, 0, 0, 0)
        pc.setSpacing(10)
        pc.addWidget(_label("Enter your PIN to continue.", "subtitle"))
        self.pin = PinField("PIN")
        self.pin.returnPressed.connect(self._try_pin)
        pc.addWidget(self.pin)
        self.unlock_button = QPushButton("Unlock")
        self.unlock_button.setObjectName("primary")
        self.unlock_button.clicked.connect(self._try_pin)
        pc.addWidget(self.unlock_button)
        self.touch_button = QPushButton("Unlock with Touch ID")
        self.touch_button.setAccessibleName("Unlock with Touch ID")
        self.touch_button.clicked.connect(self._try_touch)
        self.touch_button.hide()
        pc.addWidget(self.touch_button)
        forgot = _link("Forgot PIN?")
        forgot.clicked.connect(lambda: self._mode(1))
        pc.addWidget(forgot, 0, Qt.AlignmentFlag.AlignHCenter)
        self.modes.addWidget(pin_page)
        # Recovery mode
        rec_page = QWidget()
        rc = QVBoxLayout(rec_page)
        rc.setContentsMargins(0, 0, 0, 0)
        rc.setSpacing(10)
        rc.addWidget(_label("Enter the recovery code you saved when you set your PIN. "
                            "It turns the PIN off so you can set a new one.", "subtitle"))
        self.code = QLineEdit()
        self.code.setObjectName("pinField")
        self.code.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.code.setPlaceholderText("XXXX-XXXX-XXXX-XXXX")
        self.code.setAccessibleName("Recovery code")
        self.code.returnPressed.connect(self._try_code)
        rc.addWidget(self.code)
        use = QPushButton("Use recovery code")
        use.setObjectName("primary")
        use.clicked.connect(self._try_code)
        rc.addWidget(use)
        back = _link("Back to PIN")
        back.clicked.connect(lambda: self._mode(0))
        rc.addWidget(back, 0, Qt.AlignmentFlag.AlignHCenter)
        self.modes.addWidget(rec_page)
        col.addWidget(self.modes)

        self.error = _label("", "error")
        col.addWidget(self.error)
        outer.addWidget(card, 0, Qt.AlignmentFlag.AlignHCenter)
        outer.addStretch(1)

        self._wait_timer = QTimer(self)
        self._wait_timer.timeout.connect(self._tick_wait)
        self._touch_result.connect(self._on_touch)
        self._touch_busy = False

    # ── Flow ────────────────────────────────────────────────────────────────
    def reset(self):
        self._mode(0)
        self.error.setText("")
        self._tick_wait()
        QTimer.singleShot(0, self.pin.setFocus)
        use_touch = pinlock.touch_id_enabled() and touchid.available()
        self.touch_button.setVisible(use_touch)
        if use_touch:
            QTimer.singleShot(350, self._try_touch)

    def _try_touch(self):
        if self._touch_busy or not self.isVisible():
            return
        self._touch_busy = True
        touchid.authenticate("unlock Lotus", self._touch_result.emit)

    def _on_touch(self, ok: bool):
        self._touch_busy = False
        if ok:
            pinlock.touch_id_unlocked()
            self.pin.clear()
            self.error.setText("")
            self.unlocked.emit()
        else:
            self.pin.setFocus()

    def _mode(self, index: int):
        self.modes.setCurrentIndex(index)
        self.pin.clear()
        self.code.clear()
        self.error.setText("")
        (self.pin if index == 0 else self.code).setFocus()

    def _try_pin(self):
        if pinlock.wait_seconds():
            return self._tick_wait()
        if pinlock.check_pin(self.pin.text()):
            self.pin.clear()
            self.error.setText("")
            self.unlocked.emit()
            return
        self.pin.clear()
        self._after_miss("Wrong PIN.")

    def _try_code(self):
        if pinlock.wait_seconds():
            return self._tick_wait()
        if pinlock.use_recovery_code(self.code.text()):
            self.code.clear()
            self.error.setText("")
            self.recovered.emit()
            return
        self._after_miss("That recovery code doesn't match.")

    def _after_miss(self, text: str):
        left = pinlock.FREE_ATTEMPTS - pinlock.failures()
        if pinlock.wait_seconds():
            self._tick_wait()
        elif left > 0:
            self.error.setText(f"{text} {left} more tr{'ies' if left != 1 else 'y'} before a short wait.")
        else:
            self.error.setText(text)

    def _tick_wait(self):
        wait = pinlock.wait_seconds()
        busy = wait > 0
        self.unlock_button.setEnabled(not busy)
        self.pin.setEnabled(not busy)
        self.code.setEnabled(not busy)
        if busy:
            self.error.setText(f"Too many wrong tries. Try again in {wait} s.")
            if not self._wait_timer.isActive():
                self._wait_timer.start(1000)
        else:
            self._wait_timer.stop()
            if self.error.text().startswith("Too many"):
                self.error.setText("")
                self.pin.setFocus()


class RecoveryCodeView(QWidget):
    """Shows a recovery code once, with copy and an 'I saved it' check."""

    confirmed = pyqtSignal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(10)
        col.addWidget(_label(
            "Save this recovery code somewhere safe, such as a password manager. "
            "It's the only way back in if you forget your PIN, and Lotus can't show it again.",
            "subtitle", centre=False))
        self.code_label = QLabel("")
        self.code_label.setObjectName("recoveryCode")
        self.code_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.code_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        col.addWidget(self.code_label)
        row = QHBoxLayout()
        self.copy_button = QPushButton("Copy code")
        self.copy_button.clicked.connect(self._copy)
        row.addWidget(self.copy_button)
        row.addStretch(1)
        col.addLayout(row)
        self.saved = QCheckBox("I've saved my recovery code")
        self.saved.toggled.connect(self.confirmed.emit)
        col.addWidget(self.saved)
        col.addStretch(1)

    def set_code(self, code: str):
        self.code_label.setText(code)
        self.saved.setChecked(False)

    def _copy(self):
        QApplication.clipboard().setText(self.code_label.text())
        self.copy_button.setText("Copied")


class PinSetupWidget(QWidget):
    """New PIN + confirm, then the recovery code. Emits done() once the user
    confirms they saved the code."""

    done = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.stack = QStackedWidget(self)
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.addWidget(self.stack)

        entry = QWidget()
        ec = QVBoxLayout(entry)
        ec.setContentsMargins(0, 0, 0, 0)
        ec.setSpacing(10)
        ec.addWidget(_label(f"Choose a PIN of {pinlock.MIN_LEN} to {pinlock.MAX_LEN} digits. "
                            "Lotus asks for it when it opens and after it has been idle.",
                            "subtitle", centre=False))
        self.first = PinField("New PIN")
        self.second = PinField("Confirm PIN")
        self.second.returnPressed.connect(self.submit)
        ec.addWidget(self.first)
        ec.addWidget(self.second)
        self.error = _label("", "error", centre=False)
        ec.addWidget(self.error)
        ec.addStretch(1)
        self.stack.addWidget(entry)

        self.recovery = RecoveryCodeView()
        self.recovery.confirmed.connect(lambda ok: ok and self.done.emit())
        self.stack.addWidget(self.recovery)

    @property
    def showing_code(self) -> bool:
        return self.stack.currentIndex() == 1

    def submit(self) -> bool:
        a, b = self.first.text(), self.second.text()
        problem = pinlock.valid_pin(a)
        if not problem and a != b:
            problem = "The two PINs don't match."
        if problem:
            self.error.setText(problem)
            return False
        self.recovery.set_code(pinlock.set_pin(a))
        self.first.clear()
        self.second.clear()
        self.error.setText("")
        self.stack.setCurrentIndex(1)
        return True


class PinSetupDialog(QDialog):
    def __init__(self, parent=None, title: str = "Set a PIN"):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(440)
        col = QVBoxLayout(self)
        col.setContentsMargins(26, 24, 26, 22)
        col.setSpacing(14)
        col.addWidget(_label(title, "dialogTitle", centre=False))
        self.setup = PinSetupWidget()
        col.addWidget(self.setup)
        row = QHBoxLayout()
        row.addStretch(1)
        self.cancel = QPushButton("Cancel")
        self.cancel.clicked.connect(self.reject)
        self.next = QPushButton("Set PIN")
        self.next.setObjectName("primary")
        self.next.clicked.connect(self._next)
        row.addWidget(self.cancel)
        row.addWidget(self.next)
        col.addLayout(row)
        self.setup.recovery.confirmed.connect(self.next.setEnabled)

    def _next(self):
        if self.setup.showing_code:
            self.accept()
        elif self.setup.submit():
            self.cancel.hide()   # the PIN is set now; finishing needs the code saved
            self.next.setText("Done")
            self.next.setEnabled(False)

    def reject(self):
        if self.setup.showing_code and not self.setup.recovery.saved.isChecked():
            return  # don't let the only copy of the code vanish unseen
        super().reject()


class PinVerifyDialog(QDialog):
    """Asks for the current PIN before changing or turning it off."""

    def __init__(self, parent=None, reason: str = "Enter your current PIN."):
        super().__init__(parent)
        self.setWindowTitle("Confirm PIN")
        self.setModal(True)
        self.setMinimumWidth(360)
        col = QVBoxLayout(self)
        col.setContentsMargins(26, 24, 26, 22)
        col.setSpacing(12)
        col.addWidget(_label("Confirm PIN", "dialogTitle", centre=False))
        col.addWidget(_label(reason, "subtitle", centre=False))
        self.pin = PinField("Current PIN")
        self.pin.returnPressed.connect(self._check)
        col.addWidget(self.pin)
        self.error = _label("", "error", centre=False)
        col.addWidget(self.error)
        row = QHBoxLayout()
        row.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        ok = QPushButton("Continue")
        ok.setObjectName("primary")
        ok.clicked.connect(self._check)
        row.addWidget(cancel)
        row.addWidget(ok)
        col.addLayout(row)

    def _check(self):
        wait = pinlock.wait_seconds()
        if wait:
            self.error.setText(f"Too many wrong tries. Try again in {wait} s.")
        elif pinlock.check_pin(self.pin.text()):
            self.accept()
        else:
            self.pin.clear()
            self.error.setText("Wrong PIN.")

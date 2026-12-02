"""The app frame: navy backdrop, sidebar navigation and the top bar.

The sidebar replaces the old orb carousel. Sections appear in it through
MainWindow._register_section(); this module only draws and routes clicks.
"""
from __future__ import annotations

import sys

from PyQt6.QtCore import QPointF, QSize, QStringListModel, Qt, pyqtSignal
from PyQt6.QtGui import QAction, QColor, QIcon, QPainter, QPen, QRadialGradient
from PyQt6.QtWidgets import (
    QCompleter, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSizePolicy,
    QVBoxLayout, QWidget,
)

from .. import __version__
from . import icons, theme


class Backdrop(QWidget):
    """Static navy ground with a soft accent glow in the top-right corner.
    Painted only when needed (no animation timer, unlike the old Matrix rain)."""

    def paintEvent(self, event):
        pal = theme.current()
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(pal["window"]))
        w, h = self.width(), self.height()
        centre = QPointF(w * 0.72, -h * 0.12)
        radius = max(w, h) * 0.62
        grad = QRadialGradient(centre, radius)
        glow = QColor(pal["accent_to"])
        glow.setAlpha(46)
        grad.setColorAt(0.0, glow)
        glow.setAlpha(0)
        grad.setColorAt(1.0, glow)
        p.fillRect(self.rect(), grad)
        p.end()


class BrandMark(QWidget):
    """Small static reactor used as the Lotus logo."""

    def __init__(self, size: int = 34, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)

    def paintEvent(self, event):
        pal = theme.current()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = self.width()
        c = QPointF(s / 2, s / 2)
        pen = QPen(QColor(pal["accent_glow"]), 1.4)
        pen.setDashPattern([2.0, 3.0])
        p.setPen(pen)
        p.drawEllipse(c, s * 0.45, s * 0.45)
        p.setPen(QPen(QColor(pal["accent_to"]), 2))
        p.drawEllipse(c, s * 0.30, s * 0.30)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(pal["accent_glow"]))
        p.drawEllipse(c, s * 0.15, s * 0.15)
        p.end()


class Sidebar(QFrame):
    """Grouped navigation. Each section is a checkable button; 'actions'
    (Settings) are plain buttons that open something instead."""

    section_clicked = pyqtSignal(str)

    GROUPS = (("main", "MAIN"), ("support", "SUPPORT"))

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("sidebar")
        self.setFixedWidth(240)
        self._buttons: dict[str, QPushButton] = {}
        self._icon_names: dict[str, str] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 20, 14, 16)
        root.setSpacing(16)

        brand = QHBoxLayout()
        brand.setContentsMargins(8, 0, 0, 4)
        brand.setSpacing(10)
        self.brand_mark = BrandMark(34)
        brand.addWidget(self.brand_mark)
        names = QVBoxLayout()
        names.setSpacing(0)
        title = QLabel("LOTUS")
        title.setObjectName("brandTitle")
        sub = QLabel("Cybersecurity AI")
        sub.setObjectName("brandSub")
        names.addWidget(title)
        names.addWidget(sub)
        brand.addLayout(names)
        brand.addStretch(1)
        root.addLayout(brand)

        self._group_layouts: dict[str, QVBoxLayout] = {}
        for key, label in self.GROUPS:
            box = QVBoxLayout()
            box.setSpacing(3)
            heading = QLabel(label)
            heading.setObjectName("navGroup")
            heading.setContentsMargins(10, 0, 0, 4)
            box.addWidget(heading)
            root.addLayout(box)
            self._group_layouts[key] = box

        root.addStretch(1)

        # Footer card: Lotus-Lab state, version and the update check.
        self.lab_card = QFrame()
        self.lab_card.setObjectName("labCard")
        card = QVBoxLayout(self.lab_card)
        card.setContentsMargins(12, 10, 12, 10)
        card.setSpacing(4)
        lab_title = QLabel("Lotus-Lab")
        lab_title.setObjectName("subtitle")
        self.lab_state = QLabel("Checking…")
        self.lab_state.setObjectName("labState")
        self.version_label = QLabel(f"v{__version__}")
        self.version_label.setObjectName("version")
        self.update_button = QPushButton("Check for updates")
        self.update_button.setObjectName("linkButton")
        self.update_button.setCursor(Qt.CursorShape.PointingHandCursor)
        card.addWidget(lab_title)
        card.addWidget(self.lab_state)
        card.addWidget(self.version_label)
        card.addWidget(self.update_button)
        root.addWidget(self.lab_card)

    def _make_button(self, key: str, title: str, icon_name: str, checkable: bool) -> QPushButton:
        button = QPushButton(title.replace("&", "&&"))  # '&' would become a shortcut marker
        button.setObjectName("navItem")
        button.setCheckable(checkable)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._buttons[key] = button
        self._icon_names[key] = icon_name
        self._paint_icon(key)
        return button

    def add_section(self, key: str, title: str, group: str = "main", icon_name: str = "") -> QPushButton:
        button = self._make_button(key, title, icon_name or key, checkable=True)
        button.clicked.connect(lambda _checked=False, k=key: self.section_clicked.emit(k))
        self._group_layouts.get(group, self._group_layouts["main"]).addWidget(button)
        return button

    def add_action(self, key: str, title: str, callback, group: str = "support", icon_name: str = "") -> QPushButton:
        button = self._make_button(key, title, icon_name or key, checkable=False)
        button.clicked.connect(lambda _checked=False: callback())
        self._group_layouts.get(group, self._group_layouts["support"]).addWidget(button)
        return button

    def set_active(self, key: str | None):
        for k, button in self._buttons.items():
            if button.isCheckable():
                button.setChecked(k == key)

    def set_lab_state(self, text: str, ok: bool):
        pal = theme.current()
        colour = pal["success"] if ok else pal["warning"]
        self.lab_state.setText(f"<span style='color:{colour}'>●</span>&nbsp; {text}")

    def _paint_icon(self, key: str):
        pal = theme.current()
        self._buttons[key].setIcon(icons.nav_icon(self._icon_names[key], pal["muted"], pal["on_accent"]))

    def apply_theme(self):
        for key in self._buttons:
            self._paint_icon(key)
        self.brand_mark.update()


class TopBar(QFrame):
    """Drag handle for the frameless window plus the clock and window buttons."""

    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.setObjectName("topbar")
        self.setFixedHeight(56)
        self._win = window
        self._drag_offset = None
        self.row = QHBoxLayout(self)
        self.row.setContentsMargins(24, 0, 14, 0)
        self.row.setSpacing(10)

    def add_window_buttons(self):
        for text, tip, fn in (
            ("—", "Minimize", self._win.showMinimized),
            ("⛶", "Full screen", self._win._toggle_fullscreen),
            ("×", "Close", self._win.close),
        ):
            b = QPushButton(text)
            b.setObjectName("windowButton")
            b.setToolTip(tip)
            b.setAccessibleName(tip)
            b.clicked.connect(lambda _c=False, f=fn: f())
            self.row.addWidget(b)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self._win.frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            if not self._win.isMaximized() and not self._win.isFullScreen():
                self._win.move(event.globalPosition().toPoint() - self._drag_offset)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_offset = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        if self._win.isMaximized():
            self._win.showNormal()
        else:
            self._win.showMaximized()
        super().mouseDoubleClickEvent(event)


class CommandBar(QLineEdit):
    """Top-bar search: type a section name to jump there, or anything else to
    ask Lotus. Emits submitted(text, section_key) — key is "" for a question."""

    submitted = pyqtSignal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("commandBar")
        shortcut = "⌘K" if sys.platform == "darwin" else "Ctrl+K"
        self.setPlaceholderText(f"Search sections or ask Lotus   {shortcut}")
        self.setAccessibleName("Search sections or ask Lotus")
        self._sections: dict[str, str] = {}
        self._icon_action = QAction(self)
        self.addAction(self._icon_action, QLineEdit.ActionPosition.LeadingPosition)
        self._model = QStringListModel(self)
        completer = QCompleter(self._model, self)
        completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        completer.setFilterMode(Qt.MatchFlag.MatchContains)
        completer.activated.connect(self._on_completion)
        self.setCompleter(completer)
        self.returnPressed.connect(self._submit)
        self.apply_theme()

    def set_sections(self, pairs: list[tuple[str, str]]):
        self._sections = {title.lower(): key for title, key in pairs}
        self._model.setStringList([title for title, _ in pairs])

    def focus_bar(self):
        self.setFocus(Qt.FocusReason.ShortcutFocusReason)
        self.selectAll()

    def _on_completion(self, text: str):
        key = self._sections.get(text.lower())
        if key:
            self.clear()
            self.submitted.emit(text, key)

    def _submit(self):
        popup = self.completer().popup()
        if popup is not None and popup.isVisible():
            return  # the completer's activated signal handles it
        text = self.text().strip()
        if not text:
            return
        self.clear()
        self.submitted.emit(text, self._sections.get(text.lower(), ""))

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.clear()
            self.clearFocus()
            return
        super().keyPressEvent(event)

    def apply_theme(self):
        self._icon_action.setIcon(QIcon(icons.pixmap("search", theme.current()["muted"], 16)))


class AlertBell(QPushButton):
    """Bell button with a count badge for open alerts."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("bellButton")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setIconSize(QSize(18, 18))
        self.badge = QLabel(self)
        self.badge.setObjectName("badge")
        self.badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.badge.hide()
        self.set_count(0)
        self.apply_theme()

    def set_count(self, n: int):
        self._count = n
        self.setToolTip(f"{n} open alert{'s' if n != 1 else ''}" if n else "No open alerts")
        self.setAccessibleName(self.toolTip())
        self.badge.setVisible(n > 0)
        if n:
            self.badge.setText(str(n) if n < 100 else "99+")
            self.badge.adjustSize()
            self.badge.setFixedHeight(16)
            self.badge.move(self.width() - self.badge.width() - 1, 1)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.set_count(self._count)

    def apply_theme(self):
        self.setIcon(QIcon(icons.pixmap("alerts", theme.current()["text_soft"], 18)))


def page_header(title: str, subtitle: str = "") -> QWidget:
    box = QWidget()
    layout = QVBoxLayout(box)
    layout.setContentsMargins(0, 0, 0, 6)
    layout.setSpacing(4)
    t = QLabel(title)
    t.setObjectName("pageTitle")
    layout.addWidget(t)
    if subtitle:
        s = QLabel(subtitle)
        s.setObjectName("pageSubtitle")
        s.setWordWrap(True)
        layout.addWidget(s)
    return box

"""Shared base for section pages.

A page is a QWidget with a key, title, sidebar group and icon. It builds its
own controls in build() and reaches the window only through `self.win`:
run_bg() for slow work (network, DB, scanner) so the UI thread never blocks,
show_error(), and refresh_logs()/refresh_memories() to update the Logs page.
"""
from __future__ import annotations

from PyQt6.QtWidgets import QHeaderView, QTableWidget, QVBoxLayout, QWidget

from ..shell import page_header


class Page(QWidget):
    key = ""
    title = ""
    subtitle = ""
    group = "main"      # "main" or "support" in the sidebar
    icon = ""           # name in ui/icons.py PATHS (defaults to key)

    def __init__(self, win):
        super().__init__()
        self.win = win
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(14)
        outer.addWidget(page_header(self.title, self.subtitle))
        self.body = QVBoxLayout()
        self.body.setContentsMargins(0, 0, 0, 0)
        self.body.setSpacing(10)
        outer.addLayout(self.body, 1)
        self.build()

    def build(self):
        """Create the page's widgets inside self.body."""

    def on_show(self):
        """Called each time the section is opened."""

    def apply_theme(self):
        """Re-render anything that bakes theme colours into HTML."""


def make_table(columns: list[str]) -> QTableWidget:
    table = QTableWidget(0, len(columns))
    table.setHorizontalHeaderLabels(columns)
    table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    table.setAlternatingRowColors(True)
    table.setShowGrid(False)
    table.verticalHeader().setVisible(False)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    return table


def launch_gate(page: QVBoxLayout, desc: str):
    """'Available at launch' card for Pro features in packaged beta builds."""
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QFrame, QLabel

    card = QFrame()
    card.setObjectName("card")
    layout = QVBoxLayout(card)
    layout.setContentsMargins(32, 32, 32, 32)
    layout.setSpacing(10)
    badge = QLabel("AVAILABLE AT LAUNCH")
    badge.setObjectName("section")
    badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
    body = QLabel(desc)
    body.setObjectName("subtitle")
    body.setAlignment(Qt.AlignmentFlag.AlignCenter)
    body.setWordWrap(True)
    layout.addWidget(badge)
    layout.addWidget(body)
    page.addStretch(1)
    page.addWidget(card)
    page.addStretch(2)


def clear_layout(layout):
    """Remove and delete every widget (and nested layout) in a layout."""
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.setParent(None)
            widget.deleteLater()
        elif item.layout() is not None:
            clear_layout(item.layout())

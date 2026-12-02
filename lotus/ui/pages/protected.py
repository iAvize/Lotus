"""Protected files: what the scanner moved into quarantine, where each file
came from and why. Read-only: Lotus never deletes or restores from here."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QTableWidgetItem

from ... import config, insights
from .base import Page, make_table

_REVEAL = "Show in Finder" if sys.platform == "darwin" else "Show in Explorer" if sys.platform == "win32" else "Show in folder"


class ProtectedPage(Page):
    key = "protected"
    title = "Protected files"
    subtitle = ("Files the scanner moved into quarantine. They can't run from there, and nothing "
                "is ever deleted. Ask Lotus if you're unsure about one.")
    icon = "protected"

    def build(self):
        self._items: list[dict] = []
        bar = QHBoxLayout()
        self.count_label = QLabel("")
        self.count_label.setObjectName("status")
        bar.addWidget(self.count_label)
        bar.addStretch(1)
        self.reveal_button = QPushButton(_REVEAL)
        self.reveal_button.clicked.connect(self._reveal)
        self.ask_button = QPushButton("Ask Lotus about it")
        self.ask_button.setObjectName("primary")
        self.ask_button.clicked.connect(self._ask)
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.refresh)
        for b in (refresh, self.reveal_button, self.ask_button):
            bar.addWidget(b)
        self.body.addLayout(bar)

        self.table = make_table(["File", "Came from", "Why", "Quarantined"])
        self.table.itemSelectionChanged.connect(self._sync_buttons)
        self.table.itemDoubleClicked.connect(lambda _i: self._reveal())
        self.body.addWidget(self.table, 1)
        self.empty = QLabel("Nothing in quarantine. When a scan finds a threat, the file is moved here instead of being deleted.")
        self.empty.setObjectName("emptyState")
        self.empty.setWordWrap(True)
        self.body.addWidget(self.empty)
        self._sync_buttons()

    def on_show(self):
        self.refresh()

    def refresh(self):
        self.win._run_bg(insights.quarantine_items, on_ok=self.render)

    def render(self, items: list[dict]):
        self._items = items
        self.table.setRowCount(len(items))
        for row, item in enumerate(items):
            reasons = "; ".join(item["reasons"]) or "Flagged by the scanner"
            cells = (item["name"], insights.short_path(item["original"]), reasons,
                     f"{item['when'].strftime('%b %d, %Y %H:%M')}  ({insights.ago(item['when'])})")
            for col, text in enumerate(cells):
                cell = QTableWidgetItem(text)
                cell.setToolTip(text)
                self.table.setItem(row, col, cell)
        n = len(items)
        self.count_label.setText(f"{n} file{'s' if n != 1 else ''} in quarantine" if n else "Quarantine is empty")
        self.table.setVisible(bool(n))
        self.empty.setVisible(not n)
        self._sync_buttons()

    def _selected(self) -> dict | None:
        rows = self.table.selectionModel().selectedRows() if self.table.selectionModel() else []
        return self._items[rows[0].row()] if rows and rows[0].row() < len(self._items) else None

    def _sync_buttons(self):
        has = self._selected() is not None
        self.ask_button.setEnabled(has)
        self.reveal_button.setEnabled(has or Path(config.QUARANTINE_DIR).exists())

    def _reveal(self):
        """Open the file manager at the quarantined file (or the folder)."""
        item = self._selected()
        target = Path(item["path"]) if item else Path(config.QUARANTINE_DIR)
        if not target.exists():
            return
        if sys.platform == "darwin":
            cmd = ["open", "-R", str(target)] if target.is_file() else ["open", str(target)]
        elif sys.platform == "win32":
            cmd = ["explorer", f"/select,{target}"] if target.is_file() else ["explorer", str(target)]
        else:
            cmd = ["xdg-open", str(target.parent if target.is_file() else target)]
        subprocess.Popen(cmd)

    def _ask(self):
        item = self._selected()
        if not item:
            return
        reasons = "; ".join(item["reasons"]) or "no reason recorded"
        question = (f"Lotus quarantined a file named \"{item['name']}\" that came from "
                    f"{insights.short_path(item['original'])}. The scanner flagged it for: {reasons}. "
                    "What is this likely to be, is it dangerous, and what should I do next?")
        self.win.ask_lotus(question, send=False)

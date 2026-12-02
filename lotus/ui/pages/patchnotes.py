"""Patch notes: the full release history from changelog.RELEASES."""
from __future__ import annotations

import html
from datetime import datetime

from PyQt6.QtWidgets import QTextBrowser

from ... import changelog
from .. import theme
from .base import Page


def _nice_date(value: str) -> str:
    try:
        d = datetime.fromisoformat(value)
        return f"{d.strftime('%b')} {d.day}, {d.year}"
    except Exception:
        return value


class PatchNotesPage(Page):
    key = "patchnotes"
    title = "Patch notes"
    subtitle = "Everything that changed, newest first."
    group = "support"
    icon = "patchnotes"

    def build(self):
        self.view = QTextBrowser()
        self.body.addWidget(self.view, 1)
        self.render()

    def render(self):
        pal = theme.current()
        parts = []
        for r in changelog.RELEASES:
            items = "".join(f"<li>{html.escape(n)}</li>" for n in r["notes"])
            parts.append(
                f"<div style='margin-bottom:12px;'><b>v{html.escape(r['version'])}</b>"
                f" <span style='color:{pal['accent_glow']}'>· {html.escape(_nice_date(r['date']))}</span>"
                f"<ul>{items}</ul></div>")
        self.view.setHtml("".join(parts))

    def apply_theme(self):
        self.render()

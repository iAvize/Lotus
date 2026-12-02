"""Personality: archetypes, trait sliders, style note, analyze/reset and the
drift history. Applies to conversation only, never to security output."""
from __future__ import annotations

import html

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QComboBox, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QSlider,
    QTextBrowser,
)

from ... import personality
from .base import Page


class PersonalityPage(Page):
    key = "personality"
    title = "Personality"
    subtitle = ("Lotus adapts how it talks to you over time. See what it learned, tune it, "
                "or reset it. Security outputs (scans, alerts) always stay literal and professional.")
    group = "support"
    icon = "personality"

    def build(self):
        arch_row = QHBoxLayout()
        arch_row.addWidget(QLabel("Starting style (optional):"))
        self._arch_combo = QComboBox()
        self._arch_combo.addItem("Custom / learned", "")
        for name in personality.ARCHETYPES:
            self._arch_combo.addItem(name.title(), name)
        arch_row.addWidget(self._arch_combo, 1)
        arch_btn = QPushButton("Apply")
        arch_btn.clicked.connect(self._apply_archetype)
        arch_row.addWidget(arch_btn)
        self.body.addLayout(arch_row)

        self._trait_sliders: dict[str, QSlider] = {}
        prof = personality.get()
        for t in personality.TRAITS:
            row = QHBoxLayout()
            label = QLabel(t.replace("_", " ").title())
            label.setFixedWidth(150)
            row.addWidget(label)
            s = QSlider(Qt.Orientation.Horizontal)
            s.setRange(0, 100)
            s.setValue(int(prof["traits"].get(t, 0.5) * 100))
            s.valueChanged.connect(lambda v, n=t: personality.set_trait(n, v / 100.0))
            row.addWidget(s, 1)
            self._trait_sliders[t] = s
            self.body.addLayout(row)

        self.body.addWidget(QLabel("How should Lotus treat you?"))
        style_row = QHBoxLayout()
        self.style_note_input = QLineEdit()
        self.style_note_input.setPlaceholderText("e.g. keep it brief, no fluff, I like examples")
        style_row.addWidget(self.style_note_input, 1)
        note_btn = QPushButton("Save")
        note_btn.clicked.connect(self._save_style_note)
        style_row.addWidget(note_btn)
        analyze_btn = QPushButton("Analyze my style")
        analyze_btn.clicked.connect(self._analyze_style)
        style_row.addWidget(analyze_btn)
        self.body.addLayout(style_row)

        hist_lbl = QLabel("WHAT LOTUS HAS LEARNED")
        hist_lbl.setObjectName("section")
        self.body.addWidget(hist_lbl)
        self.personality_hist = QTextBrowser()
        self.body.addWidget(self.personality_hist, 1)

        reset = QPushButton("Reset to neutral")
        reset.setObjectName("dangerButton")
        reset.clicked.connect(self._reset_personality)
        self.body.addWidget(reset, 0, Qt.AlignmentFlag.AlignRight)
        self.refresh()

    def on_show(self):
        self.refresh()

    def _apply_archetype(self):
        name = self._arch_combo.currentData()
        if name and personality.apply_archetype(name):
            self.refresh()

    def _save_style_note(self):
        if personality.analyze_style(self.style_note_input.text()):
            self.style_note_input.clear()
            self.refresh()

    def _analyze_style(self):
        self.win._run_bg(lambda: personality.synthesize(), on_ok=lambda ok: self.refresh())

    def _reset_personality(self):
        if QMessageBox.question(self, "Reset personality",
                                "Reset Lotus's learned personality to neutral defaults?") \
                == QMessageBox.StandardButton.Yes:
            personality.reset()
            self.refresh()

    def refresh(self):
        prof = personality.get()
        for t, s in self._trait_sliders.items():
            s.blockSignals(True)
            s.setValue(int(prof["traits"].get(t, 0.5) * 100))
            s.blockSignals(False)
        parts = []
        if prof["notes"]:
            parts.append(f"<b>Style notes:</b> {html.escape(prof['notes'])}")
        for h in personality.history(10):
            changes = ", ".join(f"{k.replace('_', ' ')} {v:+.2f}" for k, v in h["deltas"].items()) or "—"
            parts.append(
                f"<div style='margin:4px 0;'><b>{html.escape(h['created'][:19])}</b> — "
                f"{html.escape(changes)}<br><i>{html.escape(h['reason'])}</i></div>")
        self.personality_hist.setHtml(
            "".join(parts) or "<i>Nothing learned yet — keep chatting.</i>")

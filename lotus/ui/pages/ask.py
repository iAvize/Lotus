"""Ask Lotus: the text chat.

Behaviour kept from the old window: Enter sends, Shift+Enter adds a line,
the box grows to 170 px, answers stream in, the input is locked while
waiting, remember:/forget are handled in ai.ask_stream(), and questions
about this computer are answered locally from read-only system info.
"""
from __future__ import annotations

import html
import queue
import re

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QTextCursor
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QTextBrowser, QTextEdit

from ... import ai, db, platform_info
from .. import theme
from .base import Page


class ChatInput(QTextEdit):
    """Multi-line ask box that grows with what you type: Enter sends,
    Shift+Enter inserts a newline, tall messages get a scrollbar."""
    submitted = pyqtSignal()
    _MIN_H, _MAX_H = 46, 170

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptRichText(False)
        self.setPlaceholderText("Ask a question…  (Enter to send, Shift+Enter for a new line)")
        self.textChanged.connect(self._fit_to_content)
        self._fit_to_content()

    def _fit_to_content(self):
        doc_h = self.document().size().height()
        self.setFixedHeight(int(max(self._MIN_H, min(doc_h + 22, self._MAX_H))))

    def keyPressEvent(self, event):
        if (event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
                and not event.modifiers() & Qt.KeyboardModifier.ShiftModifier):
            self.submitted.emit()
            return
        super().keyPressEvent(event)


class AskPage(Page):
    key = "ask"
    title = "Ask Lotus"
    subtitle = "SOC analysis, AppSec, DevSecOps and secure-coding help."
    icon = "ask"

    def build(self):
        self._chunks: queue.Queue | None = None
        self._answer_text = ""
        self._answer_start = -1

        self.chat_view = QTextBrowser()
        self.chat_view.setObjectName("chat")
        self.chat_view.setOpenExternalLinks(True)
        self.chat_view.setMinimumHeight(240)
        self.body.addWidget(self.chat_view, 1)

        self.thinking_label = QLabel("Lotus is thinking…")
        self.thinking_label.setObjectName("thinking")
        self.thinking_label.hide()
        self.body.addWidget(self.thinking_label)

        row = QHBoxLayout()
        row.setSpacing(10)
        self.ask_input = ChatInput()
        self.ask_input.submitted.connect(self.send_question)
        self.send_button = QPushButton("Send")
        self.send_button.setObjectName("sendButton")
        self.send_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.send_button.clicked.connect(self.send_question)
        row.addWidget(self.ask_input, 1)
        row.addWidget(self.send_button, 0, Qt.AlignmentFlag.AlignBottom)
        self.body.addLayout(row)

        tip = QLabel("Tip: “remember: …” saves a fact, “forget …” removes it. "
                     "Questions about this computer are answered from read-only system info.")
        tip.setObjectName("subtitle")
        tip.setWordWrap(True)
        self.body.addWidget(tip)

        self._stream_timer = QTimer(self)
        self._stream_timer.setInterval(60)
        self._stream_timer.timeout.connect(self._drain_chunks)

    def on_show(self):
        self.ask_input.setFocus()

    # ── Rendering ───────────────────────────────────────────────────────────
    @staticmethod
    def _escape(text: str) -> str:
        return html.escape(text).replace("\n", "<br>")

    def _bubble_html(self, who: str, text: str) -> str:
        pal = theme.current()
        body = self._escape(text)
        if who == "You":
            return (
                "<table width='100%' cellspacing='0' cellpadding='12'><tr>"
                "<td width='22%'></td>"
                f"<td bgcolor='{pal['accent_to']}' style='color:{pal['on_accent']}'>{body}</td>"
                "</tr></table>")
        return (
            f"<p style='margin:6px 0 4px 0; color:{pal['accent_glow']}; font-weight:600'>"
            f"{html.escape(who)}</p>"
            "<table width='100%' cellspacing='0' cellpadding='12'><tr>"
            f"<td bgcolor='{pal['surface_hi']}' style='color:{pal['text']}'>{body}</td>"
            "<td width='14%'></td>"
            "</tr></table>")

    def _insert_at_end(self, html_text: str) -> int:
        """Append a new block of HTML; return the position it starts at."""
        cursor = QTextCursor(self.chat_view.document())
        cursor.movePosition(QTextCursor.MoveOperation.End)
        if not self.chat_view.document().isEmpty():
            cursor.insertBlock()
        start = cursor.position()
        cursor.insertHtml(html_text)
        self._scroll_to_end()
        return start

    def _replace_from(self, start: int, html_text: str):
        cursor = QTextCursor(self.chat_view.document())
        cursor.setPosition(start)
        cursor.movePosition(QTextCursor.MoveOperation.End, QTextCursor.MoveMode.KeepAnchor)
        cursor.removeSelectedText()
        cursor.insertHtml(html_text)
        self._scroll_to_end()

    def _scroll_to_end(self):
        bar = self.chat_view.verticalScrollBar()
        bar.setValue(bar.maximum())

    def append_chat(self, who: str, text: str):
        self._insert_at_end(self._bubble_html(who, text))

    # ── Sending ─────────────────────────────────────────────────────────────
    def send_question(self):
        text = self.ask_input.toPlainText().strip()
        if not text:
            return
        self.ask_input.clear()
        self._set_busy(True)
        self.append_chat("You", text)

        if self.looks_like_os_question(text):
            self._answer_os_question(text, allowed=True)
            return

        self.thinking_label.setText("Lotus is thinking…")
        self.thinking_label.show()
        self._chunks = queue.Queue()
        self._answer_text = ""
        self._answer_start = -1
        self._stream_timer.start()
        chunks = self._chunks
        self.win._run_bg(
            lambda: ai.ask_stream(text, chunks.put),
            on_ok=self._on_answer,
            on_err=self._on_answer_error,
        )

    def _set_busy(self, busy: bool):
        self.ask_input.setEnabled(not busy)
        self.send_button.setEnabled(not busy)
        if not busy:
            self.ask_input.setFocus()

    def _drain_chunks(self):
        if self._chunks is None:
            return
        got = False
        while True:
            try:
                self._answer_text += self._chunks.get_nowait()
                got = True
            except queue.Empty:
                break
        if not got:
            return
        html_text = self._bubble_html("Lotus", self._answer_text)
        if self._answer_start < 0:
            self._answer_start = self._insert_at_end(html_text)
            self.thinking_label.setText("Lotus is typing…")
        else:
            self._replace_from(self._answer_start, html_text)

    def _finish_stream(self):
        self._drain_chunks()
        self._stream_timer.stop()
        self._chunks = None
        self.thinking_label.hide()

    def _on_answer(self, answer: str):
        self._finish_stream()
        if self._answer_start < 0:
            self.append_chat("Lotus", answer)
        self._answer_start = -1
        self._set_busy(False)
        self.win.refresh_logs()
        self.win.refresh_memories()

    def _on_answer_error(self, exc: Exception):
        self._finish_stream()
        self._answer_start = -1
        self.append_chat("Lotus", f"I hit an error: {exc}")
        self._set_busy(False)
        self.win.refresh_logs()

    # ── Questions about this computer (read-only) ───────────────────────────
    @staticmethod
    def looks_like_os_question(text: str) -> bool:
        lower = text.lower()
        patterns = [
            r"\bmy (os|operating system|computer|pc|laptop|system|hardware)\b",
            r"\b(this|the) (pc|computer|laptop|machine|system)\b",
            r"\b(system info|system information|hardware info|os version|windows version|macos|mac version|os x)\b",
            r"\b(cpu|gpu|ram|disk space|storage|system memory|memory usage)\b",
        ]
        return any(re.search(pattern, lower) for pattern in patterns)

    def _answer_os_question(self, original: str, allowed: bool):
        if not allowed:
            answer = "Understood — I will not check system details for that question."
        else:
            try:
                info = platform_info.collect()
                answer = "Here is the read-only system information:\n\n" + info
            except Exception as exc:
                answer = f"I could not collect system information: {exc}"
        db.add_message("assistant", answer)
        db.remember_request(original, answer, model="local-system-info")
        db.log("info", "system", "OS info collected")
        self.append_chat("Lotus", answer)
        self._set_busy(False)
        self.win.refresh_logs()

"""Headless smoke test for the desktop UI: every section builds, registers in
the sidebar, opens, and survives a theme switch; streamed chat renders."""
import os
import queue

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

EXPECTED_SECTIONS = ["ask", "scan", "logs", "devbox", "audit", "privacy",
                     "personality", "patchnotes", "report"]


@pytest.fixture()
def window(tmp_path, monkeypatch):
    monkeypatch.setenv("LOTUS_DB_DIR", str(tmp_path))
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from lotus.ui import main_window as mw
    monkeypatch.setattr(mw.MainWindow, "_check_update", lambda self: None)
    monkeypatch.setattr(mw.MainWindow, "refresh_devbox", lambda self: None)
    win = mw.MainWindow()
    yield win, app
    win.close()


def test_sections_registered_and_open(window):
    win, app = window
    assert list(win._section_pages) == EXPECTED_SECTIONS
    for key in EXPECTED_SECTIONS:
        win._show_section(key)
        app.processEvents()
        assert win.section_stack.currentWidget() is win.page(key)
        assert win.sidebar._buttons[key].isChecked()
    assert "settings" in win.sidebar._buttons  # opens the dialog, not a page


def test_theme_switch_all_palettes(window):
    win, app = window
    from lotus.ui import theme
    for name in theme.THEME_NAMES:
        win.apply_theme(name)
        app.processEvents()
        assert theme.current_name() == name
    win.apply_theme(theme.DEFAULT_THEME)


def test_streamed_chat_renders(window):
    win, app = window
    ask = win.page("ask")
    ask.append_chat("You", "hello <b>world</b>")
    ask._chunks = queue.Queue()
    ask._answer_text, ask._answer_start = "", -1
    for piece in ("Don't ", "open ", "it."):
        ask._chunks.put(piece)
        ask._drain_chunks()
    ask._on_answer("Don't open it.")
    text = ask.chat_view.toPlainText()
    assert "hello <b>world</b>" in text          # user text is escaped, not rendered
    assert text.count("Don't open it.") == 1     # streamed answer not duplicated
    assert ask.ask_input.isEnabled()


def test_os_question_reenables_input(window, monkeypatch):
    win, app = window
    from lotus import platform_info
    monkeypatch.setattr(platform_info, "collect", lambda: "OS: test")
    ask = win.page("ask")
    ask.ask_input.setPlainText("what is my os version")
    ask.send_question()
    assert "OS: test" in ask.chat_view.toPlainText()
    assert ask.ask_input.isEnabled()

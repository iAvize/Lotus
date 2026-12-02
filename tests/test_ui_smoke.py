"""Headless smoke test for the desktop UI: every section builds, registers in
the sidebar, opens, and survives a theme switch; streamed chat renders."""
import os
import queue

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

EXPECTED_SECTIONS = ["dashboard", "ask", "scan", "protected", "alerts", "logs", "devbox",
                     "audit", "privacy", "personality", "account", "patchnotes", "report"]


@pytest.fixture()
def window(tmp_path, monkeypatch):
    monkeypatch.setenv("LOTUS_DB_DIR", str(tmp_path))
    from lotus import config, pinlock
    monkeypatch.setattr(config, "QUARANTINE_DIR", tmp_path / "quarantine")
    monkeypatch.setattr(pinlock, "PIN_FILE", tmp_path / "pin.json")
    from lotus import account
    monkeypatch.setattr(account, "ACCOUNT_FILE", tmp_path / "account.json")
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


def _drain(win, app, rounds=60):
    import time
    for _ in range(rounds):
        app.processEvents()
        win._poll_jobs()
        if not win._jobs:
            return
        time.sleep(0.02)


def test_dashboard_empty_state_has_no_fake_numbers(window):
    win, app = window
    assert win.section_stack.currentWidget() is win.page("dashboard")
    win.refresh_insights()
    _drain(win, app)
    dash = win.page("dashboard")
    assert dash.tile_files.value.text() == "0"
    assert dash.tile_quarantine.value.text() == "0"
    assert dash.chart_empty.isVisibleTo(dash) and not dash.chart.isVisibleTo(dash)
    assert win.alert_bell.badge.isHidden()


def test_command_bar_routes(window):
    win, app = window
    win._on_command("Alerts", "alerts")
    assert win.section_stack.currentWidget() is win.page("alerts")
    win.command_bar.setText("protected files")
    seen = []
    win.command_bar.submitted.connect(lambda t, k: seen.append(k))
    win.command_bar._submit()
    assert seen == ["protected"]
    win.ask_lotus("is this file safe?", send=False)
    assert win.section_stack.currentWidget() is win.page("ask")
    assert win.page("ask").ask_input.toPlainText() == "is this file safe?"


def test_pin_lock_and_unlock(window, monkeypatch):
    win, app = window
    from lotus import pinlock
    assert not win.lock_button.isVisibleTo(win)
    win.lock()                       # no PIN set: nothing happens
    assert not win.is_locked()
    code = pinlock.set_pin("2580")
    win.refresh_lock_ui()
    assert win.lock_button.isVisibleTo(win)
    win.lock()
    assert win.is_locked() and win.root_stack.currentWidget() is win.lock_screen
    screen = win.lock_screen
    screen.pin.setText("1111")
    screen._try_pin()
    assert win.is_locked() and "Wrong PIN" in screen.error.text()
    screen.pin.setText("2580")
    screen._try_pin()
    assert not win.is_locked() and win.root_stack.currentWidget() is win.canvas

    # idle lock
    monkeypatch.setattr(pinlock, "idle_minutes", lambda: 1)
    win._last_input -= 61
    win._check_idle()
    assert win.is_locked()

    # forgotten PIN: the recovery code clears it
    monkeypatch.setattr(win, "set_pin_dialog", lambda: False)
    from PyQt6.QtWidgets import QMessageBox
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.No)
    screen._mode(1)
    screen.code.setText(code.lower())
    screen._try_code()
    assert not win.is_locked() and not pinlock.is_enabled()


def test_onboarding_flow(window, monkeypatch):
    win, app = window
    from lotus import config, db, pinlock, startup
    from lotus.ui import onboarding
    saved = {}
    monkeypatch.setattr(config, "save_gemini_key", lambda k: saved.setdefault("key", k))
    monkeypatch.setattr(config, "is_configured", lambda: "key" in saved)
    monkeypatch.setattr(startup, "set_enabled", lambda on: pytest.fail("start-at-login must stay opt-in"))
    assert onboarding.needed()
    dlg = onboarding.OnboardingDialog(win)
    dlg._next()                                   # welcome -> key
    dlg.key_edit.setText("AIza-test-key-0123456789")
    dlg._next()                                   # key -> protection
    assert saved["key"].startswith("AIza")
    dlg.scan_choice.setCurrentIndex(1)            # every 30 minutes
    dlg._next()                                   # protection -> PIN
    assert db.get_setting("scan_interval_min") == "30"
    dlg.pin_setup.first.setText("1111")
    dlg.pin_setup.second.setText("1111")
    dlg._next()
    assert not pinlock.is_enabled()               # too easy, refused
    dlg.pin_setup.first.setText("4826")
    dlg.pin_setup.second.setText("4826")
    dlg._next()
    assert pinlock.is_enabled() and not dlg.next_button.isEnabled()
    dlg.reject()                                  # can't close before the code is saved
    assert db.get_setting(onboarding.DONE_KEY) != "1"
    dlg.pin_setup.recovery.saved.setChecked(True)
    assert dlg.next_button.isEnabled()
    dlg._next()                                   # -> account (optional)
    assert dlg.pages.currentIndex() == 4 and dlg.next_button.text() == "Continue without account"
    dlg._next()                                   # -> ready
    assert dlg.pages.currentIndex() == 5 and "PIN lock on" in dlg.summary.text()
    assert "no account" in dlg.summary.text()
    dlg._next()
    assert db.get_setting(onboarding.DONE_KEY) == "1" and not onboarding.needed()

"""Main Lotus desktop window: the frame (sidebar, top bar, backdrop), the
background-job pump, theme switching, settings and the updater.

Each section lives in lotus/ui/pages/ and is added with _register_section();
registering is what puts a section in the sidebar.
"""
from __future__ import annotations

import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

from PyQt6.QtCore import QEvent, QSize, QStandardPaths, Qt, QTimer
from PyQt6.QtGui import QIcon, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QApplication, QDialog, QHBoxLayout, QMainWindow, QMessageBox, QProgressDialog,
    QPushButton, QStackedWidget, QVBoxLayout, QWidget,
)

from .. import account, changelog, cloudsync, config, db, insights, pinlock, updater
from . import icons, theme
from .lock import LockScreen, PinSetupDialog
from .clockbox import ClockBox
from .pages import (
    AccountPage, AlertsPage, AskPage, AuditPage, DashboardPage, DevboxPage, LogsPage, PatchNotesPage,
    PersonalityPage, PrivacyPage, ProtectedPage, ReportPage, ScanPage,
)
from .pages.base import Page
from .settings_dialog import SettingsDialog
from .shell import AlertBell, Backdrop, CommandBar, Sidebar, TopBar


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Lotus")
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self.resize(1360, 820)
        self.setMinimumSize(1120, 720)
        self.setStyleSheet(theme.stylesheet(config.get_setting("ui_theme") or theme.DEFAULT_THEME))
        icon_path = Path(__file__).resolve().parents[1] / "assets" / "lotus.ico"
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))
        self._ensure_desktop_shortcut()

        self._jobs: list[tuple[queue.Queue, object, object]] = []
        self._poll_timer = QTimer(self)
        self._poll_timer.timeout.connect(self._poll_jobs)
        self._poll_timer.start(100)

        self._update_info = None
        self._update_state = "checking"   # checking | current | available | error
        self._insights_busy = False
        self._insights_again = False
        self._locked = False
        self._patchnotes_pending = False
        self._last_input = time.monotonic()
        self._sync_busy = False
        self._pages: dict[str, Page] = {}
        self._section_pages: dict[str, int] = {}
        self._open_section: str | None = None

        self._build_ui()
        self.refresh_logs()
        self.refresh_memories()
        QTimer.singleShot(800, self._check_update)
        QTimer.singleShot(1200, self.refresh_devbox)

        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)
        self._idle_timer = QTimer(self)
        self._idle_timer.timeout.connect(self._check_idle)
        self._idle_timer.start(15_000)

        self._sync_timer = QTimer(self)
        self._sync_timer.timeout.connect(self.account_sync)
        self._sync_timer.start(15 * 60_000)
        QTimer.singleShot(3000, self.account_sync)

    def _ensure_desktop_shortcut(self):
        if sys.platform != "win32" or not getattr(sys, "frozen", False):
            return
        desktop = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DesktopLocation))
        link = desktop / "Lotus Beta.lnk"
        if link.exists():
            return
        exe = Path(sys.executable)
        base = config.BASE_DIR

        def psq(path: Path) -> str:
            return str(path).replace("'", "''")

        command = (
            "$ws = New-Object -ComObject WScript.Shell; "
            f"$s = $ws.CreateShortcut('{psq(link)}'); "
            f"$s.TargetPath = '{psq(exe)}'; "
            f"$s.WorkingDirectory = '{psq(base)}'; "
            f"$s.IconLocation = '{psq(exe)},0'; "
            "$s.Description = 'Lotus Cybersecurity AI'; "
            "$s.Save()"
        )
        result = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", command],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
            check=False,
        )
        if result.returncode == 0 and link.exists():
            db.log("info", "desktop", "created desktop shortcut")

    # ── Background jobs ─────────────────────────────────────────────────────
    def _run_bg(self, fn, on_ok=None, on_err=None):
        """Run fn() on a worker thread; on_ok/on_err run on the UI thread."""
        q: queue.Queue = queue.Queue(maxsize=1)
        self._jobs.append((q, on_ok, on_err))

        def worker():
            try:
                q.put((True, fn()))
            except Exception as exc:  # noqa: BLE001 - surfaced to UI
                q.put((False, exc))

        threading.Thread(target=worker, daemon=True).start()

    def _poll_jobs(self):
        remaining = []
        for q, on_ok, on_err in self._jobs:
            try:
                ok, value = q.get_nowait()
            except queue.Empty:
                remaining.append((q, on_ok, on_err))
                continue
            try:
                if ok:
                    if on_ok:
                        on_ok(value)
                elif on_err:
                    on_err(value)
                else:
                    self._show_error(value)
            except Exception as exc:  # noqa: BLE001
                self._show_error(exc)
        self._jobs = remaining

    def _show_error(self, exc: Exception):
        message = str(exc) or exc.__class__.__name__
        db.log("error", "ui", message)
        QMessageBox.critical(self, "Lotus error", message)

    # ── UI construction ─────────────────────────────────────────────────────
    def _build_ui(self):
        self.root_stack = QStackedWidget()
        self.setCentralWidget(self.root_stack)
        self.canvas = Backdrop()
        self.root_stack.addWidget(self.canvas)
        self.lock_screen = LockScreen()
        self.lock_screen.unlocked.connect(self._on_unlocked)
        self.lock_screen.recovered.connect(self._on_pin_recovered)
        self.root_stack.addWidget(self.lock_screen)
        root = QHBoxLayout(self.canvas)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.sidebar = Sidebar()
        self.sidebar.section_clicked.connect(self._show_section)
        self.update_button = self.sidebar.update_button
        self.update_button.clicked.connect(self._check_update_now)
        root.addWidget(self.sidebar)

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)
        self.header = TopBar(self)
        self.command_bar = CommandBar()
        self.command_bar.submitted.connect(self._on_command)
        self.header.row.addWidget(self.command_bar)
        self.header.row.addStretch(1)
        self.clock_box = ClockBox()
        self.header.row.addWidget(self.clock_box)
        self.lock_button = QPushButton()
        self.lock_button.setObjectName("lockButton")
        self.lock_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.lock_button.setIconSize(QSize(18, 18))
        self.lock_button.setToolTip("Lock Lotus")
        self.lock_button.setAccessibleName("Lock Lotus")
        self.lock_button.clicked.connect(self.lock)
        self.header.row.addWidget(self.lock_button)
        self.alert_bell = AlertBell()
        self.alert_bell.clicked.connect(lambda: self._show_section("alerts"))
        self.header.row.addWidget(self.alert_bell)
        self.header.add_window_buttons()
        focus = QShortcut(QKeySequence("Ctrl+K"), self)   # Cmd+K on macOS
        focus.activated.connect(lambda: self._locked or self.command_bar.focus_bar())
        lock_now = QShortcut(QKeySequence("Ctrl+L"), self)  # Cmd+L on macOS
        lock_now.activated.connect(self.lock)
        self.refresh_lock_ui()
        right.addWidget(self.header)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(28, 22, 28, 22)
        self.section_stack = QStackedWidget()
        content_layout.addWidget(self.section_stack)
        right.addWidget(content, 1)
        root.addLayout(right, 1)

        for page_cls in (DashboardPage, AskPage, ScanPage, ProtectedPage, AlertsPage, LogsPage,
                         DevboxPage, AuditPage, PrivacyPage, PersonalityPage, AccountPage):
            page = page_cls(self)
            self._register_section(page.key, page.title, page, page.group, page.icon)
        self.sidebar.add_action("settings", "Settings", self._open_settings)
        for page_cls in (PatchNotesPage, ReportPage):
            page = page_cls(self)
            self._register_section(page.key, page.title, page, page.group, page.icon)

        self.command_bar.set_sections(
            [(self._pages[k].title, k) for k in self._section_pages] + [("Settings", "settings")])
        self._show_section("dashboard")

    def _register_section(self, key: str, title: str, page: QWidget,
                          group: str = "main", icon_name: str = ""):
        """Add a section: its page goes in the stack and a button in the sidebar."""
        self._section_pages[key] = self.section_stack.addWidget(page)
        self._pages[key] = page
        self.sidebar.add_section(key, title, group, icon_name or key)

    def _show_section(self, key: str):
        if key not in self._section_pages:
            return
        self._open_section = key
        self.section_stack.setCurrentIndex(self._section_pages[key])
        self.sidebar.set_active(key)
        page = self._pages[key]
        if hasattr(page, "on_show"):
            page.on_show()

    def page(self, key: str):
        return self._pages.get(key)

    # ── PIN lock ────────────────────────────────────────────────────────────
    def is_locked(self) -> bool:
        return self._locked

    def lock(self):
        """Cover the window with the lock screen (only when a PIN is set)."""
        if self._locked or not pinlock.is_enabled():
            return
        for _ in range(6):  # close open dialogs so nothing shows over the lock
            dialog = QApplication.activeModalWidget()
            if not isinstance(dialog, QDialog):
                break
            dialog.reject()
            if dialog.isVisible():
                break
        self._locked = True
        self.lock_screen.reset()
        self.root_stack.setCurrentWidget(self.lock_screen)
        db.log("info", "pinlock", "locked")

    def _on_unlocked(self):
        self._locked = False
        self._last_input = time.monotonic()
        self.root_stack.setCurrentWidget(self.canvas)
        db.log("info", "pinlock", "unlocked")
        if self._patchnotes_pending:
            self._patchnotes_pending = False
            QTimer.singleShot(300, self._maybe_show_patchnotes)

    def _on_pin_recovered(self):
        self._on_unlocked()
        self.refresh_lock_ui()
        self.refresh_insights()
        answer = QMessageBox.question(
            self, "PIN turned off",
            "Your recovery code worked and the PIN is now off.\n\nSet a new PIN now?")
        if answer == QMessageBox.StandardButton.Yes:
            self.set_pin_dialog()

    def set_pin_dialog(self) -> bool:
        title = "Change PIN" if pinlock.is_enabled() else "Set a PIN"
        ok = PinSetupDialog(self, title).exec() == QDialog.DialogCode.Accepted
        self.refresh_lock_ui()
        self.refresh_insights()
        return ok

    def refresh_lock_ui(self):
        self.lock_button.setVisible(pinlock.is_enabled())
        self.lock_button.setIcon(QIcon(icons.pixmap("privacy", theme.current()["text_soft"], 18)))

    def eventFilter(self, obj, event):
        if event.type() in (QEvent.Type.KeyPress, QEvent.Type.MouseButtonPress,
                            QEvent.Type.MouseMove, QEvent.Type.Wheel):
            self._last_input = time.monotonic()
        return False

    def _check_idle(self):
        if self._locked or not pinlock.is_enabled():
            return
        minutes = pinlock.idle_minutes()
        if minutes > 0 and time.monotonic() - self._last_input >= minutes * 60:
            self.lock()

    def open_action(self, action: str):
        """Route a dashboard/alert action: a section key, 'settings',
        'update' or 'pin'."""
        if action == "pin":
            self.set_pin_dialog()
        elif action == "settings":
            self._open_settings()
        elif action == "update":
            self._check_update_now()
        else:
            self._show_section(action)

    def ask_lotus(self, text: str, send: bool = True):
        """Open Ask Lotus with text in the input (and send it if asked)."""
        ask = self._pages.get("ask")
        if not ask:
            return
        self._show_section("ask")
        ask.ask_input.setPlainText(text)
        ask.ask_input.setFocus()
        if send and ask.send_button.isEnabled():
            ask.send_question()

    def _on_command(self, text: str, key: str):
        if key:
            self.open_action(key)
        elif text.strip():
            self.ask_lotus(text.strip(), send=True)

    # ── Account sync ────────────────────────────────────────────────────────
    def account_sync(self, manual: bool = False):
        """Sync with the optional Lotus account (no-op when signed out)."""
        if self._sync_busy or not account.is_signed_in():
            return
        self._sync_busy = True
        page = self._pages.get("account")
        if page:
            page.set_syncing(True)

        def done(result: dict):
            self._sync_busy = False
            pulled = result.get("settings_pulled") or {}
            if pulled.get("ui_theme") in theme.THEME_NAMES:
                self.apply_theme(pulled["ui_theme"])
            if "scan_interval_min" in pulled and self._pages.get("scan"):
                self._pages["scan"].set_schedule(int(pulled["scan_interval_min"]))
            if result.get("memories_pulled"):
                self.refresh_memories()
            if result.get("personality") == "pulled" and hasattr(self._pages.get("personality"), "refresh"):
                self._pages["personality"].refresh()
            if page:
                page.set_syncing(False)
                page.render()
                page.set_status("Synced." if manual else "")
                if manual:
                    page.refresh_devices()

        def failed(exc):
            self._sync_busy = False
            db.log("warning", "sync", f"account sync failed: {exc}")
            if page:
                page.set_syncing(False)
                page.render()
                if manual or isinstance(exc, account.SignedOut):
                    page.set_status(f"Couldn't sync: {exc}")

        self._run_bg(cloudsync.sync, on_ok=done, on_err=failed)

    # ── Cross-page refreshes ────────────────────────────────────────────────
    def refresh_insights(self):
        """Recompute dashboard facts and alerts off the UI thread."""
        if self._insights_busy:
            self._insights_again = True
            return
        self._insights_busy = True
        state, info = self._update_state, self._update_info

        def done(data):
            self._insights_busy = False
            self.alert_bell.set_count(len(data["alerts"]))
            if "dashboard" in self._pages:
                self._pages["dashboard"].render(data)
            if "alerts" in self._pages:
                self._pages["alerts"].render(data["alerts"])
            if self._insights_again:
                self._insights_again = False
                self.refresh_insights()

        def failed(exc):
            self._insights_busy = False
            db.log("warning", "ui", f"dashboard refresh failed: {exc}")

        self._run_bg(lambda: insights.snapshot(state, info), on_ok=done, on_err=failed)

    def refresh_logs(self):
        logs = self._pages.get("logs")
        if logs:
            logs.refresh()

    def refresh_memories(self):
        logs = self._pages.get("logs")
        if logs:
            logs.refresh_memories()

    def refresh_devbox(self):
        devbox_page = self._pages.get("devbox")
        if devbox_page:
            devbox_page.refresh()

    # ── Window ──────────────────────────────────────────────────────────────
    def _toggle_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def apply_theme(self, name: str):
        """Switch the accent palette instantly across the whole app."""
        config.save_setting("ui_theme", name)
        self.setStyleSheet(theme.stylesheet(name))
        self.sidebar.apply_theme()
        self.alert_bell.apply_theme()
        self.refresh_lock_ui()
        self.command_bar.apply_theme()
        self.canvas.update()
        for page in self._pages.values():
            if hasattr(page, "apply_theme"):
                page.apply_theme()

    # ── Patch notes popup ───────────────────────────────────────────────────
    def _maybe_show_patchnotes(self):
        if self._locked:
            self._patchnotes_pending = True
            return
        entry = changelog.unseen()
        if not entry:
            return
        changelog.mark_seen()
        items = "\n".join(f"• {n}" for n in entry["notes"])
        QMessageBox.information(
            self, f"Lotus updated to v{entry['version']}",
            f"What's new in this version:\n\n{items}\n\nSee Patch Notes for the full history.")

    # ── Settings / updater ──────────────────────────────────────────────────
    def _open_settings(self):
        dialog = SettingsDialog(self)
        dialog.exec()
        self.refresh_logs()

    def _check_update(self):
        self._run_bg(
            lambda: updater.check_for_update(),
            on_ok=self._on_update_check,
            on_err=self._on_update_check_failed,
        )

    def _on_update_check_failed(self, exc):
        self._update_state = "error"
        db.log("warning", "updater", f"update check failed: {exc}")
        self.refresh_insights()

    def _on_update_check(self, info):
        self._update_info = info
        self._update_state = "available" if info else "current"
        self.refresh_insights()
        if info:
            db.log("info", "updater", f"update available: {info.get('version')}")
            self.update_button.setText(f"Update to {info.get('version', '')}")
            if not self._locked:   # otherwise the Alerts bell carries it
                self._on_update_clicked()

    def _check_update_now(self):
        if self._update_info:
            self._on_update_clicked()
            return
        self.update_button.setEnabled(False)
        self.update_button.setText("Checking…")

        def done(info):
            self.update_button.setEnabled(True)
            self.update_button.setText(
                f"Update to {info.get('version', '')}" if info else "Check for updates")
            self._update_info = info
            self._update_state = "available" if info else "current"
            self.refresh_insights()
            if info:
                self._on_update_clicked()
            else:
                QMessageBox.information(
                    self, "Check for updates",
                    "You're currently on the latest version.")

        def err(exc):
            self.update_button.setEnabled(True)
            self.update_button.setText("Check for updates")
            self._update_state = "error"
            self.refresh_insights()
            db.log("warning", "updater", f"update check failed: {exc}")
            QMessageBox.warning(self, "Check for updates",
                                f"Couldn't check for updates: {exc}")

        self._run_bg(updater.check_for_update, on_ok=done, on_err=err)

    def _on_update_clicked(self):
        info = self._update_info
        if not info:
            return
        body = (info.get("body") or "")[:1200]
        box = QMessageBox(self)
        box.setWindowTitle(f"Update Lotus to {info.get('version', '')}?")
        box.setText(
            f"Update available — Lotus {info.get('version', '')}.\n\n"
            f"{body}\n\n"
            "Update and restart — install now, Lotus relaunches when done.\n"
            "Update on relaunch — keep using Lotus; it installs automatically "
            "next time you open it."
        )
        restart_btn = box.addButton("Update and restart", QMessageBox.ButtonRole.AcceptRole)
        later_btn = box.addButton("Update on relaunch", QMessageBox.ButtonRole.ActionRole)
        box.addButton(QMessageBox.StandardButton.Cancel)
        box.exec()
        clicked = box.clickedButton()
        if clicked is restart_btn:
            self._start_update_download(restart=True)
        elif clicked is later_btn:
            self._start_update_download(restart=False)

    def _start_update_download(self, restart: bool):
        info = self._update_info
        self.update_button.setEnabled(False)
        self._dl_state = {"done": 0, "total": 0, "cancel": False}
        version = str(info.get("version", ""))
        self._dl_dialog = QProgressDialog(
            f"Downloading Lotus {version}…", "Cancel", 0, 100, self)
        self._dl_dialog.setWindowTitle("Lotus update")
        self._dl_dialog.setWindowModality(Qt.WindowModality.WindowModal)
        self._dl_dialog.setMinimumDuration(0)
        self._dl_dialog.setAutoClose(False)
        self._dl_dialog.canceled.connect(self._cancel_download)
        self._dl_dialog.show()
        self._dl_restart = restart
        self._dl_timer = QTimer(self)
        self._dl_timer.timeout.connect(self._poll_download)
        self._dl_timer.start(80)

        def work():
            def progress(done: int, total: int):
                if self._dl_state["cancel"]:
                    raise RuntimeError("Download cancelled.")
                self._dl_state["done"], self._dl_state["total"] = done, total
            zip_path = updater.download_update(info, progress=progress)
            updater.apply_update(zip_path, launch=restart)
            return zip_path

        self._run_bg(work, on_ok=self._on_download_done, on_err=self._on_update_error)

    def _poll_download(self):
        state = getattr(self, "_dl_state", None)
        dlg = getattr(self, "_dl_dialog", None)
        if not state or not dlg:
            return
        total, done = state["total"], state["done"]
        version = str((self._update_info or {}).get("version", ""))
        if total:
            dlg.setMaximum(100)
            dlg.setValue(int(done * 100 / total))
            dlg.setLabelText(
                f"Downloading Lotus {version}… "
                f"{done / 1048576:.1f} / {total / 1048576:.1f} MB")
        else:
            dlg.setMaximum(0)
            dlg.setLabelText(f"Downloading Lotus {version}… {done / 1048576:.1f} MB")

    def _cancel_download(self):
        if getattr(self, "_dl_state", None):
            self._dl_state["cancel"] = True

    def _close_download_ui(self):
        timer = getattr(self, "_dl_timer", None)
        if timer:
            timer.stop()
        dlg = getattr(self, "_dl_dialog", None)
        if dlg:
            dlg.close()

    def _on_download_done(self, _zip_path):
        self._close_download_ui()
        version = str((self._update_info or {}).get("version", ""))
        if self._dl_restart:
            QMessageBox.information(
                self, "Lotus update",
                "Update downloaded — Lotus will restart now to apply it.")
            QApplication.quit()
        else:
            QMessageBox.information(
                self, "Lotus update",
                f"Lotus {version} will install automatically next time you open it. "
                "The app must update before it can be used again.")
            self.update_button.setEnabled(True)

    def _on_update_error(self, exc: Exception):
        self._close_download_ui()
        self.update_button.setEnabled(True)
        if str(exc) == "Download cancelled.":
            db.log("info", "updater", "update download cancelled by user")
            return
        self._show_error(exc)

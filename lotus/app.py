"""QApplication entry point for Lotus."""
from __future__ import annotations

import sys

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication

from . import config, db, pinlock, updater
from . import crashlog
from .ui import onboarding, theme
from .ui.main_window import MainWindow
from .ui.setup_dialog import SetupDialog
from .ui.splash import LotusSplash


def _apply_pending_update(app: QApplication) -> int:
    """A staged 'update on relaunch' is owed — apply it before anything else.
    Shows a brief splash, hands off to the apply batch (which relaunches
    Lotus itself), and exits so the app can't be used un-updated."""
    db.log("info", "app", "staged update found — applying before launch")
    splash = LotusSplash(message="Applying update…")
    splash.show()
    app.processEvents()
    updater.run_pending()
    QTimer.singleShot(1500, app.quit)
    app.exec()
    return 0


def main() -> int:
    crashlog.install()
    db.log("info", "app", "Lotus starting")
    app = QApplication(sys.argv)
    app.setApplicationName("Lotus")
    app.setOrganizationName("Avize")
    theme.set_current(config.get_setting("ui_theme") or theme.DEFAULT_THEME)
    if updater.pending_update():
        return _apply_pending_update(app)
    splash = LotusSplash()
    splash.show()
    app.processEvents()
    lock_at_launch = pinlock.is_enabled()   # a PIN set during onboarding doesn't lock right away
    window = MainWindow()
    if onboarding.needed():
        splash.close()  # the splash stays on top; don't hide the welcome flow behind it
        onboarding.OnboardingDialog(window).exec()
    elif not config.is_configured():
        splash.close()
        SetupDialog(window).exec()
    if lock_at_launch:
        window.lock()
    window.show()
    splash.finish(window)
    window.refresh_lock_ui()
    QTimer.singleShot(600, window._maybe_show_patchnotes)
    code = app.exec()
    db.log("info", "app", "Lotus closed")
    return code


if __name__ == "__main__":
    raise SystemExit(main())

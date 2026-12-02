"""Lotus visual theme: a dark navy "glass" base shared by every theme, plus
six accent palettes that recolor buttons, highlights and the reactor.

Every colour the UI uses comes from here. Widgets read `current()` (painted
widgets on each paint, QSS through `stylesheet()`), so a theme switch
recolors the whole app at once. Never hard-code a hex colour in a page:
add a key to BASE or the accent dicts instead.
"""
from __future__ import annotations

from pathlib import Path
from string import Template

_ASSETS = Path(__file__).resolve().parents[1] / "assets"

THEME_NAMES = ("purple", "blue", "red", "pink", "green", "orange")
DEFAULT_THEME = "purple"

FONT_BODY = '"Inter", "SF Pro Text", "Segoe UI", "Helvetica Neue", sans-serif'
FONT_DISPLAY = '"Space Grotesk", "SF Pro Display", "Segoe UI Semibold", "Helvetica Neue", sans-serif'

# Shared by every theme: the navy ground, glass surfaces, text and status colours.
BASE: dict[str, str] = {
    "window": "#060816",
    "sidebar_bg": "#090d21",
    "topbar_bg": "rgba(8, 11, 28, 200)",
    "surface": "#0c1230",
    "surface_alt": "#0e1430",
    "surface_hi": "#111938",
    "border": "#1f2850",
    "border_strong": "#2c3666",
    "input_bg": "#0e1430",
    "text": "#e8ecff",
    "text_soft": "#c3c9e6",
    "muted": "#9aa3c7",
    "dim": "#8a93b8",
    "on_accent": "#ffffff",
    "success": "#34d399",
    "success_soft": "rgba(52, 211, 153, 38)",
    "info": "#60a5fa",
    "warning": "#fb923c",
    "warning_text": "#fdba74",
    "warning_bg": "#161a30",
    "warning_border": "#4a3d22",
    "warning_badge_bg": "#713f12",
    "warning_badge_text": "#fde68a",
    "danger_bg": "#1a1230",
    "danger_border": "#5b2a3a",
    "danger_text": "#fecaca",
    "danger_strong": "#fda4af",
    "danger_badge_bg": "#7f1d1d",
    "disabled_text": "#5d6488",
    "disabled_bg": "#0b1028",
    "code": "#fdba74",
}

# Per theme: gradient start/end, a light "glow" for highlights, and the
# reactor's ring/core colours (kept from the original palettes).
ACCENTS: dict[str, dict[str, str]] = {
    "purple": {"accent_from": "#4f35e0", "accent_to": "#7c5cff", "accent_glow": "#c4b5fd",
               "accent_soft": "rgba(124, 92, 255, 40)", "nav_checked_border": "#3a3480",
               "rain": "#a855f7", "ring1": "#a855f7", "ring2": "#c48dff", "ring3": "#7c3aed", "ring4": "#d8b4fe",
               "glow1": "#8b5cf6", "glow2": "#581c87", "core1": "#e9d5ff", "core2": "#a855f7", "core3": "#4c1d95"},
    "blue": {"accent_from": "#2448d8", "accent_to": "#3d6bff", "accent_glow": "#67e8f9",
             "accent_soft": "rgba(61, 107, 255, 40)", "nav_checked_border": "#26408a",
             "rain": "#3b82f6", "ring1": "#3b82f6", "ring2": "#93c5fd", "ring3": "#2563eb", "ring4": "#bfdbfe",
             "glow1": "#3b82f6", "glow2": "#1e3a8a", "core1": "#dbeafe", "core2": "#3b82f6", "core3": "#1e3a8a"},
    "red": {"accent_from": "#b3202b", "accent_to": "#e23b47", "accent_glow": "#fda4af",
            "accent_soft": "rgba(226, 59, 71, 38)", "nav_checked_border": "#6b2633",
            "rain": "#ef4444", "ring1": "#ef4444", "ring2": "#fca5a5", "ring3": "#dc2626", "ring4": "#fecaca",
            "glow1": "#ef4444", "glow2": "#7f1d1d", "core1": "#fee2e2", "core2": "#ef4444", "core3": "#7f1d1d"},
    "pink": {"accent_from": "#a3226e", "accent_to": "#d63d92", "accent_glow": "#f9a8d4",
             "accent_soft": "rgba(214, 61, 146, 38)", "nav_checked_border": "#6a2858",
             "rain": "#ec4899", "ring1": "#ec4899", "ring2": "#f9a8d4", "ring3": "#db2777", "ring4": "#fbcfe8",
             "glow1": "#ec4899", "glow2": "#831843", "core1": "#fce7f3", "core2": "#ec4899", "core3": "#831843"},
    "green": {"accent_from": "#035e46", "accent_to": "#047857", "accent_glow": "#6ee7b7",
              "accent_soft": "rgba(16, 185, 129, 36)", "nav_checked_border": "#1d5a4c",
              "rain": "#10b981", "ring1": "#10b981", "ring2": "#6ee7b7", "ring3": "#059669", "ring4": "#a7f3d0",
              "glow1": "#10b981", "glow2": "#065f46", "core1": "#d1fae5", "core2": "#10b981", "core3": "#065f46"},
    "orange": {"accent_from": "#a8430a", "accent_to": "#c2540a", "accent_glow": "#fdba74",
               "accent_soft": "rgba(249, 115, 22, 36)", "nav_checked_border": "#6b3d1e",
               "rain": "#f97316", "ring1": "#f97316", "ring2": "#fdba74", "ring3": "#ea580c", "ring4": "#fed7aa",
               "glow1": "#f97316", "glow2": "#7f2d0f", "core1": "#ffedd5", "core2": "#f97316", "core3": "#7f2d0f"},
}


def _build(name: str) -> dict[str, str]:
    pal = dict(BASE)
    pal.update(ACCENTS[name])
    # Short aliases older code and painted widgets use.
    pal["accent"] = pal["accent_to"]
    pal["accent_light"] = pal["accent_glow"]
    pal["title"] = pal["text"]
    pal["subtitle"] = pal["muted"]
    pal["panel_bg"] = pal["surface"]
    pal["section"] = pal["accent_glow"]
    pal["font_body"] = FONT_BODY
    pal["font_display"] = FONT_DISPLAY
    pal["chevron"] = (_ASSETS / "chevron-down.svg").as_posix()
    return pal


PALETTES: dict[str, dict[str, str]] = {name: _build(name) for name in THEME_NAMES}

_CURRENT = DEFAULT_THEME


def current_name() -> str:
    return _CURRENT


def current() -> dict[str, str]:
    return PALETTES[_CURRENT]


def set_current(name: str) -> str:
    global _CURRENT
    _CURRENT = name if name in PALETTES else DEFAULT_THEME
    return _CURRENT


_TEMPLATE = Template("""
QWidget {
    color: $text;
    font-family: $font_body;
    font-size: 13px;
}
QMainWindow, QDialog {
    background: $window;
}
QToolTip {
    background: $surface_hi;
    color: $text;
    border: 1px solid $border_strong;
    padding: 4px 8px;
}
QFrame#sidebar {
    background: $sidebar_bg;
    border-right: 1px solid $border;
}
QFrame#topbar {
    background: $topbar_bg;
    border-bottom: 1px solid $border;
}
QLabel#brandTitle {
    font-family: $font_display;
    font-size: 19px;
    font-weight: 700;
    letter-spacing: 3px;
}
QLabel#brandSub, QLabel#navGroup {
    color: $dim;
    font-size: 11px;
    letter-spacing: 1px;
}
QLabel#pageTitle {
    font-family: $font_display;
    font-size: 26px;
    font-weight: 600;
}
QLabel#pageSubtitle, QLabel#subtitle {
    color: $muted;
}
QLabel#section {
    color: $accent_glow;
    font-weight: 600;
    font-size: 12px;
    letter-spacing: 1px;
}
QLabel#status {
    color: $text;
    font-weight: 600;
}
QLabel#thinking {
    color: $accent_glow;
    font-style: italic;
}
QLabel#error {
    color: $danger_strong;
}
QLabel#clock {
    color: $text_soft;
    font-size: 12px;
}
QLabel#labState {
    font-size: 13px;
    font-weight: 600;
}
QLabel#version {
    color: $dim;
    font-size: 11px;
}
QFrame#card {
    background: $surface;
    border: 1px solid $border;
    border-radius: 16px;
}
QFrame#labCard {
    background: $surface_alt;
    border: 1px solid $border;
    border-radius: 12px;
}
QPushButton {
    background: $surface_alt;
    border: 1px solid $border_strong;
    border-radius: 10px;
    color: $text;
    padding: 8px 14px;
}
QPushButton:hover {
    border-color: $accent_glow;
}
QPushButton:pressed {
    background: $surface_hi;
}
QPushButton:disabled {
    color: $disabled_text;
    background: $disabled_bg;
    border-color: $border;
}
QPushButton#sendButton, QPushButton#primary {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 $accent_from, stop:1 $accent_to);
    border: 1px solid $accent_glow;
    color: $on_accent;
    font-weight: 600;
    padding: 9px 20px;
}
QPushButton#sendButton:disabled, QPushButton#primary:disabled {
    background: $disabled_bg;
    border-color: $border;
    color: $disabled_text;
}
QPushButton#dangerButton {
    background: $danger_bg;
    border-color: $danger_border;
    color: $danger_text;
}
QPushButton#windowButton {
    background: transparent;
    border: 1px solid $border_strong;
    border-radius: 9px;
    color: $muted;
    padding: 0px;
    min-width: 34px;
    max-width: 34px;
    min-height: 32px;
    max-height: 32px;
}
QPushButton#windowButton:hover {
    color: $text;
}
QPushButton#navItem {
    background: transparent;
    border: 1px solid transparent;
    border-radius: 10px;
    color: $text_soft;
    font-size: 14px;
    font-weight: 500;
    padding: 9px 12px;
    text-align: left;
}
QPushButton#navItem:hover {
    background: $surface;
}
QPushButton#navItem:checked {
    background: $accent_soft;
    border-color: $nav_checked_border;
    color: $on_accent;
}
QPushButton#linkButton {
    background: transparent;
    border: none;
    color: $accent_glow;
    padding: 2px 0px;
    text-align: left;
}
QPushButton#linkButton:hover {
    text-decoration: underline;
}
QLineEdit, QTextEdit, QPlainTextEdit, QTextBrowser, QComboBox {
    background: $input_bg;
    border: 1px solid $border_strong;
    border-radius: 10px;
    color: $text;
    selection-background-color: $accent_to;
    selection-color: $on_accent;
}
QLineEdit, QComboBox {
    padding: 7px 10px;
}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QTextBrowser:focus, QComboBox:focus {
    border: 1px solid $accent_glow;
}
QTextBrowser, QTextEdit, QPlainTextEdit {
    padding: 10px;
}
QTextBrowser#chat {
    background: $surface;
    border: 1px solid $border;
    border-radius: 16px;
    padding: 14px;
}
QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: center right;
    width: 26px;
    border: none;
    background: transparent;
}
QComboBox::down-arrow {
    image: url("$chevron");
    width: 12px;
    height: 12px;
}
QComboBox QAbstractItemView {
    background: $surface_alt;
    border: 1px solid $border_strong;
    selection-background-color: $accent_to;
    selection-color: $on_accent;
}
QTableWidget {
    background: $surface;
    alternate-background-color: $surface_alt;
    border: 1px solid $border;
    border-radius: 12px;
    gridline-color: $border;
}
QTableWidget::item:selected {
    background: $accent_soft;
    color: $text;
}
QHeaderView::section {
    background: $surface_alt;
    color: $muted;
    border: none;
    border-bottom: 1px solid $border;
    padding: 8px;
    font-size: 12px;
}
QTableCornerButton::section {
    background: $surface_alt;
    border: none;
}
QTabWidget::pane {
    border: 1px solid $border;
    border-radius: 12px;
    background: $surface;
    top: -1px;
}
QTabBar::tab {
    background: transparent;
    color: $muted;
    padding: 8px 16px;
    border-bottom: 2px solid transparent;
}
QTabBar::tab:selected {
    color: $text;
    border-bottom: 2px solid $accent_glow;
}
QTabBar::tab:hover {
    color: $text;
}
QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: $border_strong;
    border-radius: 3px;
    min-height: 28px;
}
QScrollBar:horizontal {
    background: transparent;
    height: 10px;
    margin: 2px;
}
QScrollBar::handle:horizontal {
    background: $border_strong;
    border-radius: 3px;
    min-width: 28px;
}
QScrollBar::add-line, QScrollBar::sub-line {
    width: 0px;
    height: 0px;
}
QScrollBar::add-page, QScrollBar::sub-page {
    background: transparent;
}
QSlider::groove:horizontal {
    height: 6px;
    background: $border;
    border-radius: 3px;
}
QSlider::sub-page:horizontal {
    background: $accent_to;
    border-radius: 3px;
}
QSlider::handle:horizontal {
    background: $accent_glow;
    width: 16px;
    margin: -6px 0px;
    border-radius: 8px;
}
QMessageBox, QProgressDialog {
    background: $surface;
}
QMessageBox QLabel {
    color: $text;
}
QProgressBar {
    background: $input_bg;
    border: 1px solid $border_strong;
    border-radius: 8px;
    text-align: center;
    color: $text;
    min-height: 14px;
}
QProgressBar::chunk {
    background: $accent_to;
    border-radius: 6px;
}
QCheckBox {
    color: $text;
    spacing: 8px;
}
QFrame#lockCard, QFrame#onboardCard {
    background: $surface;
    border: 1px solid $border_strong;
    border-radius: 20px;
}
QLabel#lockTitle, QLabel#heroTitle {
    font-family: $font_display;
    font-size: 22px;
    font-weight: 600;
}
QLabel#heroTitle {
    font-size: 28px;
}
QLabel#dialogTitle {
    font-family: $font_display;
    font-size: 19px;
    font-weight: 600;
}
QLineEdit#pinField {
    font-size: 18px;
    letter-spacing: 3px;
    padding: 9px 12px;
}
QLabel#recoveryCode {
    font-family: "SF Mono", "Menlo", "Consolas", monospace;
    font-size: 20px;
    letter-spacing: 2px;
    color: $accent_glow;
    background: $input_bg;
    border: 1px dashed $border_strong;
    border-radius: 12px;
    padding: 14px;
}
QLabel#stepDot {
    background: $border_strong;
    border-radius: 4px;
    min-width: 8px;
    max-width: 8px;
    min-height: 8px;
    max-height: 8px;
}
QLabel#stepDot[active="true"] {
    background: $accent_glow;
    min-width: 22px;
    max-width: 22px;
}
QLabel#feature {
    color: $text_soft;
    padding: 2px 0px;
}
QPushButton#lockButton {
    background: $surface_alt;
    border: 1px solid $border;
    border-radius: 12px;
    min-width: 36px;
    max-width: 36px;
    min-height: 34px;
    max-height: 34px;
    padding: 0px;
}
QPushButton#lockButton:hover {
    border: 1px solid $accent_to;
}
QScrollArea#plainScroll, QWidget#scrollHolder {
    background: transparent;
    border: none;
}
QFrame#tile {
    background: $surface_alt;
    border: 1px solid $border;
    border-radius: 14px;
}
QLabel#statValue {
    font-family: $font_display;
    font-size: 26px;
    font-weight: 600;
}
QLabel#statLabel, QLabel#cardHint {
    color: $muted;
    font-size: 12px;
}
QLabel#cardTitle {
    font-family: $font_display;
    font-size: 15px;
    font-weight: 600;
}
QLabel#emptyState {
    color: $dim;
    padding: 18px 0px;
}
QFrame#alertCard {
    background: $surface;
    border: 1px solid $border;
    border-left: 3px solid $info;
    border-radius: 12px;
}
QFrame#alertCard[level="warning"] {
    border-left: 3px solid $warning;
}
QFrame#alertCard[level="danger"] {
    border-left: 3px solid $danger_strong;
    background: $danger_bg;
}
QLineEdit#commandBar {
    background: $surface_alt;
    border: 1px solid $border;
    border-radius: 12px;
    padding: 7px 12px;
    min-width: 280px;
    color: $text;
}
QLineEdit#commandBar:focus {
    border: 1px solid $accent_to;
}
QPushButton#bellButton {
    background: $surface_alt;
    border: 1px solid $border;
    border-radius: 12px;
    min-width: 36px;
    max-width: 36px;
    min-height: 34px;
    max-height: 34px;
    padding: 0px;
}
QPushButton#bellButton:hover {
    border: 1px solid $accent_to;
}
QLabel#badge {
    background: $danger_badge_bg;
    color: $on_accent;
    border-radius: 8px;
    font-size: 10px;
    font-weight: 700;
    padding: 0px 5px;
}
""")


def stylesheet(name: str | None = None) -> str:
    """Build the app stylesheet for a palette (defaults to current)."""
    if name is not None:
        set_current(name)
    return _TEMPLATE.substitute(PALETTES[_CURRENT])


def rgba(hex_color: str, alpha: int) -> str:
    """'#rrggbb' + alpha (0-255) -> a CSS rgba() string for rich-text HTML."""
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r}, {g}, {b}, {alpha / 255:.2f})"

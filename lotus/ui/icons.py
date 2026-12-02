"""Line icons for the sidebar and buttons, drawn from 24x24 SVG paths so they
recolor with the theme (no image files to ship or license)."""
from __future__ import annotations

from PyQt6.QtCore import QByteArray, QRectF, Qt
from PyQt6.QtGui import QIcon, QPainter, QPixmap
from PyQt6.QtSvg import QSvgRenderer

PATHS: dict[str, str] = {
    "dashboard": "M3 3h7v7H3zM14 3h7v4h-7zM14 11h7v10h-7zM3 14h7v7H3z",
    "ask": "M4 5h16v11H8l-4 4z",
    "scan": "M4 8V4h4M16 4h4v4M20 16v4h-4M8 20H4v-4M4 12h16",
    "protected": "M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z",
    "alerts": "M6 16V11a6 6 0 0 1 12 0v5l2 2H4zM10 20h4",
    "logs": "M5 4h14v16H5zM8 8h8M8 12h8M8 16h5",
    "devbox": "M12 3l8 4.5v9L12 21l-8-4.5v-9zM4 7.5l8 4.5 8-4.5M12 12v9",
    "audit": "M8 8l-4 4 4 4M16 8l4 4-4 4M13 6l-2 12",
    "privacy": "M6 11h12v9H6zM9 11V8a3 3 0 0 1 6 0v3",
    "personality": "M4 7h10M18 7h2M4 17h4M12 17h8M14 5v4M8 15v4",
    "settings": ("M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6zM12 2v3M12 19v3M2 12h3M19 12h3"
                 "M4.9 4.9l2.1 2.1M17 17l2.1 2.1M4.9 19.1L7 17M17 7l2.1-2.1"),
    "patchnotes": "M6 3h9l3 3v15H6zM9 10h6M9 14h6M9 18h4",
    "report": "M4 5h16v11H8l-4 4zM12 8v3M12 13.5v.5",
    "account": "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21c1-4 4.5-6 8-6s7 2 8 6",
    "update": "M20 12a8 8 0 1 1-2.3-5.7M20 4v4h-4",
    "dot": "M12 10a2 2 0 1 0 0 4 2 2 0 0 0 0-4z",
    "search": "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM20 20l-4-4",
    "folder": "M3 6h6l2 2h10v11H3z",
    "check": "M5 12l4 4 10-10",
    "close": "M6 6l12 12M18 6L6 18",
}


def pixmap(name: str, color: str, size: int = 18, stroke: float = 1.7) -> QPixmap:
    d = PATHS.get(name, PATHS["dot"])
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
        f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{stroke}" '
        'stroke-linecap="round" stroke-linejoin="round"/></svg>'
    )
    scale = 2
    pm = QPixmap(size * scale, size * scale)
    pm.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    QSvgRenderer(QByteArray(svg.encode())).render(painter, QRectF(0, 0, size * scale, size * scale))
    painter.end()
    pm.setDevicePixelRatio(scale)
    return pm


def nav_icon(name: str, normal: str, active: str, size: int = 18) -> QIcon:
    """Icon with one colour unchecked and another when checked."""
    icon = QIcon()
    icon.addPixmap(pixmap(name, normal, size), QIcon.Mode.Normal, QIcon.State.Off)
    icon.addPixmap(pixmap(name, active, size), QIcon.Mode.Normal, QIcon.State.On)
    icon.addPixmap(pixmap(name, active, size), QIcon.Mode.Active, QIcon.State.On)
    icon.addPixmap(pixmap(name, normal, size), QIcon.Mode.Active, QIcon.State.Off)
    return icon

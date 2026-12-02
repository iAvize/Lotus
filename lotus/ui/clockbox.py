"""Top-bar clock: date (in the chosen timezone's regional format), 12-hour
time with seconds, day of year, ISO week, and a world-timezone picker whose
choice is saved in the `ui_timezone` setting."""
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo, available_timezones

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QComboBox, QFrame, QHBoxLayout, QLabel

from .. import db

_YMD_CITIES = {"Tokyo", "Seoul", "Shanghai", "Hong_Kong", "Taipei", "Singapore", "Beijing", "Macau", "Pyongyang"}


def _date_format(tzname: str) -> str:
    if not tzname:
        return "%a, %b %d %Y"
    region = tzname.split("/")[0]
    city = tzname.split("/")[-1]
    if region in ("America", "US"):
        return "%a, %b %d %Y"
    if region == "Asia" and city in _YMD_CITIES:
        return "%Y %b %d (%a)"
    return "%a %d %b %Y"


class ClockBox(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._tzname = db.get_setting("ui_timezone") or ""

        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)
        self.label = QLabel()
        self.label.setObjectName("clock")
        row.addWidget(self.label)

        self.tz_box = QComboBox()
        self.tz_box.setToolTip("Time zone")
        self.tz_box.setMinimumWidth(150)
        self.tz_box.setMaximumWidth(200)
        self.tz_box.addItem("Local time", "")
        for z in sorted(available_timezones()):
            self.tz_box.addItem(z.replace("_", " "), z)
        idx = self.tz_box.findData(self._tzname)
        self.tz_box.setCurrentIndex(idx if idx >= 0 else 0)
        self.tz_box.currentIndexChanged.connect(self._on_tz)
        row.addWidget(self.tz_box)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(1000)
        self._tick()

    def _tz(self):
        return ZoneInfo(self._tzname) if self._tzname else None

    def _on_tz(self, i: int):
        self._tzname = self.tz_box.itemData(i) or ""
        db.set_setting("ui_timezone", self._tzname)
        self._tick()

    def _tick(self):
        tz = self._tz()
        now = datetime.now(tz) if tz else datetime.now()
        time_text = now.strftime("%I:%M:%S %p").lstrip("0")
        self.label.setText(
            f"{now.strftime(_date_format(self._tzname))}  ·  {time_text}  ·  "
            f"Day {int(now.strftime('%j'))}  ·  Week {int(now.strftime('%V'))}")

    def apply_theme(self):
        """Colours come from the app stylesheet (QLabel#clock)."""
        self.update()

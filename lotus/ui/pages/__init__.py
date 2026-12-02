"""One module per app section. MainWindow registers them in sidebar order."""
from .ask import AskPage
from .audit import AuditPage
from .devbox import DevboxPage
from .logs import LogsPage
from .patchnotes import PatchNotesPage
from .personality import PersonalityPage
from .privacy import PrivacyPage
from .report import ReportPage
from .scan import ScanPage

__all__ = [
    "AskPage", "AuditPage", "DevboxPage", "LogsPage", "PatchNotesPage",
    "PersonalityPage", "PrivacyPage", "ReportPage", "ScanPage",
]

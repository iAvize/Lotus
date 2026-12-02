"""One module per app section. MainWindow registers them in sidebar order."""
from .account import AccountPage
from .alerts import AlertsPage
from .ask import AskPage
from .audit import AuditPage
from .dashboard import DashboardPage
from .devbox import DevboxPage
from .logs import LogsPage
from .patchnotes import PatchNotesPage
from .personality import PersonalityPage
from .privacy import PrivacyPage
from .protected import ProtectedPage
from .report import ReportPage
from .scan import ScanPage

__all__ = [
    "AccountPage", "AlertsPage", "AskPage", "AuditPage", "DashboardPage", "DevboxPage", "LogsPage",
    "PatchNotesPage", "PersonalityPage", "PrivacyPage", "ProtectedPage", "ReportPage", "ScanPage",
]

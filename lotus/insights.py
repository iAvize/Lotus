"""Facts for the Dashboard, Alerts and Protected files views.

Everything here is computed from this device's own data (scans table, logs,
settings, the quarantine folder). Nothing is estimated or invented: a new
install simply has empty lists and zeros, and the UI shows empty states.
All wording is fixed and professional (personality never applies here).
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import config, db, pinlock, startup

ALERT_DAYS = 14
_DISMISSED_KEY = "alerts_dismissed"
_QUARANTINE_LOG = re.compile(r"^quarantined (.+) -> (.+)$")


# ── Time helpers ────────────────────────────────────────────────────────────
def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


def parse_time(value: str) -> datetime | None:
    """DB timestamps are UTC ISO strings; return a local-time datetime."""
    try:
        dt = datetime.fromisoformat(str(value))
    except Exception:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone()


def ago(dt: datetime | None) -> str:
    if dt is None:
        return ""
    secs = max(0, int((datetime.now(dt.tzinfo) - dt).total_seconds()))
    if secs < 60:
        return "just now"
    if secs < 3600:
        m = secs // 60
        return f"{m} minute{'s' if m != 1 else ''} ago"
    if secs < 86400:
        h = secs // 3600
        return f"{h} hour{'s' if h != 1 else ''} ago"
    d = secs // 86400
    if d < 14:
        return f"{d} day{'s' if d != 1 else ''} ago"
    return dt.strftime("%b %d, %Y")


def short_path(path: str) -> str:
    home = str(Path.home())
    return "~" + path[len(home):] if path.startswith(home) else path


# ── Scans ───────────────────────────────────────────────────────────────────
def last_folder_scan() -> dict | None:
    for row in db.recent_scans(200):
        if row.get("kind") == "folder":
            return row
    return None


def unresolved_threats() -> int:
    """Threat files the latest scan of each folder could not quarantine."""
    seen: set[str] = set()
    total = 0
    for row in db.recent_scans(500):
        if row.get("kind") != "folder" or row["target"] in seen:
            continue
        seen.add(row["target"])
        total += max(0, int(row.get("threats") or 0) - int(row.get("cleaned") or 0))
    return total


def week_stats() -> dict:
    rows = db.scans_since(_iso(_utc_now() - timedelta(days=7)))
    return {
        "scans": len(rows),
        "files": sum(int(r.get("files_scanned") or 0) for r in rows),
        "threats": sum(int(r.get("threats") or 0) for r in rows if r.get("kind") == "folder"),
        "findings": sum(int(r.get("threats") or 0) for r in rows if r.get("kind") == "code"),
    }


def daily_series(days: int = 7) -> list[dict]:
    """Files scanned and items flagged per local day, oldest first."""
    today = datetime.now().astimezone().date()
    start_day = today - timedelta(days=days - 1)
    start = datetime.combine(start_day, datetime.min.time()).astimezone()
    buckets = {start_day + timedelta(days=i): {"files": 0, "flagged": 0} for i in range(days)}
    for row in db.scans_since(_iso(start)):
        dt = parse_time(row["created"])
        if dt is None or dt.date() not in buckets:
            continue
        buckets[dt.date()]["files"] += int(row.get("files_scanned") or 0)
        buckets[dt.date()]["flagged"] += int(row.get("threats") or 0)
    return [{"day": d.strftime("%a"), "date": d.isoformat(), **v} for d, v in buckets.items()]


# ── Quarantine ──────────────────────────────────────────────────────────────
def _norm(path: str) -> str:
    return os.path.normcase(os.path.abspath(path))


def _quarantine_meta() -> dict[str, dict]:
    """Map quarantined path -> where it came from, why, and when.
    Scan reports are the richest source; scanner log lines fill gaps."""
    meta: dict[str, dict] = {}
    for row in db.scan_reports("folder", min_cleaned=1, limit=500):
        try:
            report = json.loads(row.get("report") or "{}")
        except Exception:
            continue  # very large reports are stored truncated
        for f in report.get("findings", []):
            dest = str(f.get("quarantined") or "")
            if not dest or dest.startswith("failed"):
                continue
            meta.setdefault(_norm(dest), {
                "original": f.get("path", ""),
                "reasons": list(f.get("threats", [])) + list(f.get("warnings", [])),
                "when": parse_time(row["created"]),
            })
    for row in db.logs_since("", levels=("warning",), sources=("scanner",), limit=2000):
        m = _QUARANTINE_LOG.match(str(row.get("message", "")))
        if m:
            meta.setdefault(_norm(m.group(2)), {
                "original": m.group(1), "reasons": [], "when": parse_time(row["created"]),
            })
    return meta


def quarantine_items() -> list[dict]:
    root = Path(config.QUARANTINE_DIR)
    if not root.exists():
        return []
    meta = _quarantine_meta()
    items = []
    for path in root.rglob("*"):
        try:
            if not path.is_file() or path.name.startswith("."):
                continue
        except OSError:
            continue
        info = meta.get(_norm(str(path)), {})
        when = info.get("when")
        if when is None:
            rel = path.relative_to(root).parts
            try:
                when = datetime.strptime(rel[0], "%Y%m%d-%H%M%S").astimezone()
            except Exception:
                when = datetime.fromtimestamp(path.stat().st_mtime).astimezone()
        original = info.get("original") or f"Unknown (from a folder named “{path.parent.name}”)"
        items.append({
            "name": path.name,
            "path": str(path),
            "original": original,
            "reasons": info.get("reasons", []),
            "when": when,
        })
    items.sort(key=lambda i: i["when"], reverse=True)
    return items


# ── Protections ─────────────────────────────────────────────────────────────
def protections(update_state: str = "checking") -> list[dict]:
    """Each check: key, label, on (True/False/None when unknown), detail, action.
    `action` is the section (or 'settings' / 'update' / 'pin') that turns it on."""
    last = last_folder_scan()
    last_dt = parse_time(last["created"]) if last else None
    recent = bool(last_dt and datetime.now(last_dt.tzinfo) - last_dt <= timedelta(hours=24))
    unresolved = unresolved_threats()
    interval = int(db.get_setting("scan_interval_min", "0") or 0)
    try:
        at_login = startup.is_enabled()
    except Exception:
        at_login = False
    update_on = {"current": True, "available": False}.get(update_state)
    update_detail = {"current": "On the latest version", "available": "An update is ready",
                     "error": "Couldn't check for updates"}.get(update_state, "Checking…")
    return [
        {"key": "gemini", "label": "Gemini key set", "on": config.is_configured(),
         "detail": "Lotus can answer questions" if config.is_configured() else "Add your key in Settings",
         "action": "settings"},
        {"key": "updated", "label": "Up to date", "on": update_on, "detail": update_detail, "action": "update"},
        {"key": "recent_scan", "label": "Scanned in the last 24 hours", "on": recent,
         "detail": f"Last scan {ago(last_dt)}" if last_dt else "No scans yet", "action": "scan"},
        {"key": "no_threats", "label": "No unresolved threats", "on": unresolved == 0,
         "detail": "Nothing waiting" if unresolved == 0 else f"{unresolved} file(s) could not be quarantined",
         "action": "scan"},
        {"key": "auto_scan", "label": "Auto-scan on", "on": interval > 0,
         "detail": f"Every {interval} minutes" if interval else "Turn it on in Scan", "action": "scan"},
        {"key": "startup", "label": "Starts at login", "on": at_login,
         "detail": "Auto-scan keeps running" if at_login else "Turn it on in Settings", "action": "settings"},
        _pin_check(),
    ]


def _pin_check() -> dict:
    on = pinlock.is_enabled()
    idle = pinlock.idle_minutes()
    if not on:
        detail = "Set one to lock Lotus when you step away"
    elif idle:
        detail = f"Locks at launch and after {idle} minutes idle"
    else:
        detail = "Locks at launch"
    return {"key": "pin", "label": "PIN lock on", "on": on, "detail": detail, "action": "pin"}


# ── Alerts ──────────────────────────────────────────────────────────────────
def _dismissed() -> set[str]:
    try:
        return set(json.loads(db.get_setting(_DISMISSED_KEY, "[]") or "[]"))
    except Exception:
        return set()


def dismiss_alerts(ids) -> None:
    current = list(_dismissed() | set(ids))
    db.set_setting(_DISMISSED_KEY, json.dumps(current[-500:]))


def alerts(update_info: dict | None = None, days: int = ALERT_DAYS) -> list[dict]:
    """Open (not dismissed) alerts from real events, newest first.
    level: 'info' | 'warning' | 'danger'. action: section to open."""
    since = _iso(_utc_now() - timedelta(days=days))
    out: list[dict] = []
    if update_info:
        version = str(update_info.get("version", ""))
        out.append({"id": f"update:{version}", "level": "info", "action": "update",
                    "title": f"Update ready: {version}",
                    "body": "Install now and restart, or let it install next time you open Lotus.",
                    "when": datetime.now().astimezone()})
    for row in db.scans_since(since):
        threats, cleaned = int(row.get("threats") or 0), int(row.get("cleaned") or 0)
        if threats <= 0:
            continue
        target = short_path(str(row.get("target", "")))
        when = parse_time(row["created"])
        if row.get("kind") == "folder":
            if cleaned >= threats:
                out.append({"id": f"scan:{row['id']}", "level": "warning", "action": "protected",
                            "title": f"Threat quarantined in {target}",
                            "body": f"{threats} file(s) moved to quarantine. Nothing was deleted.",
                            "when": when})
            else:
                out.append({"id": f"scan:{row['id']}", "level": "danger", "action": "scan",
                            "title": f"Threat found in {target}",
                            "body": f"{threats - cleaned} of {threats} threat file(s) could not be quarantined. "
                                    "Open Scan to review.",
                            "when": when})
        elif row.get("kind") == "code":
            out.append({"id": f"scan:{row['id']}", "level": "info", "action": "scan",
                        "title": f"Code scan: {threats} finding(s)",
                        "body": f"Risky patterns found in {target}.", "when": when})
    titles = {"scanner": "Scan problem", "devbox": "Lotus-Lab error", "updater": "Update problem"}
    actions = {"scanner": "scan", "devbox": "devbox", "updater": "update"}
    for row in db.logs_since(since, levels=("error",), sources=tuple(titles), limit=50):
        out.append({"id": f"log:{row['id']}", "level": "danger", "action": actions[row["source"]],
                    "title": titles[row["source"]], "body": str(row.get("message", ""))[:240],
                    "when": parse_time(row["created"])})
    hidden = _dismissed()
    out = [a for a in out if a["id"] not in hidden]
    out.sort(key=lambda a: a["when"] or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
    return out


# ── Dashboard ───────────────────────────────────────────────────────────────
def snapshot(update_state: str = "checking", update_info: dict | None = None) -> dict:
    """Everything the Dashboard shows, in one call (run it off the UI thread)."""
    from . import usage
    try:
        tokens = int(usage.summary()["month"].get("tokens", 0))
    except Exception:
        tokens = 0
    return {
        "protections": protections(update_state),
        "week": week_stats(),
        "series": daily_series(7),
        "quarantine": len(quarantine_items()),
        "alerts": alerts(update_info),
        "tokens": tokens,
    }

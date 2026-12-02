"""Structured patch notes for Lotus releases.

One entry per release, newest first. `unseen()` drives the post-update
popup; the Patch Notes section renders the full history with local dates.
"""
from __future__ import annotations

from . import db

RELEASES = [
    {"version": "0.1.0-beta.72", "date": "2026-12-02",
     "notes": ["New look: sidebar navigation and a navy glass theme replace the orb carousel and Matrix rain",
               "The six theme colours are now accents on the new look and still switch instantly in Settings",
               "Chat shows your messages and Lotus's answers as bubbles while answers stream in",
               "Scan results are colour-coded by threat and warning and follow your theme",
               "Clock and time zone picker moved to the top bar; Lotus-Lab status and update check sit at the bottom of the sidebar",
               "Fixed: Settings > Send crash report never sent",
               "Fixed: Test Gemini no longer freezes the window",
               "Fixed: the chat box stayed locked after asking about your computer",
               "Fixed: patch note dates on Windows"]},
    {"version": "0.1.0-beta.71", "date": "2026-11-15",
     "notes": ["Fixed crash reports not sending on macOS — report POST now uses certifi-backed requests (urllib had no CA certs on framework Python/frozen app)", "FormSubmit relay confirmed live"]},
    {"version": "0.1.0-beta.70", "date": "2026-11-15",
     "notes": ["Crash reports now send silently in-app — paste the error, tap Send, done in seconds (no mail app, no GitHub)", "Falls back to the mail app automatically if the report relay is unreachable", "Mobile Report shows an in-app paste field + sent confirmation"]},
    {"version": "0.1.0-beta.69", "date": "2026-11-15",
     "notes": ["Crash reports + feedback now go to the business inbox"]},
    {"version": "0.1.0-beta.68", "date": "2026-11-15",
     "notes": ["New Report / Feedback section — one-tap crash reports email full diagnostics, no writing needed", "Feedback keeps the detailed path; screenshots/videos stay optional attachments", "Mobile Report button now emails the developer with prefilled diagnostics"]},
    {"version": "0.1.0-beta.67", "date": "2026-11-16",
     "notes": ["Faster mobile chat and diagnostic feedback reports", "Feedback email defaults to the developer address"]},
    {"version": "0.1.0-beta.66", "date": "2026-11-16",
     "notes": ["Orb glow no longer clipped at the strip edge"]},
    {"version": "0.1.0-beta.65", "date": "2026-11-16",
     "notes": ["Privacy Sweep section", "'Available at launch' Pro teasers"]},
    {"version": "0.1.0-beta.64", "date": "2026-11-16",
     "notes": ["Project Audit — codebase scan, AI findings, reviewable patches"]},
    {"version": "0.1.0-beta.63", "date": "2026-11-13",
     "notes": ["Real macOS app bundle (Lotus Beta.app) via PyInstaller", "App data lives in ~/Library/Application Support/Lotus when frozen on macOS", "Updater filters release assets by platform"]},
    {"version": "0.1.0-beta.62", "date": "2026-11-13",
     "notes": ["Clock box anchored to the window's top-right corner", "Version label anchored to the window's bottom-right corner"]},
    {"version": "0.1.0-beta.61", "date": "2026-11-13",
     "notes": ["macOS support: run from source on Mac, LaunchAgent login item, POSIX self-update, local devbox lab mode", "Mac scanner targets (Downloads/Home/volumes) and codesign checks on Mach-O binaries"]},
    {"version": "0.1.0-beta.60", "date": "2026-11-13",
     "notes": ["Update restart no longer shows a console window", "Update relaunches the exe directly"]},
    {"version": "0.1.0-beta.59", "date": "2026-11-13",
     "notes": ["Diamond star shrunk to subtle size"]},
    {"version": "0.1.0-beta.58", "date": "2026-11-13",
     "notes": ["Diamond star restored at orb centres"]},
    {"version": "0.1.0-beta.57", "date": "2026-11-13",
     "notes": ["Grid-style orbs: arc layout, gradient bodies, rotating tick rings, diamond core icon"]},
    {"version": "0.1.0-beta.56", "date": "2026-11-12",
     "notes": ["Orange theme added - sixth palette"]},
    {"version": "0.1.0-beta.55", "date": "2026-11-12",
     "notes": ["Orb inner fill + inner ring now use theme colors"]},
    {"version": "0.1.0-beta.54", "date": "2026-11-12",
     "notes": ["Orbs + clock box recolor instantly on theme change"]},
    {"version": "0.1.0-beta.53", "date": "2026-11-12",
     "notes": ["Orbs enlarged again - 160px diameter"]},
    {"version": "0.1.0-beta.52", "date": "2026-11-12",
     "notes": ["Orbs enlarged again to fill more UI space"]},
    {"version": "0.1.0-beta.51", "date": "2026-11-12",
     "notes": ["Orbs enlarged ~13%", "Scrub cadence nudged to 950ms"]},
    {"version": "0.1.0-beta.50", "date": "2026-11-12",
     "notes": ["Scrub: instant first-step restored + 800ms cadence"]},
    {"version": "0.1.0-beta.49", "date": "2026-11-12",
     "notes": ["Scrub cadence 1s per orb - final feel tuning"]},
    {"version": "0.1.0-beta.48", "date": "2026-11-12",
     "notes": ["Scrub cadence 0.4s per orb", "Version label restored bottom-right"]},
    {"version": "0.1.0-beta.47", "date": "2026-11-12",
     "notes": ["Clock box: centered time/day/week, regional long-date only", "Scrub cadence 1.4s per orb"]},
    {"version": "0.1.0-beta.46", "date": "2026-11-12",
     "notes": ["System clock box top-right with world timezone picker, regional date formats, day/week of year", "Hover scrub cadence to ~1 orb/sec"]},
    {"version": "0.1.0-beta.45", "date": "2026-11-11",
     "notes": ["Hover scrub cadence tuned to ~1.2 orbs/sec"]},
    {"version": "0.1.0-beta.44", "date": "2026-11-11",
     "notes": ["Hover scrub slowed further - 600ms cadence, 450ms glide per orb"]},
    {"version": "0.1.0-beta.43", "date": "2026-11-11",
     "notes": ["Hover scrub steps one orb at a time - no more skipping past targets"]},
    {"version": "0.1.0-beta.42", "date": "2026-11-11",
     "notes": ["Fixed dead hover-scrub - orb animation now uses a real Qt property", "Menu title raised above the orbs"]},
    {"version": "0.1.0-beta.41", "date": "2026-11-11",
     "notes": ["Hover-only orb scrub, click only opens focused orb", "Centered LOTUS title in menu mode", "Fixed dead chat - center_status survived reactor removal"]},
    {"version": "0.1.0-beta.40", "date": "2026-11-11",
     "notes": ["Fixed orb click crash - legacy nav buttons kept alive for revert"]},
    {"version": "0.1.0-beta.39", "date": "2026-11-11",
     "notes": ["Orb menu mode: dead-center hover-scrub orbs, click focused orb to open its panel"]},
    {"version": "0.1.0-beta.38", "date": "2026-11-11",
     "notes": ["Orb carousel centered lower like reference, cleaner label spacing"]},
    {"version": "0.1.0-beta.37", "date": "2026-11-11",
     "notes": ["Hover-scrub orb carousel, dead-center, labels under every orb, panels removed"]},
    {"version": "0.1.0-beta.36", "date": "2026-11-11",
     "notes": ["Orb carousel centered full-width; reactor panel removed"]},
    {"version": "0.1.0-beta.35", "date": "2026-11-11",
     "notes": ["Orb carousel: drag-scrub with mouse, star-dot centers, reactor removed for space"]},
    {"version": "0.1.0-beta.34", "date": "2026-11-11",
     "notes": ["Orb carousel fixed - full-width strip across the top of the content area"]},
    {"version": "0.1.0-beta.33", "date": "2026-11-11",
     "notes": ["Orb-style scrollable nav replaces left panel (test - easily reverted)"]},
    {"version": "0.1.0-beta.32", "date": "2026-11-11",
     "notes": ["Animated Lotus logo splash on launch", "Console-window flash on startup removed"]},
    {"version": "0.1.0-beta.31", "date": "2026-11-10",
     "notes": ["Update check now trusts the binary's baked version over the sidecar version.json"]},
    {"version": "0.1.0-beta.30", "date": "2026-11-10",
     "notes": ["Update popup auto-shows on launch again; Check for updates stays as backup"]},
    {"version": "0.1.0-beta.29", "date": "2026-11-10",
     "notes": ["Update button is now manual 'Check for updates' with latest-version / update-available popups"]},
    {"version": "0.1.0-beta.28", "date": "2026-11-10",
     "notes": ["Feedback button now ships with the developer contact address"]},
    {"version": "0.1.0-beta.27", "date": "2026-11-10",
     "notes": ["Patch notes panel + post-update popup",
               "Settings: feedback button (emails the developer)",
               "Mobile app prepared for TestFlight"]},
    {"version": "0.1.0-beta.26", "date": "2026-11-10",
     "notes": ["Usage metering - tokens + Lotus-Lab VM minutes",
               "Logs 'View' dropdown: Activity / My usage / Global minutes (dev builds)"]},
    {"version": "0.1.0-beta.25", "date": "2026-11-09",
     "notes": ["Auto-scan dropdown moved under the scan target selector"]},
    {"version": "0.1.0-beta.24", "date": "2026-11-09",
     "notes": ["Adaptive personality system + Personality section",
               "Scheduled file scanning (30m/1h/2h)"]},
    {"version": "0.1.0-beta.23", "date": "2026-11-09",
     "notes": ["Crash logging + 'Copy error report' button",
               "Streaming chat replies", "Test suite + backend seam"]},
    {"version": "0.1.0-beta.22", "date": "2026-11-09",
     "notes": ["Beta.zip is now runtime-only (exe + docs);",
               "source moved to the trusted-developers package"]},
    {"version": "0.1.0-beta.21", "date": "2026-11-09",
     "notes": ["Reverted fullscreen to instant toggle"]},
    {"version": "0.1.0-beta.20", "date": "2026-11-09",
     "notes": ["Fullscreen snapshot transition"]},
    {"version": "0.1.0-beta.19", "date": "2026-11-09",
     "notes": ["Fullscreen crossfade (replaced in beta.20/21)"]},
    {"version": "0.1.0-beta.18", "date": "2026-11-09",
     "notes": ["Smooth fullscreen transition animation"]},
    {"version": "0.1.0-beta.17", "date": "2026-11-09",
     "notes": ["Version label bottom-right of window",
               "Devbox VM + themes + multiline chat shipped to GitHub"]},
    {"version": "0.1.0-beta.16", "date": "2026-11-09",
     "notes": ["Version label added top-right"]},
    {"version": "0.1.0-beta.15", "date": "2026-11-09",
     "notes": ["Auto-growing multi-line chat box",
               "5 instant UI themes (purple/blue/red/pink/green)",
               "Run-on-startup toggle", "Fullscreen button",
               "Updater rework - hidden until needed, restart/relaunch choice, progress bar"]},
    {"version": "0.1.0-beta.14", "date": "2026-11-09",
     "notes": ["Dedicated 'Lotus-Lab' VirtualBox devbox + Devbox panel",
               "Autonomous staging/test/promote loop with lessons memory"]},
    {"version": "0.1.0-beta.13", "date": "2026-11-09",
     "notes": ["Widened clickable section panels toward the center",
               "Kept reactor/Matrix visual on the right"]},
]


def for_version(version: str) -> dict | None:
    v = version.lstrip("v")
    for r in RELEASES:
        if r["version"].lstrip("v") == v:
            return r
    return None


def unseen() -> dict | None:
    """Return the current release's notes if the user hasn't seen them yet."""
    from . import __version__
    seen = db.get_setting("last_seen_version", "")
    cur = __version__.lstrip("v")
    if seen == cur:
        return None
    return for_version(cur)


def mark_seen() -> None:
    from . import __version__
    db.set_setting("last_seen_version", __version__.lstrip("v"))

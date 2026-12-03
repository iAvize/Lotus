# Lotus — Project Guide for Claude

Lotus is Avize's (Amaury's) standalone cybersecurity AI assistant. It is a separate product from his Jarvis voice assistant and stays independent unless he explicitly asks to bridge them.

See `HANDOFF.md` (repo root) for the current state of the app and the next to-do list. This file holds the stable facts and the rules.

## What it is

- Windows-first desktop app (also macOS), public beta `0.1.0-beta.74` ("reactor"), channel `beta`.
- Python + PyQt6 UI, Gemini chat (user brings their own API key, prompted on first launch), local SQLite memory.
- Strictly text-chat. No voice unless Avize explicitly asks.
- Purpose: SOC analysis, AppSec, DevSecOps, secure coding help, malware awareness, security research.
- Source of truth: private GitHub repo `iAvize/Lotus`. Releases ship from GitHub Releases.
- Also an Expo/React Native iOS app in `mobile/` (separate version line, see HANDOFF.md).

## Stack

- `requirements.txt`: `PyQt6>=6.6,<7`, `google-genai>=2.8,<3`, `requests`, `psutil`, `ddgs`, `tzdata`, and on macOS only `pyobjc-framework-LocalAuthentication` (Touch ID).
- Python 3.11–3.14 preferred (the Mac venv is 3.14; the Windows CI build uses 3.12).
- Run from source: `python -m lotus` or `python run_lotus.py`. Windows: `Run-Lotus.bat`. macOS: `scripts/Run-Lotus.command`.
- Tests: `pytest tests/` (release integrity, insights, pinlock, cloudsync, UI smoke). Compile check: `python scripts/check.py`.

## Repo map

```
run_lotus.py            PyInstaller entry point (calls lotus.app.main)
version.json            version, codename, channel, repo, platforms
lotus/
  __init__.py           __version__, APP_NAME (must match version.json)
  app.py                QApplication entry: crashlog, pending-update gate, splash, MainWindow, first-run SetupDialog
  ai.py                 Gemini layer: chat, streaming, remember:/forget commands, web-search intent (ddgs), devbox tool prompt, model ladder
  db.py                 SQLite (memories, messages, requests, logs, scans, settings, experiments/lessons)
  config.py             paths, API key + GitHub token storage, settings; data root differs for frozen macOS app
  scanner.py            file triage + quarantine, code-pattern scanning
  github.py             GitHub repo snapshot download + scan
  updater.py            GitHub Releases check, download, staged self-update (Windows .bat / macOS .sh)
  devbox.py             Lotus-Lab bridge (VirtualBox VM or local mode); staging_*/devbox_* tools
  audit.py              Project Audit (scan + AI findings + reviewable patches). Pro seam: audit.pro_enabled()
  privacy.py            Privacy Sweep (breach check, data-broker opt-out tracking, mailto removal drafts)
  insights.py           Dashboard/Alerts/Protected-files facts from local data only (scans, logs, settings, quarantine); never invents numbers
  account.py            optional Lotus account: Firebase Auth email/password + Firestore over REST (requests); session in config/account.json
  cloudsync.py          account sync (settings, personality, memories, device list), newest-wins, cloud wins on a device's first sync
  touchid.py            macOS Touch ID unlock (PyObjC LocalAuthentication) on top of the PIN; unavailable -> PIN only
  pinlock.py            optional desktop PIN: PBKDF2 hashes + recovery code in config/pin.json (git-ignored, never synced), attempt back-off, idle minutes
  personality.py        adaptive voice profile (5 traits, bounded drift), injected into chat prompts
  usage.py              token + VM-minute metering (display only, never blocks)
  changelog.py          RELEASES list (patch notes), drives the post-update popup
  report.py             crash report relay + feedback mailto
  crashlog.py           global excepthook, memory/lotus-error.log
  startup.py            run-at-login (Windows HKCU Run key, macOS LaunchAgent)
  platform_info.py      read-only host facts
  assets/               lotus.ico, lotus.png, lotus.icns
  ui/
    main_window.py      MainWindow: frame, _run_bg job pump, _register_section, theme switch, settings, updater UI
    shell.py            Backdrop, Sidebar (grouped nav + Lotus-Lab/version/update card), TopBar (drag bar), CommandBar (Cmd/Ctrl+K), AlertBell
    pages/              one module per section (dashboard, ask, scan, protected, alerts, logs, devbox, audit, privacy, personality, patchnotes, report); base.Page
    icons.py            SVG line icons recolored per theme
    theme.py            navy BASE tokens + 6 accent palettes + QSS template (stylesheet())
    widgets.py          ReactorWidget (splash)
    clockbox.py         top-bar clock + timezone dropdown
    splash.py           animated launch splash
    onboarding.py       first-run welcome flow (key, protection, accent, optional PIN); shown once on a fresh install
    lock.py             lock screen, set-PIN dialog with recovery code, verify-PIN dialog
    setup_dialog.py     Gemini key dialog for existing installs that still have no key
    settings_dialog.py  keys, theme picker, startup toggle, report/feedback
cloud/                  Firebase config for accounts: firestore.rules (users read/write only /users/{uid}), auth provider; deploy: cd cloud && firebase deploy --only firestore,auth
scripts/                setup_*.{ps1,bat,sh}, Run-Lotus.*, check.py, build_beta_zip.py, build_trusted_source.py, lotus_beta_{win,mac}.spec
tests/                  test_release_integrity, test_insights, test_pinlock, test_cloudsync, test_ui_smoke
docs/ROADMAP.md         deferred items and reasons
.github/workflows/windows-beta.yml   builds Windows exe + zip and uploads to a release
mobile/                 Expo app (src/App.tsx, theme.ts, security.ts, gemini.ts, store.ts, personality.ts, patchNotes.ts)
```

Local-only folders that are NOT source: `.venv/`, `build/`, `dist/`, `memory/`, `config/`, `.pytest_cache/`, `__pycache__/`, `mobile/node_modules/`, `mobile/ios/`, `mobile/dist-*`.

## The Lotus-Lab (`lotus/devbox.py`)

A host-to-VM bridge to a dedicated VirtualBox sandbox VM where Lotus experiments on its own code.

1. `devbox.sync()` mirrors the source into a staging copy (never `config/`, `memory/`, `.venv/`).
2. The guest (or local mode on hosts without the VM, e.g. macOS) runs it there.
3. Lotus edits staging through its `staging_*` / `devbox_*` Gemini tools and validates with `devbox_test`.
4. `promote_changes` copies validated diffs into the official source with `.bak` backups.

Every run/edit/promote is recorded in the `experiments` table; `lessons` memories get injected back into prompts. `devbox_auto_promote=off` requires manual promotion. CLI: `python -m lotus.devbox status|boot|sync|test|run|diff|promote|snapshot|revert`. Staging lives at `D:\Lotus-Lab\share\staging` (Windows) or `~/Lotus-Lab/share/staging` (macOS/Linux); `LOTUS_DEVBOX_DIR` overrides.

The Lotus-Lab VM belongs to Lotus alone. Jarvis has a different SOC sandbox (`Lotus-Workbench`). Never wire them together. `config/devbox.json` holds the guest login and is git-ignored forever.

## Rules

1. **Secrets.** Never commit, print or read into chat `config/api_keys.json`, `config/devbox.json`, `config/pin.json`, `config/account.json`, `.env`, or anything under `memory/`. Do not open those files unless Avize asks.
2. **Scanner safety.** The scanner quarantines (to `memory/quarantine/`), never deletes. Never add silent deletion. Read-only system info checks are fine; OS-level changes need explicit permission in the UI flow.
3. **Versioning.** Bump `version.json` and `lotus/__init__.py` together for any beta change, and add a `changelog.RELEASES` entry. `tests/test_release_integrity.py` fails if the two version files drift. After editing Python run `python scripts/check.py`.
4. **Releases.** Windows: `python scripts/build_beta_zip.py`. macOS: same script with `--mac`. GitHub releases must be published as "Latest", never prerelease, because the in-app updater only sees Latest. Publishing a release automatically runs the Windows build workflow, which attaches the exe/zip. The macOS updater unpacks with `ditto` (zipfile breaks the .app); never switch it back. Release tag = `version.json` version (for example `v0.1.0-beta.71`).
5. **Sync rule (Avize cares about this deeply).** After ANY shipped change, every copy must be in sync and the report must say which ones updated: the repo `iAvize/Lotus`; Windows `C:\Users\akaAv\Lotus Source` and `C:\Users\akaAv\Lotus Beta` plus the mirrors in `C:\Users\akaAv\Downloads\Lotus Source` / `Downloads\Lotus Beta` (exclude .venv, build, dist, memory, config, *.pyc, secrets); macOS `~/Lotus Source`; the rebuilt `Lotus Beta.exe`; and the GitHub release.
6. **Platforms.** Windows and macOS are the supported beta platforms. Don't break other OSes, never claim support for them. macOS: the updater swaps the `.app` via a staged POSIX script, run-at-login is a per-user LaunchAgent, the devbox falls back to local mode, source lives at `~/Lotus Source` (Downloads is TCC-protected for launchd), and a frozen app keeps data in `~/Library/Application Support/Lotus`.
7. **Navigation.** New app sections are `Page` subclasses in `lotus/ui/pages/` and must be registered with `MainWindow._register_section(key, title, page, group, icon_name)`. The sidebar is built from the registered sections, so registering is what makes a section appear. No hard-coded colours in pages: add a key to `theme.BASE`/`ACCENTS`.
8. **Personality scope.** Personality applies to conversation only. Scan results, threat alerts, quarantine reports and update dialogs always use fixed professional text.
9. **Scope discipline.** Text-chat only; separate from Jarvis and the Herdr SOC/Cirrus team. Roadmap items (multi-AI fallback providers, automatic PRs/vulnerability rewrites, VM sandbox execution, enterprise tiers, voice, plugins) are roadmap. Don't build them unless asked. Note the redesign Avize is planning is a UI/design change, not one of these.

## How to work with Avize

- If a request is unclear, ask instead of guessing, unless he explicitly says to figure it out.
- Work on project files freely, but only make the changes he asks for. If something outside the request turns up, tell him first and wait for confirmation.
- Test code yourself; don't wait on Devin. He takes things to Devin when he wants them tested.
- Pull from the GitHub repo when he has changed things on other platforms. Pull, commit and push to his repos is pre-approved.
- Keep changes small, testable and clearly documented.
- One chat/session per project. Keep Lotus and Jarvis separate.

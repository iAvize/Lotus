"""Desktop PIN lock.

The PIN locks the Lotus window; it does not encrypt data on disk. Only salted
PBKDF2 hashes are stored, in config/pin.json (git-ignored, machine-local,
never synced). A one-time recovery code, shown when the PIN is set, is the
only in-app way back in after a forgotten PIN.

Wrong attempts are counted on disk (so restarting Lotus doesn't reset them);
from the 5th miss on, each one adds a growing wait (30 s, 60 s, ... 15 min).
"""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import time
from pathlib import Path

from . import config, db

PIN_FILE: Path = config.CONFIG_DIR / "pin.json"
MIN_LEN, MAX_LEN = 4, 8
FREE_ATTEMPTS = 4
IDLE_CHOICES = (0, 5, 10, 15, 30, 60)    # minutes; 0 = only lock at launch
DEFAULT_IDLE_MIN = 10
_ITERATIONS = 240_000
_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"   # no 0/O/1/I


# ── Storage ─────────────────────────────────────────────────────────────────
def _load() -> dict:
    try:
        return json.loads(PIN_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save(data: dict) -> None:
    PIN_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = PIN_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    tmp.replace(PIN_FILE)


def _hash(secret: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", secret.encode(), bytes.fromhex(salt), _ITERATIONS).hex()


def _record(secret: str) -> dict:
    salt = secrets.token_hex(16)
    return {"salt": salt, "hash": _hash(secret, salt)}


def _matches(secret: str, rec: dict | None) -> bool:
    if not rec or "salt" not in rec or "hash" not in rec:
        return False
    return hmac.compare_digest(_hash(secret, rec["salt"]), rec["hash"])


def _norm_code(code: str) -> str:
    return "".join(ch for ch in code.upper() if ch.isalnum())


# ── Public API ──────────────────────────────────────────────────────────────
def is_enabled() -> bool:
    return bool(_load().get("pin"))


def valid_pin(pin: str) -> str:
    """'' when the PIN is acceptable, else a reason to show the user."""
    if not pin.isdigit():
        return "Use digits only."
    if not MIN_LEN <= len(pin) <= MAX_LEN:
        return f"Use {MIN_LEN} to {MAX_LEN} digits."
    if len(set(pin)) == 1 or pin in "0123456789" or pin in "9876543210":
        return "That PIN is too easy to guess."
    return ""


def new_recovery_code() -> str:
    raw = "".join(secrets.choice(_CODE_ALPHABET) for _ in range(16))
    return "-".join(raw[i:i + 4] for i in range(0, 16, 4))


def set_pin(pin: str) -> str:
    """Set (or replace) the PIN. Returns the new recovery code, which is
    shown once and never stored in readable form."""
    problem = valid_pin(pin)
    if problem:
        raise ValueError(problem)
    code = new_recovery_code()
    data = _load()
    data.update({"pin": _record(pin), "recovery": _record(_norm_code(code)),
                 "failures": 0, "locked_until": 0, "set_at": int(time.time())})
    data.setdefault("idle_min", DEFAULT_IDLE_MIN)
    _save(data)
    db.log("info", "pinlock", "PIN set")
    return code


def clear_pin() -> None:
    data = _load()
    idle = data.get("idle_min", DEFAULT_IDLE_MIN)
    _save({"idle_min": idle})
    db.log("info", "pinlock", "PIN turned off")


def touch_id_enabled() -> bool:
    """Touch ID unlock is on (macOS). Only meaningful while a PIN is set."""
    data = _load()
    return bool(data.get("pin")) and bool(data.get("touch_id"))


def set_touch_id(on: bool) -> None:
    data = _load()
    if not data.get("pin"):
        return
    data["touch_id"] = bool(on)
    _save(data)
    db.log("info", "pinlock", f"Touch ID unlock turned {'on' if on else 'off'}")


def touch_id_unlocked() -> None:
    """A successful Touch ID unlock clears failed-PIN back-off, like a right PIN."""
    _attempt(True, "Touch ID")


def wait_seconds() -> int:
    """Seconds before another attempt is allowed (0 = try now)."""
    return max(0, int(_load().get("locked_until", 0) - time.time()))


def _attempt(ok: bool, what: str) -> bool:
    data = _load()
    if ok:
        data["failures"], data["locked_until"] = 0, 0
    else:
        data["failures"] = int(data.get("failures", 0)) + 1
        extra = data["failures"] - FREE_ATTEMPTS
        if extra > 0:
            data["locked_until"] = time.time() + min(900, 30 * 2 ** (extra - 1))
        db.log("warning", "pinlock", f"wrong {what} (attempt {data['failures']})")
    _save(data)
    return ok


def check_pin(pin: str) -> bool:
    if wait_seconds():
        return False
    return _attempt(_matches(pin, _load().get("pin")), "PIN")


def use_recovery_code(code: str) -> bool:
    """A correct code clears the PIN (the user then sets a new one)."""
    if wait_seconds():
        return False
    ok = _attempt(_matches(_norm_code(code), _load().get("recovery")), "recovery code")
    if ok:
        clear_pin()
        db.log("info", "pinlock", "PIN cleared with the recovery code")
    return ok


def failures() -> int:
    return int(_load().get("failures", 0))


def idle_minutes() -> int:
    try:
        return int(_load().get("idle_min", DEFAULT_IDLE_MIN))
    except Exception:
        return DEFAULT_IDLE_MIN


def set_idle_minutes(minutes: int) -> None:
    data = _load()
    data["idle_min"] = int(minutes)
    _save(data)

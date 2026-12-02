"""Optional Lotus account (Firebase Auth email/password, free Spark plan).

Talks to the Firebase REST APIs with `requests`; no Firebase SDK needed.
The web API key below is a public project identifier (Firebase web keys are
meant to ship in clients); access is enforced by Firestore security rules
in cloud/firestore.rules: a user can only touch /users/{their uid}.

The session (uid, email, refresh token) lives in config/account.json, which
is git-ignored, machine-local and never synced or logged. Signing out only
deletes that file; local data stays.
"""
from __future__ import annotations

import json
import os
import platform
import sys
import threading
import time
from pathlib import Path

import requests

from . import __version__, config, db

PROJECT_ID = "lotus-updates"
API_KEY = "AIzaSyBXE8i4-oKlncRmsgjoW_pnlfQlFQ-HiJc"   # public web key, not a secret
ACCOUNT_FILE: Path = config.CONFIG_DIR / "account.json"
TIMEOUT = 20
MIN_PASSWORD = 8

_AUTH = "https://identitytoolkit.googleapis.com/v1/accounts"
_TOKEN = "https://securetoken.googleapis.com/v1/token"
DOC_ROOT = f"projects/{PROJECT_ID}/databases/(default)/documents"
_FS = f"https://firestore.googleapis.com/v1/{DOC_ROOT}"
_lock = threading.RLock()

_FRIENDLY = {
    "EMAIL_EXISTS": "An account with that email already exists. Sign in instead.",
    "EMAIL_NOT_FOUND": "Wrong email or password.",
    "INVALID_PASSWORD": "Wrong email or password.",
    "INVALID_LOGIN_CREDENTIALS": "Wrong email or password.",
    "INVALID_EMAIL": "That email address doesn't look right.",
    "MISSING_PASSWORD": "Enter a password.",
    "WEAK_PASSWORD": f"Use a password of at least {MIN_PASSWORD} characters.",
    "TOO_MANY_ATTEMPTS_TRY_LATER": "Too many attempts. Wait a few minutes and try again.",
    "USER_DISABLED": "This account has been disabled.",
    "CREDENTIAL_TOO_OLD_LOGIN_AGAIN": "Please enter your password again.",
    "TOKEN_EXPIRED": "Your sign-in expired. Sign in again.",
    "INVALID_REFRESH_TOKEN": "Your sign-in expired. Sign in again.",
    "USER_NOT_FOUND": "This account no longer exists. Sign in again.",
}


class AccountError(RuntimeError):
    """A user-facing account problem (wrong password, offline, ...)."""


class SignedOut(AccountError):
    pass


# ── Session file ────────────────────────────────────────────────────────────
def _load() -> dict:
    try:
        return json.loads(ACCOUNT_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save(data: dict) -> None:
    ACCOUNT_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = ACCOUNT_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    tmp.replace(ACCOUNT_FILE)


def current() -> dict | None:
    """{'uid', 'email'} when signed in, else None. No network."""
    data = _load()
    if data.get("uid") and data.get("refresh_token"):
        return {"uid": data["uid"], "email": data.get("email", "")}
    return None


def is_signed_in() -> bool:
    return current() is not None


# ── HTTP ────────────────────────────────────────────────────────────────────
def _error_text(resp: requests.Response) -> str:
    try:
        err = resp.json().get("error", {})
        message = err.get("message", "") if isinstance(err, dict) else str(err)
    except Exception:
        message = ""
    code = message.split(" ")[0].split(":")[0].strip()
    if code in _FRIENDLY:
        return _FRIENDLY[code]
    if resp.status_code == 403:
        return "Lotus Cloud refused that request."
    return f"Lotus Cloud error ({resp.status_code}). Try again later."


def _post(url: str, **kw) -> dict:
    try:
        resp = requests.post(url, timeout=TIMEOUT, **kw)
    except requests.RequestException as exc:
        raise AccountError("Couldn't reach Lotus Cloud. Check your internet connection.") from exc
    if not resp.ok:
        raise AccountError(_error_text(resp))
    return resp.json() if resp.content else {}


def _store_tokens(payload: dict, email: str | None = None) -> dict:
    data = _load()
    data.update({
        "uid": payload.get("localId") or payload.get("user_id") or data.get("uid"),
        "email": email or payload.get("email") or data.get("email", ""),
        "id_token": payload.get("idToken") or payload.get("id_token"),
        "refresh_token": payload.get("refreshToken") or payload.get("refresh_token"),
        "expires_at": time.time() + int(payload.get("expiresIn") or payload.get("expires_in") or 3600) - 120,
    })
    _save(data)
    return data


# ── Auth ────────────────────────────────────────────────────────────────────
def _check_input(email: str, password: str) -> tuple[str, str]:
    email = email.strip()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise AccountError(_FRIENDLY["INVALID_EMAIL"])
    if len(password) < MIN_PASSWORD:
        raise AccountError(_FRIENDLY["WEAK_PASSWORD"])
    return email, password


def sign_up(email: str, password: str) -> dict:
    email, password = _check_input(email, password)
    with _lock:
        payload = _post(f"{_AUTH}:signUp?key={API_KEY}",
                        json={"email": email, "password": password, "returnSecureToken": True})
        data = _store_tokens(payload, email)
    db.log("info", "account", "account created")
    try:
        _post(f"{_AUTH}:sendOobCode?key={API_KEY}",
              json={"requestType": "VERIFY_EMAIL", "idToken": data["id_token"]})
    except AccountError:
        pass  # verification mail is a courtesy; the account works without it
    return current()


def sign_in(email: str, password: str) -> dict:
    email = email.strip()
    if not email or not password:
        raise AccountError("Enter your email and password.")
    with _lock:
        payload = _post(f"{_AUTH}:signInWithPassword?key={API_KEY}",
                        json={"email": email, "password": password, "returnSecureToken": True})
        _store_tokens(payload, email)
    db.log("info", "account", "signed in")
    return current()


def send_password_reset(email: str) -> None:
    email = email.strip()
    if "@" not in email:
        raise AccountError(_FRIENDLY["INVALID_EMAIL"])
    try:
        _post(f"{_AUTH}:sendOobCode?key={API_KEY}", json={"requestType": "PASSWORD_RESET", "email": email})
    except AccountError as exc:
        if "Wrong email" not in str(exc):
            raise  # don't reveal whether an address has an account


def sign_out() -> None:
    with _lock:
        try:
            ACCOUNT_FILE.unlink()
        except FileNotFoundError:
            pass
    db.log("info", "account", "signed out")


def id_token() -> str:
    """A valid ID token, refreshed when it is about to expire."""
    with _lock:
        data = _load()
        if not data.get("refresh_token"):
            raise SignedOut("You're signed out.")
        if data.get("id_token") and time.time() < float(data.get("expires_at", 0)):
            return data["id_token"]
        try:
            payload = _post(f"{_TOKEN}?key={API_KEY}",
                            data={"grant_type": "refresh_token", "refresh_token": data["refresh_token"]})
        except AccountError as exc:
            if "expired" in str(exc) or "no longer exists" in str(exc) or "disabled" in str(exc):
                sign_out()
                raise SignedOut(str(exc)) from exc
            raise
        return _store_tokens(payload)["id_token"]


def email_verified() -> bool:
    try:
        users = _post(f"{_AUTH}:lookup?key={API_KEY}", json={"idToken": id_token()}).get("users", [])
        return bool(users and users[0].get("emailVerified"))
    except AccountError:
        return False


def delete_account(password: str) -> None:
    """Delete everything stored under the account, then the account itself.
    Needs the password again (Firebase wants a recent sign-in). Local data
    on this computer is kept."""
    me = current()
    if not me:
        raise SignedOut("You're signed out.")
    sign_in(me["email"], password)
    uid = me["uid"]
    for sub in ("memories", "devices", "state"):
        for doc in list_docs(f"users/{uid}/{sub}"):
            fs_delete(doc["_path"])
    fs_delete(f"users/{uid}")
    _post(f"{_AUTH}:delete?key={API_KEY}", json={"idToken": id_token()})
    sign_out()
    db.log("info", "account", "account deleted")


# ── Firestore REST ──────────────────────────────────────────────────────────
def _encode(value):
    if isinstance(value, bool):
        return {"booleanValue": value}
    if isinstance(value, int):
        return {"integerValue": str(value)}
    if isinstance(value, float):
        return {"doubleValue": value}
    if value is None:
        return {"nullValue": None}
    if isinstance(value, dict):
        return {"mapValue": {"fields": {k: _encode(v) for k, v in value.items()}}}
    if isinstance(value, (list, tuple)):
        return {"arrayValue": {"values": [_encode(v) for v in value]}}
    return {"stringValue": str(value)}


def _decode(value: dict):
    if "stringValue" in value:
        return value["stringValue"]
    if "booleanValue" in value:
        return value["booleanValue"]
    if "integerValue" in value:
        return int(value["integerValue"])
    if "doubleValue" in value:
        return float(value["doubleValue"])
    if "timestampValue" in value:
        return value["timestampValue"]
    if "mapValue" in value:
        return {k: _decode(v) for k, v in value["mapValue"].get("fields", {}).items()}
    if "arrayValue" in value:
        return [_decode(v) for v in value["arrayValue"].get("values", [])]
    return None


def to_fields(data: dict) -> dict:
    return {k: _encode(v) for k, v in data.items()}


def from_doc(doc: dict) -> dict:
    out = {k: _decode(v) for k, v in doc.get("fields", {}).items()}
    out["_path"] = doc.get("name", "").split("/documents/", 1)[-1]
    return out


def _fs(method: str, url: str, **kw) -> requests.Response:
    headers = {"Authorization": f"Bearer {id_token()}"}
    try:
        resp = requests.request(method, url, headers=headers, timeout=TIMEOUT, **kw)
    except requests.RequestException as exc:
        raise AccountError("Couldn't reach Lotus Cloud. Check your internet connection.") from exc
    if resp.status_code == 404 and method == "GET":
        return resp
    if not resp.ok:
        raise AccountError(_error_text(resp))
    return resp


def fs_get(path: str) -> dict | None:
    resp = _fs("GET", f"{_FS}/{path}")
    return None if resp.status_code == 404 else from_doc(resp.json())


def fs_set(path: str, data: dict) -> None:
    _fs("PATCH", f"{_FS}/{path}", json={"fields": to_fields(data)})


def fs_delete(path: str) -> None:
    _fs("DELETE", f"{_FS}/{path}")


def list_docs(path: str) -> list[dict]:
    docs, token = [], ""
    while True:
        params = {"pageSize": 300}
        if token:
            params["pageToken"] = token
        resp = _fs("GET", f"{_FS}/{path}", params=params)
        if resp.status_code == 404:
            return docs
        body = resp.json()
        docs.extend(from_doc(d) for d in body.get("documents", []))
        token = body.get("nextPageToken", "")
        if not token:
            return docs


def fs_commit(updates: list[tuple[str, dict]]) -> None:
    """Write many documents (500 per request, Firestore's limit)."""
    for start in range(0, len(updates), 500):
        writes = [{"update": {"name": f"{DOC_ROOT}/{path}", "fields": to_fields(data)}}
                  for path, data in updates[start:start + 500]]
        _fs("POST", f"{_FS}:commit", json={"writes": writes})


# ── This device ─────────────────────────────────────────────────────────────
def device_info() -> dict:
    from . import usage
    plat = {"darwin": "macOS", "win32": "Windows"}.get(sys.platform, platform.system() or sys.platform)
    name = (platform.node() or "This computer").removesuffix(".local")
    return {"id": f"desktop-{usage.install_id()}", "name": name[:120], "platform": f"{plat} {platform.release()}"[:60],
            "kind": "desktop", "app_version": __version__}

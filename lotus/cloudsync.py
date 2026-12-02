"""Sync for the optional Lotus account: settings, personality, memories and
the device list, stored under /users/{uid} in Firestore (plain documents,
protected by the security rules in cloud/firestore.rules).

On a device's first sync with an account, the cloud copy of settings and
personality wins (a fresh install's defaults are "new" but not wanted).
After that, the newest change wins, per item:
- settings (accent colour, auto-scan interval): local edits are detected by
  comparing with the values seen at the last sync;
- personality: its own updated_at;
- memories: per category/key, the later of updated / deleted_at, so a delete
  on one device removes the memory everywhere.

Never synced: API keys, GitHub token, PIN, chat history, scans, logs,
quarantine, Lotus-Lab data.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone

from . import account, config, db, personality

SNAPSHOT_KEY = "sync_settings_snapshot"
UPDATED_KEY = "sync_settings_updated"
LAST_SYNC_KEY = "sync_last"
UID_KEY = "sync_uid"
MAX_VALUE = 8000


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _later(a: str, b: str) -> bool:
    """True if timestamp a is strictly newer than b ('' = never)."""
    return (a or "") > (b or "")


def memory_id(category: str, key: str) -> str:
    return hashlib.sha256(f"{category}\x00{key}".encode()).hexdigest()[:32]


# ── Settings ────────────────────────────────────────────────────────────────
def local_settings() -> dict:
    return {
        "ui_theme": config.get_setting("ui_theme") or "",
        "scan_interval_min": int(db.get_setting("scan_interval_min", "0") or 0),
    }


def _settings_stamp(values: dict) -> str:
    """When local settings last changed (now, if they differ from the snapshot)."""
    snap = db.get_setting(SNAPSHOT_KEY, "")
    if snap != json.dumps(values, sort_keys=True):
        db.set_setting(SNAPSHOT_KEY, json.dumps(values, sort_keys=True))
        db.set_setting(UPDATED_KEY, _now())
    return db.get_setting(UPDATED_KEY, "")


def _sync_settings(uid: str, result: dict, first: bool) -> None:
    values = local_settings()
    local_ts = _settings_stamp(values)
    remote = account.fs_get(f"users/{uid}/state/settings")
    remote_vals = (remote or {}).get("values") or {}
    if remote and (first or _later(remote.get("updated", ""), local_ts)):
        pulled = {k: remote_vals[k] for k in values if k in remote_vals and remote_vals[k] != values[k]}
        db.set_setting(SNAPSHOT_KEY, json.dumps({**values, **pulled}, sort_keys=True))
        db.set_setting(UPDATED_KEY, remote["updated"])
        result["settings_pulled"] = pulled   # the UI applies these (theme, scan timer)
    elif not remote or remote_vals != values:
        account.fs_set(f"users/{uid}/state/settings", {"values": values, "updated": local_ts or _now()})
        result["settings_pushed"] = True


# ── Personality ─────────────────────────────────────────────────────────────
def _sync_personality(uid: str, result: dict, first: bool) -> None:
    local = personality.get()
    remote = account.fs_get(f"users/{uid}/state/personality")
    remote_traits = json.loads((remote or {}).get("traits") or "{}")
    same = bool(remote) and remote_traits == local["traits"] and remote.get("notes", "") == local["notes"]
    if same:
        return
    if remote and (first or _later(remote.get("updated", ""), local["updated_at"])):
        traits = remote_traits
        personality.import_state(traits, remote.get("notes", ""), remote["updated"])
        result["personality"] = "pulled"
    elif not remote or _later(local["updated_at"], remote.get("updated", "")):
        account.fs_set(f"users/{uid}/state/personality", {
            "traits": json.dumps(local["traits"]), "notes": local["notes"][:4000],
            "updated": local["updated_at"] or _now()})
        result["personality"] = "pushed"


# ── Memories ────────────────────────────────────────────────────────────────
def _stamp(row: dict) -> str:
    return max(row.get("updated") or "", row.get("deleted_at") or "")


def _sync_memories(uid: str, result: dict) -> None:
    local = {(r["category"], r["key"]): r for r in db.all_memories_for_sync()}
    remote = {(d.get("category", ""), d.get("key", "")): d
              for d in account.list_docs(f"users/{uid}/memories")}
    pulled = pushed = 0
    to_push: list[tuple[str, dict]] = []
    restamp: list[tuple[tuple[str, str], dict, str]] = []
    for ident in set(local) | set(remote):
        mine, theirs = local.get(ident), remote.get(ident)
        if theirs and (not mine or _later(theirs.get("updated", ""), _stamp(mine))):
            db.put_memory(ident[0], ident[1], theirs.get("value", ""), theirs.get("updated", ""),
                          bool(theirs.get("deleted")))
            pulled += 1
        elif mine and (not theirs or _later(_stamp(mine), theirs.get("updated", ""))):
            if len(mine["value"]) > MAX_VALUE or len(ident[1]) > 200 or len(ident[0]) > 64:
                db.log("warning", "sync", f"memory {ident[0]}/{ident[1][:40]} is too large to sync")
                continue
            stamp = _stamp(mine) or _now()
            to_push.append((f"users/{uid}/memories/{memory_id(*ident)}", {
                "category": ident[0], "key": ident[1], "value": mine["value"],
                "updated": stamp, "deleted": bool(mine["deleted"])}))
            if not _stamp(mine):  # built-in memories have no time yet: record the one we sent
                restamp.append((ident, mine, stamp))
            pushed += 1
    if to_push:
        account.fs_commit(to_push)
        for ident, mine, stamp in restamp:
            db.put_memory(ident[0], ident[1], mine["value"], stamp, bool(mine["deleted"]))
    result["memories_pulled"], result["memories_pushed"] = pulled, pushed


# ── Devices ─────────────────────────────────────────────────────────────────
def _touch_device(uid: str) -> None:
    info = account.device_info()
    path = f"users/{uid}/devices/{info.pop('id')}"
    existing = account.fs_get(path)
    account.fs_set(path, {**info, "last_seen": _now(),
                          "created": (existing or {}).get("created") or _now()})


def devices() -> list[dict]:
    me = account.current()
    if not me:
        return []
    this_id = account.device_info()["id"]
    out = []
    for doc in account.list_docs(f"users/{me['uid']}/devices"):
        doc["id"] = doc["_path"].rsplit("/", 1)[-1]
        doc["this_device"] = doc["id"] == this_id
        out.append(doc)
    out.sort(key=lambda d: (not d["this_device"], d.get("last_seen", "")), reverse=False)
    return out


def forget_device(device_id: str) -> None:
    me = account.current()
    if me:
        account.fs_delete(f"users/{me['uid']}/devices/{device_id}")


# ── Entry point ─────────────────────────────────────────────────────────────
def sync() -> dict:
    """One full sync. Run it off the UI thread. Returns a summary; any
    'settings_pulled' values must be applied by the caller on the UI thread."""
    me = account.current()
    if not me:
        raise account.SignedOut("You're signed out.")
    uid = me["uid"]
    result: dict = {}
    profile = account.fs_get(f"users/{uid}")
    account.fs_set(f"users/{uid}", {"email": me["email"],
                                    "created": (profile or {}).get("created") or _now(), "updated": _now()})
    first = db.get_setting(UID_KEY, "") != uid
    _touch_device(uid)
    _sync_settings(uid, result, first)
    _sync_personality(uid, result, first)
    _sync_memories(uid, result)
    db.set_setting(UID_KEY, uid)
    db.set_setting(LAST_SYNC_KEY, _now())
    db.log("info", "sync", "account sync: " + json.dumps(
        {k: v for k, v in result.items() if k != "settings_pulled"}))
    return result


def last_sync() -> str:
    return db.get_setting(LAST_SYNC_KEY, "")

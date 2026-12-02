"""Account + sync logic against an in-memory stand-in for Firebase (no
network): two "devices" with separate local databases converge."""
import json
import time

import pytest


class FakeCloud:
    def __init__(self):
        self.docs: dict[str, dict] = {}

    def get(self, path):
        doc = self.docs.get(path)
        return {**doc, "_path": path} if doc is not None else None

    def set(self, path, data):
        self.docs[path] = json.loads(json.dumps(data))

    def delete(self, path):
        self.docs.pop(path, None)

    def list(self, path):
        depth = path.count("/") + 1
        return [{**d, "_path": p} for p, d in sorted(self.docs.items())
                if p.startswith(path + "/") and p.count("/") == depth]

    def commit(self, updates):
        for path, data in updates:
            self.set(path, data)


@pytest.fixture()
def world(tmp_path, monkeypatch):
    from lotus import account, cloudsync, config, db, personality
    cloud = FakeCloud()
    settings: dict[str, dict] = {"A": {}, "B": {}}
    state = {"dev": "A"}
    monkeypatch.setattr(account, "fs_get", cloud.get)
    monkeypatch.setattr(account, "fs_set", cloud.set)
    monkeypatch.setattr(account, "fs_delete", cloud.delete)
    monkeypatch.setattr(account, "list_docs", cloud.list)
    monkeypatch.setattr(account, "fs_commit", cloud.commit)
    monkeypatch.setattr(account, "current", lambda: {"uid": "u1", "email": "a@example.com"})
    monkeypatch.setattr(account, "device_info", lambda: {
        "id": f"desktop-{state['dev']}", "name": state["dev"], "platform": "test", "kind": "desktop",
        "app_version": "x"})
    monkeypatch.setattr(config, "get_setting", lambda k, d="": settings[state["dev"]].get(k, d))
    monkeypatch.setattr(config, "save_setting", lambda k, v: settings[state["dev"]].__setitem__(k, v))

    def use(dev):
        state["dev"] = dev
        monkeypatch.setenv("LOTUS_DB_DIR", str(tmp_path / dev))
        (tmp_path / dev).mkdir(exist_ok=True)

    use("A")
    return cloudsync, db, personality, settings, use, cloud


def test_memories_settings_and_devices_converge(world):
    cloudsync, db, personality, settings, use, cloud = world
    use("A")
    db.add_memory("preferences", "editor", "vim")
    settings["A"]["ui_theme"] = "blue"
    res = cloudsync.sync()
    assert res["settings_pushed"] and res["memories_pushed"] >= 1

    use("B")
    res = cloudsync.sync()
    assert res["settings_pulled"] == {"ui_theme": "blue"}
    assert any(m["key"] == "editor" and m["value"] == "vim" for m in db.list_memories())

    time.sleep(1.1)                       # timestamps have 1 s resolution
    db.delete_memory("preferences", "editor")
    cloudsync.sync()
    use("A")
    cloudsync.sync()
    assert not any(m["key"] == "editor" for m in db.list_memories())

    devices = cloudsync.devices()
    assert {d["id"] for d in devices} == {"desktop-A", "desktop-B"}
    assert devices[0]["this_device"] and devices[0]["id"] == "desktop-A"
    assert not any("api" in p or "pin" in p for p in cloud.docs)   # secrets never uploaded


def test_personality_newest_wins_without_ping_pong(world):
    cloudsync, db, personality, settings, use, cloud = world
    use("A")
    personality.get()
    time.sleep(1.1)
    personality.set_trait("humor", 0.9)
    assert cloudsync.sync()["personality"] == "pushed"
    use("B")
    personality.get()
    assert cloudsync.sync()["personality"] == "pulled"
    assert personality.get()["traits"]["humor"] == pytest.approx(0.9)
    assert "personality" not in cloudsync.sync()   # already in step: nothing to do


def test_sign_in_errors_and_session(tmp_path, monkeypatch):
    monkeypatch.setenv("LOTUS_DB_DIR", str(tmp_path))
    from lotus import account

    class Resp:
        def __init__(self, status, body):
            self.status_code, self._body = status, body
            self.ok = status < 400
            self.content = json.dumps(body).encode()

        def json(self):
            return self._body

    monkeypatch.setattr(account, "ACCOUNT_FILE", tmp_path / "account.json")
    calls = []

    def fake_post(url, **kw):
        calls.append(url)
        if "signInWithPassword" in url:
            if kw["json"]["password"] != "correct-horse":
                return Resp(400, {"error": {"message": "INVALID_LOGIN_CREDENTIALS"}})
            return Resp(200, {"localId": "u1", "email": "a@example.com", "idToken": "t1",
                              "refreshToken": "r1", "expiresIn": "3600"})
        if "securetoken" in url:
            return Resp(200, {"user_id": "u1", "id_token": "t2", "refresh_token": "r2", "expires_in": "3600"})
        return Resp(404, {})

    monkeypatch.setattr(account.requests, "post", fake_post)
    with pytest.raises(account.AccountError, match="Wrong email or password"):
        account.sign_in("a@example.com", "nope")
    assert not account.is_signed_in()
    assert account.sign_in("a@example.com", "correct-horse") == {"uid": "u1", "email": "a@example.com"}
    assert account.id_token() == "t1"
    data = json.loads(account.ACCOUNT_FILE.read_text())
    data["expires_at"] = 0
    account.ACCOUNT_FILE.write_text(json.dumps(data))
    assert account.id_token() == "t2"           # refreshed
    with pytest.raises(account.AccountError, match="at least 8"):
        account.sign_up("a@example.com", "short")
    account.sign_out()
    assert not account.is_signed_in() and not account.ACCOUNT_FILE.exists()


def test_second_sync_is_quiet(world):
    cloudsync, db, personality, settings, use, cloud = world
    use("A")
    cloudsync.sync()
    again = cloudsync.sync()
    assert again["memories_pulled"] == 0 and again["memories_pushed"] == 0
    assert "settings_pushed" not in again and "personality" not in again

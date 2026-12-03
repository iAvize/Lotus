"""PIN lock storage: hashes only, weak PINs refused, growing wait after
repeated misses, recovery code clears the PIN."""
import json

import pytest


@pytest.fixture()
def pl(tmp_path, monkeypatch):
    monkeypatch.setenv("LOTUS_DB_DIR", str(tmp_path))
    from lotus import pinlock
    monkeypatch.setattr(pinlock, "PIN_FILE", tmp_path / "pin.json")
    return pinlock


def test_set_and_check(pl):
    assert not pl.is_enabled()
    code = pl.set_pin("4826")
    assert pl.is_enabled() and len(code) == 19
    raw = pl.PIN_FILE.read_text()
    assert "4826" not in raw and code not in raw and code.replace("-", "") not in raw
    assert pl.check_pin("4826") and not pl.check_pin("4827")


@pytest.mark.parametrize("bad", ["123", "123456789", "12a4", "0000", "1234", "9876"])
def test_weak_pins_refused(pl, bad):
    assert pl.valid_pin(bad)
    with pytest.raises(ValueError):
        pl.set_pin(bad)


def test_lockout_grows_and_resets(pl):
    pl.set_pin("4826")
    for _ in range(pl.FREE_ATTEMPTS):
        assert not pl.check_pin("0001")
    assert pl.wait_seconds() == 0
    assert not pl.check_pin("0001")
    assert 25 <= pl.wait_seconds() <= 30
    assert not pl.check_pin("4826")          # even the right PIN waits
    data = json.loads(pl.PIN_FILE.read_text())
    data["locked_until"] = 0
    pl.PIN_FILE.write_text(json.dumps(data))
    assert pl.check_pin("4826") and pl.failures() == 0


def test_recovery_code(pl):
    code = pl.set_pin("4826")
    assert not pl.use_recovery_code("AAAA-BBBB-CCCC-DDDD")
    assert pl.use_recovery_code(f"  {code.lower().replace('-', ' ')} ")
    assert not pl.is_enabled()
    assert pl.idle_minutes() == pl.DEFAULT_IDLE_MIN


def test_touch_id_needs_a_pin_and_clears_backoff(pl):
    pl.set_touch_id(True)
    assert not pl.touch_id_enabled()          # no PIN yet: stays off
    pl.set_pin("482913")
    pl.set_touch_id(True)
    assert pl.touch_id_enabled()
    for _ in range(pl.FREE_ATTEMPTS + 1):
        pl.check_pin("000000")
    assert pl.wait_seconds() > 0
    pl.touch_id_unlocked()                    # a Touch ID unlock resets the back-off
    assert pl.wait_seconds() == 0 and pl.failures() == 0
    pl.clear_pin()
    assert not pl.touch_id_enabled()          # turning the PIN off turns Touch ID off


def test_touchid_is_safe_without_the_framework(monkeypatch):
    from lotus import touchid
    monkeypatch.setattr(touchid, "_framework", lambda: None)
    got = []
    assert touchid.available() is False
    touchid.authenticate("x", got.append)
    assert got == [False]

"""insights: dashboard facts come only from local data, alerts can be
dismissed, quarantined files map back to where they came from."""
import json

import pytest


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("LOTUS_DB_DIR", str(tmp_path))
    from lotus import config, insights, pinlock, startup
    monkeypatch.setattr(config, "QUARANTINE_DIR", tmp_path / "quarantine")
    monkeypatch.setattr(pinlock, "PIN_FILE", tmp_path / "pin.json")
    monkeypatch.setattr(startup, "is_enabled", lambda: False)
    return insights, tmp_path


def test_fresh_install_is_empty(env):
    insights, _ = env
    snap = insights.snapshot("current")
    assert snap["week"] == {"scans": 0, "files": 0, "threats": 0, "findings": 0}
    assert snap["quarantine"] == 0 and snap["alerts"] == []
    assert all(d["files"] == 0 for d in snap["series"]) and len(snap["series"]) == 7
    checks = {c["key"]: c["on"] for c in snap["protections"]}
    assert checks["updated"] is True and checks["recent_scan"] is False and checks["no_threats"] is True
    assert checks["pin"] is False and len(checks) == 7


def test_quarantine_and_alerts(env):
    insights, tmp = env
    from lotus import db
    dest = tmp / "quarantine" / "20261202-101500" / "Downloads" / "evil.exe"
    dest.parent.mkdir(parents=True)
    dest.write_bytes(b"x")
    report = {"target": "/Users/x/Downloads", "kind": "folder", "files_scanned": 12, "threat_files": 2,
              "cleaned": 1, "findings": [
                  {"path": "/Users/x/Downloads/evil.exe", "name": "evil.exe", "threats": ["EICAR test"],
                   "warnings": [], "quarantined": str(dest)},
                  {"path": "/Users/x/Downloads/b.exe", "name": "b.exe", "threats": ["x"],
                   "warnings": [], "quarantined": "failed: busy"}]}
    db.record_scan(report["target"], "folder", 12, 2, 1, report)

    items = insights.quarantine_items()
    assert len(items) == 1
    assert items[0]["original"] == "/Users/x/Downloads/evil.exe"
    assert items[0]["reasons"] == ["EICAR test"]

    assert insights.unresolved_threats() == 1
    alerts = insights.alerts({"version": "0.1.0-beta.99"})
    kinds = {a["id"].split(":")[0]: a for a in alerts}
    assert kinds["update"]["level"] == "info"
    assert kinds["scan"]["level"] == "danger"
    assert insights.week_stats()["files"] == 12

    insights.dismiss_alerts([a["id"] for a in alerts])
    assert insights.alerts({"version": "0.1.0-beta.99"}) == []
    assert json.loads(db.get_setting("alerts_dismissed"))


def test_truncated_report_falls_back_to_log(env):
    insights, tmp = env
    from lotus import db
    dest = tmp / "quarantine" / "20261202-101500" / "x" / "a.bin"
    dest.parent.mkdir(parents=True)
    dest.write_bytes(b"x")
    db.log("warning", "scanner", f"quarantined /tmp/x/a.bin -> {dest}")
    (item,) = insights.quarantine_items()
    assert item["original"] == "/tmp/x/a.bin"

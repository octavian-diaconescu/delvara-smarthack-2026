"""History store and diff (contract mocks stand in for the engine)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from delvara.history.diff import diff
from delvara.history.store import HistoryStore, db_path_in
from delvara.models import AnalysisResult, ScanDiff

ROOT = Path(__file__).resolve().parents[4]
MOCKS = ROOT / "tests" / "fixtures" / "mocks"
VALIDATION = ROOT / "tests" / "fixtures" / "validation" / "public_validation_set"


def _mock(stem: str) -> AnalysisResult:
    return AnalysisResult.model_validate_json((MOCKS / f"{stem}.json").read_text("utf-8"))


def _port_set(refs) -> set[tuple[str, str, int]]:
    return {(r.ip, r.protocol, r.port) for r in refs}


def _check_v6(d: ScanDiff) -> None:
    assert len(d.resolved_findings) == 3
    assert d.new_findings == []
    assert (d.score_prev, d.score_curr) == (60, 100)
    assert len(d.closed_ports) == 3
    assert _port_set(d.closed_ports) == {
        ("192.168.1.1", "tcp", 80),
        ("192.168.1.1", "udp", 1900),
        ("192.168.1.30", "tcp", 23),
    }
    assert len(d.opened_ports) == 1
    assert _port_set(d.opened_ports) == {("192.168.1.1", "tcp", 443)}
    assert d.new_devices == [] and d.removed_devices == []
    assert [(a.kind, a.ip, a.port) for a in d.alerts] == [("new_port", "192.168.1.1", 443)]


def test_diff_v6a_v6b() -> None:
    _check_v6(diff(_mock("V6a_before"), _mock("V6b_after"), 1, 2))


def test_diff_v6_real_engine() -> None:
    from delvara.engine import analyze_file

    try:
        a = analyze_file(VALIDATION / "V6a_before.xml")
        b = analyze_file(VALIDATION / "V6b_after.xml")
    except NotImplementedError:
        pytest.skip("engine not implemented yet")
    _check_v6(diff(a, b, 1, 2))


def test_diff_v1_v2() -> None:
    d = diff(_mock("V1_home_basic"), _mock("V2_smart_home"), 1, 2)
    assert d.new_devices == ["192.168.1.40", "192.168.1.41", "192.168.1.50"]
    assert d.removed_devices == ["192.168.1.20", "192.168.1.35"]
    dev_alerts = [a for a in d.alerts if a.kind == "new_device"]
    assert [a.ip for a in dev_alerts] == d.new_devices
    assert any(a.kind == "new_port" for a in d.alerts)
    assert "192.168.1.40" in dev_alerts[0].message_en
    assert "Dispozitiv nou în rețea" in dev_alerts[0].message_ro
    for a in d.alerts:
        if a.kind == "new_port":
            assert a.port is not None
            assert "Port nou deschis" in a.message_ro


def test_diff_broken_is_empty() -> None:
    d = diff(_mock("V7_broken"), _mock("V1_home_basic"), 1, 2)
    assert d.score_prev is None
    assert d.removed_devices == []
    assert d.new_devices and d.resolved_findings == []


def test_store_roundtrip(tmp_path: Path) -> None:
    db = db_path_in(tmp_path / "data")
    store = HistoryStore(db)
    assert db.parent == (tmp_path / "data").resolve() and db.exists()
    r1 = store.add(_mock("V6a_before"), "before")
    r2 = store.add(_mock("V6b_after"), None)
    assert r1.id < r2.id and r1.imported_at.tzinfo is not None
    assert [r.id for r in store.list()] == [r2.id, r1.id]
    got = store.get(r1.id)
    assert got is not None and got.result == r1.result and got.label == "before"
    assert store.get(999) is None
    prev = store.previous(r2.id)
    assert prev is not None and prev.id == r1.id
    assert store.previous(r1.id) is None
    assert store.previous(999) is None
    s = store.summaries()
    assert [x["id"] for x in s] == [r2.id, r1.id]
    assert s[0]["score"] == 100 and s[1]["score"] == 60
    assert s[0]["device_count"] == len(_mock("V6b_after").devices)
    assert s[0]["finding_count"] == len(_mock("V6b_after").findings)
    assert set(s[0]) == {
        "id",
        "file",
        "imported_at",
        "label",
        "ok",
        "score",
        "device_count",
        "finding_count",
    }
    conn = sqlite3.connect(db)
    try:
        assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    finally:
        conn.close()


def test_store_broken_result(tmp_path: Path) -> None:
    store = HistoryStore(tmp_path / "h.sqlite")
    rec = store.add(_mock("V7_broken"), None)
    got = store.get(rec.id)
    assert got is not None and got.result.ok is False and got.result.score is None
    assert store.summaries()[0]["ok"] is False


def test_delete_all_only_touches_rows(tmp_path: Path) -> None:
    db = db_path_in(tmp_path)
    sibling = tmp_path / "keep.xml"
    sibling.write_text("x")
    store = HistoryStore(db)
    store.add(_mock("V1_home_basic"), None)
    store.add(_mock("V2_smart_home"), None)
    assert store.delete_all() == 2
    assert store.list() == []
    assert store.delete_all() == 0
    assert sibling.read_text() == "x" and db.exists()
    conn = sqlite3.connect(db)
    try:
        assert conn.execute("SELECT COUNT(*) FROM scans").fetchone()[0] == 0
    finally:
        conn.close()


def test_db_path_inside_data_dir(tmp_path: Path) -> None:
    assert db_path_in(tmp_path).parent == tmp_path.resolve()


def test_full_mac_is_masked(tmp_path: Path) -> None:
    res = _mock("V1_home_basic")
    res.devices[0].mac_masked = "aa:bb:cc:dd:ee:ff"
    db = tmp_path / "h.sqlite"
    store = HistoryStore(db)
    rec = store.add(res, None)
    assert rec.result.devices[0].mac_masked == "AA:BB:CC:XX:XX:XX"
    conn = sqlite3.connect(db)
    try:
        raw = conn.execute("SELECT result_json FROM scans").fetchone()[0]
    finally:
        conn.close()
    assert "dd:ee:ff" not in raw.lower()
    assert res.devices[0].mac_masked == "aa:bb:cc:dd:ee:ff"  # caller's object untouched

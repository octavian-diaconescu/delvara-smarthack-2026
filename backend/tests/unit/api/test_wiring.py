"""P3: routes wired to engine / explain / history, with stub-tolerant fallbacks."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from delvara import engine
from delvara.api.app import create_app
from delvara.api.settings import Settings
from delvara.explain import service as explain_service
from delvara.models import AnalysisResult, Device, Explanation, NetworkInfo, ScanDiff
from delvara.scanner import netdetect
from tests.unit.api.conftest import upload

FULL_MAC = re.compile(r"([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}")


def test_v7_upload_is_201_with_bilingual_error(client: TestClient) -> None:
    rec = upload(client, "V7_broken.xml")
    assert rec["result"]["ok"] is False and rec["result"]["score"] is None
    assert "V7_broken.xml" in rec["error_en"] and "V7_broken.xml" in rec["error_ro"]
    assert "nu a putut fi analizat" in rec["error_ro"]
    # The app keeps working after a broken file.
    rec2 = upload(client, "V1_home_basic.xml")
    assert rec2["result"]["ok"] is True and rec2["error_en"] is None


def test_60_mb_upload_is_413(tmp_path: Path, settings: Settings) -> None:
    big = Settings(
        data_dir=settings.data_dir,
        inbox_dir=settings.inbox_dir,
        max_upload_bytes=50_000_000,
        mocks_dir=settings.mocks_dir,
    )
    client = TestClient(create_app(big))
    data = b"x" * 60_000_000
    res = client.post("/api/scans", files={"file": ("huge.xml", data, "application/xml")})
    assert res.status_code == 413
    assert res.json()["error"]["code"] == "payload_too_large"


def test_path_traversal_import_is_404(client: TestClient, settings: Settings) -> None:
    (settings.data_dir / "x.xml").write_text("<nmaprun/>")
    for bad in ("../x.xml", "..%2Fx.xml", "%2E%2E%2Fx.xml", "..\\x.xml"):
        assert client.post(f"/api/inbox/{bad}/import").status_code == 404


def test_upload_uses_engine_and_deletes_temp_file(
    client: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: dict[str, Path] = {}

    def fake_analyze(path: Path, *, max_bytes: int) -> AnalysisResult:
        seen["path"] = path
        assert path.exists() and path.read_bytes() == b"<nmaprun>fake</nmaprun>"
        return AnalysisResult(
            file=path.name,
            ok=True,
            devices=[Device(ip="10.0.0.2", mac_masked="AA:BB:CC:XX:XX:XX")],
            score=100,
            analyzer_version="test",
        )

    monkeypatch.setattr(engine, "analyze_file", fake_analyze)
    res = client.post(
        "/api/scans",
        files={"file": ("../../evil name.xml", b"<nmaprun>fake</nmaprun>", "text/xml")},
    )
    assert res.status_code == 201
    path = seen["path"]
    assert path.name == "evil_name.xml"
    assert path.resolve().is_relative_to(settings.data_dir.resolve())
    assert not path.exists() and not path.parent.exists()
    assert res.json()["result"]["file"] == "evil_name.xml"


def test_engine_crash_stores_failed_scan(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def boom(path: Path, *, max_bytes: int) -> AnalysisResult:
        raise RuntimeError("bug")

    monkeypatch.setattr(engine, "analyze_file", boom)
    rec = upload(client, "V1_home_basic.xml")
    assert rec["result"]["ok"] is False and rec["error_en"]


def test_stored_records_hold_masked_macs_only(client: TestClient, settings: Settings) -> None:
    for name in ("V1_home_basic.xml", "V4_legacy.xml"):
        upload(client, name)
    for scan_id in (1, 2):
        assert not FULL_MAC.search(client.get(f"/api/scans/{scan_id}").text)
    db = settings.data_dir / "history.sqlite"
    assert db.exists()
    assert not FULL_MAC.search(db.read_bytes().decode("utf-8", "ignore"))


def test_history_persists_across_app_restarts(settings: Settings) -> None:
    upload(TestClient(create_app(settings)), "V3_small_office.xml")
    again = TestClient(create_app(settings))
    assert [s["file"] for s in again.get("/api/scans").json()] == ["V3_small_office.xml"]


def test_diff_uses_history_diff(client: TestClient) -> None:
    upload(client, "V6a_before.xml")
    upload(client, "V6b_after.xml")
    d = ScanDiff.model_validate(client.get("/api/scans/2/diff").json())
    assert len(d.resolved_findings) == 3 and d.new_findings == []
    assert (d.score_prev, d.score_curr) == (60, 100)
    assert [(p.ip, p.protocol, p.port) for p in d.opened_ports] == [("192.168.1.1", "tcp", 443)]


def test_real_explain_used_when_available(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def real(finding, device, lang) -> Explanation:
        return Explanation(
            code=finding.code, lang=lang, title="REAL", summary="s", steps=["a"], source="template"
        )

    monkeypatch.setattr(explain_service, "explain", real)
    upload(client, "V1_home_basic.xml")
    rows = client.get("/api/scans/1/findings?lang=ro").json()
    assert rows and all(r["explanation"]["title"] == "REAL" for r in rows)


def test_failing_explain_falls_back(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(finding, device, lang) -> Explanation:
        raise ValueError("template bug")

    monkeypatch.setattr(explain_service, "explain", broken)
    upload(client, "V1_home_basic.xml")
    res = client.get("/api/scans/1/findings?lang=en")
    assert res.status_code == 200
    assert all(r["explanation"]["steps"] for r in res.json())


def test_scope_uses_detected_network(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        netdetect,
        "detect_network",
        lambda: NetworkInfo(
            interface="wlan0", ip="192.168.1.5", cidr="192.168.1.0/24", gateway="192.168.1.1"
        ),
    )
    inside = client.get("/api/scope/check?target=192.168.1.10").json()
    assert inside["allowed"] is True and inside["allowlist"] == ["192.168.1.0/24"]
    assert inside["network"]["cidr"] == "192.168.1.0/24"
    outside = client.get("/api/scope/check?target=10.0.0.0/8").json()
    assert outside["allowed"] is False
    assert client.get("/api/scope/check?target=8.8.8.8").json()["allowed"] is False


def test_delete_history_after_restart_empties_sqlite(settings: Settings) -> None:
    client = TestClient(create_app(settings))
    upload(client, "V1_home_basic.xml")
    (settings.inbox_dir / "scan_20261107.xml").write_text("<nmaprun/>")
    assert client.delete("/api/history").json() == {"deleted": 1, "inbox_files_deleted": 1}
    assert TestClient(create_app(settings)).get("/api/scans").json() == []

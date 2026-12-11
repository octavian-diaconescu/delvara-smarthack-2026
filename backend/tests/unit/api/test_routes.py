"""Shape tests for every contract §7 route."""

from __future__ import annotations

import re

from fastapi.testclient import TestClient

from delvara.api.app import create_app
from delvara.models import (
    Answer,
    Explanation,
    FindingCode,
    Priority,
    ScanDiff,
    ScanRecord,
)
from tests.unit.api.conftest import upload

FULL_MAC = re.compile(r"([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}")
ALL_ROUTES = {
    ("GET", "/api/health"),
    ("GET", "/api/config"),
    ("POST", "/api/scans"),
    ("GET", "/api/scans"),
    ("GET", "/api/scans/{scan_id}"),
    ("GET", "/api/scans/{scan_id}/findings"),
    ("GET", "/api/scans/{scan_id}/priority"),
    ("GET", "/api/scans/{scan_id}/diff"),
    ("GET", "/api/scans/{scan_id}/report"),
    ("POST", "/api/scans/{scan_id}/ask"),
    ("GET", "/api/explanations/{code}"),
    ("GET", "/api/inbox"),
    ("POST", "/api/inbox/{name}/import"),
    ("GET", "/api/scope/check"),
    ("DELETE", "/api/history"),
}


def assert_error(res, status: int, code: str | None = None) -> None:
    assert res.status_code == status, res.text
    err = res.json()["error"]
    assert set(err) == {"code", "message_en", "message_ro"}
    assert err["message_en"] and err["message_ro"]
    if code:
        assert err["code"] == code


def test_openapi_lists_every_route(client: TestClient) -> None:
    spec = client.get("/openapi.json").json()
    listed = {(m.upper(), path) for path, ops in spec["paths"].items() for m in ops}
    assert ALL_ROUTES <= listed
    assert client.get("/docs").status_code == 200


def test_health_and_config(client: TestClient) -> None:
    assert client.get("/api/health").json()["status"] == "ok"
    cfg = client.get("/api/config").json()
    assert cfg == {
        "llm_enabled": False,
        "llm_provider": "none",
        "languages": ["ro", "en"],
        "max_upload_bytes": 1_000_000,
    }


def test_upload_picks_matching_mock_and_lists(client: TestClient) -> None:
    rec = ScanRecord.model_validate(upload(client, "V3_small_office.xml", label="office"))
    assert rec.id == 1 and rec.label == "office"
    assert rec.result.file == "V3_small_office.xml" and rec.result.score == 45
    other = ScanRecord.model_validate(upload(client, "something_else.xml"))
    assert other.result.file == "V1_home_basic.xml"

    listing = client.get("/api/scans").json()
    assert [s["id"] for s in listing] == [2, 1]  # newest first
    assert set(listing[1]) == {
        "id",
        "file",
        "imported_at",
        "label",
        "ok",
        "score",
        "device_count",
        "finding_count",
    }
    assert listing[1]["finding_count"] == 6 and listing[1]["device_count"] == 4

    got = client.get("/api/scans/1")
    assert ScanRecord.model_validate(got.json()) == rec
    assert not FULL_MAC.search(got.text)


def test_broken_file_is_stored_with_ok_false(client: TestClient) -> None:
    rec = upload(client, "V7_broken.xml")
    assert rec["result"]["ok"] is False and rec["result"]["score"] is None
    assert client.get("/api/scans").json()[0]["ok"] is False


def test_findings_sorted_with_explanations(client: TestClient) -> None:
    upload(client, "V4_legacy.xml")
    for lang in ("en", "ro"):
        rows = client.get(f"/api/scans/1/findings?lang={lang}").json()
        assert len(rows) == 6
        points = [r["finding"]["points"] for r in rows]
        assert points == sorted(points, reverse=True)
        for r in rows:
            exp = Explanation.model_validate(r["explanation"])
            assert exp.lang == lang and exp.code == r["finding"]["code"]
            assert r["device"]["ip"] == r["finding"]["ip"]


def test_priority_ranks_most_dangerous_device(client: TestClient) -> None:
    upload(client, "V3_small_office.xml")
    pr = Priority.model_validate(client.get("/api/scans/1/priority?lang=en").json())
    assert pr.most_dangerous is not None
    assert pr.most_dangerous.rank == 1
    assert pr.most_dangerous.risk_points == max(d.risk_points for d in pr.ranking)
    assert pr.first_fix is not None and pr.explanation is not None
    assert pr.explanation.code == pr.first_fix.code


def test_priority_empty_for_clean_scan(client: TestClient) -> None:
    upload(client, "V6b_after.xml")
    pr = client.get("/api/scans/1/priority").json()
    assert pr["most_dangerous"] is None and pr["first_fix"] is None and pr["ranking"] == []


def test_diff_default_previous_and_against(client: TestClient) -> None:
    upload(client, "V6a_before.xml")
    assert_error(client.get("/api/scans/1/diff"), 404, "no_previous_scan")
    upload(client, "V6b_after.xml")
    d = ScanDiff.model_validate(client.get("/api/scans/2/diff").json())
    assert (d.prev_scan_id, d.curr_scan_id, d.score_prev, d.score_curr) == (1, 2, 60, 100)
    d2 = ScanDiff.model_validate(client.get("/api/scans/1/diff?against=2").json())
    assert (d2.prev_scan_id, d2.curr_scan_id) == (2, 1)
    assert_error(client.get("/api/scans/2/diff?against=99"), 404, "not_found")


def test_report_is_html_with_csp(client: TestClient) -> None:
    upload(client, "V1_home_basic.xml")
    res = client.get("/api/scans/1/report?lang=ro")
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/html")
    assert "script-src" not in res.headers["content-security-policy"]
    assert "default-src 'none'" in res.headers["content-security-policy"]
    assert '<html lang="ro">' in res.text


def test_ask(client: TestClient) -> None:
    upload(client, "V1_home_basic.xml")
    res = client.post("/api/scans/1/ask", json={"question": "Is my router safe?", "lang": "en"})
    Answer.model_validate(res.json())
    assert_error(client.post("/api/scans/1/ask", json={"lang": "en"}), 422, "validation_error")
    assert_error(client.post("/api/scans/9/ask", json={"question": "x"}), 404)


def test_explanations(client: TestClient) -> None:
    for code in FindingCode:
        exp = Explanation.model_validate(
            client.get(f"/api/explanations/{code.value}?lang=ro").json()
        )
        assert exp.code == code and exp.lang == "ro" and 1 <= len(exp.steps) <= 5
    assert_error(client.get("/api/explanations/NOPE"), 404)
    assert_error(client.get("/api/explanations/SSH_OPEN?lang=de"), 422)


def test_inbox_list_import_and_traversal(client: TestClient, settings) -> None:
    (settings.inbox_dir / "V2_smart_home.xml").write_bytes(b"<nmaprun/>")
    (settings.inbox_dir / "notes.txt").write_text("ignored")
    (settings.data_dir / "x.xml").write_text("outside inbox")
    listing = client.get("/api/inbox").json()
    assert [f["name"] for f in listing] == ["V2_smart_home.xml"]
    assert set(listing[0]) == {"name", "size", "modified"}

    res = client.post("/api/inbox/V2_smart_home.xml/import", json={"label": "live"})
    assert res.status_code == 201
    assert res.json()["label"] == "live" and res.json()["result"]["score"] == 40

    assert_error(client.post("/api/inbox/..%2Fx.xml/import"), 404)
    assert_error(client.post("/api/inbox/../x.xml/import"), 404)
    assert_error(client.post("/api/inbox/notes.txt/import"), 404)


def test_scope_check_refuses_public_ip(client: TestClient) -> None:
    body = client.get("/api/scope/check?target=8.8.8.8").json()
    assert body["allowed"] is False and body["target"] == "8.8.8.8"
    assert body["reason_en"] and body["reason_ro"]
    assert "network" in body
    assert_error(client.get("/api/scope/check"), 422)


def test_delete_history_empties_store_and_inbox(client: TestClient, settings) -> None:
    upload(client, "V1_home_basic.xml")
    upload(client, "V2_smart_home.xml")
    (settings.inbox_dir / "scan_1.xml").write_text("<nmaprun/>")
    keep = settings.data_dir / "keep.txt"
    keep.write_text("not part of history")
    assert client.delete("/api/history").json() == {"deleted": 2, "inbox_files_deleted": 1}
    assert client.get("/api/scans").json() == []
    assert client.get("/api/inbox").json() == []
    assert keep.exists()
    assert_error(client.get("/api/scans/1"), 404)


def test_upload_too_large_is_413(client: TestClient) -> None:
    big = b"x" * 2_000_000
    res = client.post("/api/scans", files={"file": ("big.xml", big, "application/xml")})
    assert_error(res, 413, "payload_too_large")


def test_upload_limit_enforced_while_reading(settings) -> None:
    # A file just over the limit but within the multipart allowance reaches the route's cap.
    app_client = TestClient(create_app(settings))
    data = b"x" * (settings.max_upload_bytes + 10)
    res = app_client.post("/api/scans", files={"file": ("big.xml", data, "application/xml")})
    assert_error(res, 413, "payload_too_large")


def test_upload_needs_file_and_name(client: TestClient) -> None:
    assert_error(client.post("/api/scans"), 422, "validation_error")
    res = client.post("/api/scans", files={"file": ("...", b"<x/>", "application/xml")})
    assert_error(res, 400, "bad_file_name")


def test_unknown_route_uses_envelope(client: TestClient) -> None:
    assert_error(client.get("/api/nope"), 404, "not_found")

"""The catalog matches the brief, and its points reproduce every expected score."""

from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

import pytest

from delvara.catalog import (
    ADMIN_TITLE_WORDS,
    CATALOG,
    DB_SERVICES,
    OUTDATED,
    SMB_SERVICES,
    OutdatedRule,
    score,
)
from delvara.models import Finding, FindingCode, Severity

ROOT = Path(__file__).resolve().parents[4]
VALIDATION = ROOT / "tests" / "fixtures" / "validation" / "public_validation_set"

# brief pp. 8-10
BRIEF = {
    "TELNET_OPEN": ("high", 20),
    "RDP_EXPOSED": ("high", 20),
    "VNC_EXPOSED": ("high", 20),
    "DB_EXPOSED": ("high", 20),
    "CAMERA_STREAM_EXPOSED": ("high", 20),
    "OUTDATED_SERVICE": ("high", 20),
    "FTP_CLEARTEXT": ("medium", 10),
    "HTTP_ADMIN_CLEARTEXT": ("medium", 10),
    "SMB_EXPOSED": ("medium", 10),
    "MQTT_EXPOSED": ("medium", 10),
    "UPNP_EXPOSED": ("medium", 10),
    "SNMP_EXPOSED": ("medium", 10),
    "PRINTER_RAW_EXPOSED": ("low", 5),
    "UNKNOWN_DEVICE": ("low", 5),
    "SSH_OPEN": ("info", 0),
}


def _read(name: str) -> list[dict[str, str]]:
    with (VALIDATION / name).open(newline="") as fh:
        return list(csv.DictReader(fh))


def _finding(row: dict[str, str]) -> Finding:
    code = FindingCode(row["finding_code"])
    return Finding(
        file=row["file"],
        ip=row["ip"],
        port=int(row["port"]) if row["port"] else None,
        code=code,
        severity=CATALOG[code].severity,
        points=CATALOG[code].points,
        evidence="",
    )


def test_catalog_has_exactly_the_15_brief_codes():
    assert {c.value for c in FindingCode} == set(BRIEF)
    assert set(CATALOG) == set(FindingCode)


@pytest.mark.parametrize("code", sorted(BRIEF))
def test_severity_and_points_match_the_brief(code):
    entry = CATALOG[FindingCode(code)]
    assert (entry.severity.value, entry.points) == BRIEF[code]


def test_title_keys_are_unique():
    keys = [entry.title_key for entry in CATALOG.values()]
    assert len(keys) == len(set(keys))


def test_service_lists_match_the_brief():
    assert DB_SERVICES == {"mysql", "postgresql", "redis", "mongodb"}
    assert SMB_SERVICES == ("microsoft-ds", "netbios-ssn")
    assert ADMIN_TITLE_WORDS == ("login", "admin", "config", "setup", "router", "settings")


def test_outdated_list_has_the_five_brief_rules():
    assert [r.product_match for r in OUTDATED] == [
        "vsftpd",
        "OpenSSH",
        "Apache httpd",
        "Microsoft IIS",
        "Samba",
    ]
    assert OUTDATED[0].exact == (2, 3, 4)
    assert OUTDATED[1].max_version == (7, 3)  # OpenSSH < 7.4
    assert OUTDATED[2].max_version == (2, 2)  # Apache httpd 2.2.x or older
    assert OUTDATED[3].max_version == (7, 5)  # IIS 7.5 or older
    assert OUTDATED[4].max_version == (3,)  # Samba 3.x or older


def test_outdated_rule_needs_exactly_one_bound():
    with pytest.raises(ValueError):
        OutdatedRule("x", "x")
    with pytest.raises(ValueError):
        OutdatedRule("x", "x", exact=(1,), max_version=(1,))


def test_expected_csv_severities_match_the_catalog():
    for row in _read("expected_findings.csv"):
        assert row["severity"] == CATALOG[FindingCode(row["finding_code"])].severity.value


def test_points_sum_per_file_equals_expected_score():
    findings: dict[str, list[Finding]] = defaultdict(list)
    for row in _read("expected_findings.csv"):
        findings[row["file"]].append(_finding(row))
    expected = {row["file"]: row["network_score"] for row in _read("expected_scores.csv")}

    assert len(expected) == 8
    for file, value in expected.items():
        if value == "ERROR":
            assert file not in findings
            continue
        assert score(findings.get(file, [])) == int(value), file


def test_score_never_goes_below_zero():
    many = [
        Finding(
            file="x.xml",
            ip=f"10.0.0.{i}",
            port=23,
            code=FindingCode.TELNET_OPEN,
            severity=Severity.high,
            points=20,
            evidence="",
        )
        for i in range(10)
    ]
    assert score(many) == 0
    assert score([]) == 100

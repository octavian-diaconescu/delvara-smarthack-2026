"""Plan 02 X4: most dangerous device and what to fix first, on every mock."""

from __future__ import annotations

import pytest

from delvara.explain.ranking import rank
from delvara.models import FindingCode
from tests.unit.mock_data import MOCK_NAMES, load_mock

# mock -> (most dangerous IP, its risk points, first fix code)
EXPECTED = {
    "V1_home_basic": ("192.168.1.1", 10, FindingCode.HTTP_ADMIN_CLEARTEXT),
    # .40 camera (HTTP 10 + CAMERA 20 = 30) beats .1 router (HTTP 10 + UPNP 10 = 20)
    "V2_smart_home": ("192.168.1.40", 30, FindingCode.CAMERA_STREAM_EXPOSED),
    # .30 (RDP 20) and .40 (DB 20 + SSH 0) tie on points; both have a high finding, so the
    # tie goes to the device with more findings: .40 (2) before .30 (1).
    "V3_small_office": ("192.168.1.40", 20, FindingCode.DB_EXPOSED),
    "V4_legacy": ("192.168.1.1", 40, FindingCode.TELNET_OPEN),
    # .5 (TELNET 20) and .7 (DB 20): same points, severity and count -> lower IP wins
    "V5_nonstandard_ports": ("192.168.1.5", 20, FindingCode.TELNET_OPEN),
    # .1 (HTTP 10 + UPNP 10) and .30 (TELNET 20) tie on points; .30 has a high finding
    "V6a_before": ("192.168.1.30", 20, FindingCode.TELNET_OPEN),
}


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_most_dangerous_and_first_fix(name):
    ip, points, code = EXPECTED[name]
    priority = rank(load_mock(name), "en")
    assert priority.most_dangerous.ip == ip
    assert priority.most_dangerous.risk_points == points
    assert priority.most_dangerous.rank == 1
    assert priority.first_fix.code == code
    assert priority.explanation.code == code


def test_v3_tie_break_is_finding_count():
    ranking = rank(load_mock("V3_small_office"), "en").ranking
    assert [(r.ip, r.risk_points) for r in ranking] == [
        ("192.168.1.40", 20),
        ("192.168.1.30", 20),
        ("192.168.1.20", 10),
        ("192.168.1.10", 5),
    ]
    assert [r.rank for r in ranking] == [1, 2, 3, 4]


@pytest.mark.parametrize("name", ["V6b_after", "V7_broken"])
def test_nothing_to_fix_gives_all_none(name):
    priority = rank(load_mock(name), "en")
    assert priority.most_dangerous is None
    assert priority.first_fix is None
    assert priority.explanation is None
    assert priority.ranking == []


@pytest.mark.parametrize("name", MOCK_NAMES)
def test_deterministic_and_both_languages(name):
    result = load_mock(name)
    assert rank(result, "en") == rank(result, "en")
    ro = rank(result, "ro")
    if ro.explanation is not None:
        assert ro.explanation.lang == "ro"


def test_device_type_comes_from_the_device():
    ranking = rank(load_mock("V2_smart_home"), "en").ranking
    assert [r.device_type.value for r in ranking] == ["camera", "router", "smart_hub"]


def test_findings_in_a_device_are_ordered_by_points():
    # V4 .60: OUTDATED_SERVICE (20) before FTP_CLEARTEXT (10), both on port 21
    ranking = rank(load_mock("V4_legacy"), "en").ranking
    v60 = next(r for r in ranking if r.ip == "192.168.1.60")
    assert [f.code for f in v60.findings] == [
        FindingCode.OUTDATED_SERVICE,
        FindingCode.FTP_CLEARTEXT,
    ]

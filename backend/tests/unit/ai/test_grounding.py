"""Plan 02 X6: grounding check (NFR-06)."""

from __future__ import annotations

import pytest

from delvara.ai.grounding import Evidence, check, evidence_from_result, extract
from delvara.explain.templates import explain_template, explanation_text, generic
from delvara.models import FindingCode
from tests.unit.mock_data import MOCK_NAMES, load_mock


@pytest.fixture
def v3_evidence():
    return evidence_from_result(load_mock("V3_small_office"))


def test_grounded_text_passes(v3_evidence):
    text = "Your database on port 3306 runs MySQL 8.0.36. It adds 20 points of risk."
    assert check(text, v3_evidence).ok


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ("Close port 8443 on this device.", "unknown number: 8443"),
        ("This is affected by CVE-2019-1234.", "unknown CVE: CVE-2019-1234"),
        ("Call support on +40 721 123 456 for help.", "phone-like number"),
        ("Update it to MySQL 9.1.", "unknown version: 9.1"),
        ("The device at 192.168.1.40 is at risk.", "IP address not allowed: 192.168.1.40"),
        ("Its MAC is F8:BC:12:AB:CD:EF.", "MAC address not allowed"),
        ("Its MAC is F8:BC:12:XX:XX:XX.", "MAC address not allowed"),
        ("This is TELNET_OPEN.", "unknown finding code: TELNET_OPEN"),
        ("One. Two. Three. Four.", "too long: 4 sentences"),
    ],
)
def test_invented_facts_are_rejected(v3_evidence, text, problem):
    result = check(text, v3_evidence)
    assert not result.ok
    assert any(problem in p for p in result.problems), result.problems


def test_scan_ips_are_rejected_even_though_they_are_in_the_scan(v3_evidence):
    assert not check("Fix 192.168.1.10 first.", v3_evidence).ok


def test_versions_do_not_end_sentences():
    assert check("MySQL 8.0.36 is fine.", Evidence.from_texts("8.0.36")).ok


def test_version_parts_from_the_scan_are_allowed(v3_evidence):
    # "OpenSSH 8.4p1 Debian 5+deb11u3" in the scan
    assert check("It runs OpenSSH 8.4 on port 22.", v3_evidence).ok


@pytest.mark.parametrize("code", list(FindingCode))
@pytest.mark.parametrize("lang", ["en", "ro"])
def test_template_text_always_passes(code, lang):
    """No false positives on our own text: template text is evidence."""
    template = explain_template(code, lang)
    for name in MOCK_NAMES:
        allowed = evidence_from_result(load_mock(name), explanation_text(template))
        assert check(template.summary, allowed, max_sentences=2).ok
        for step in template.steps:
            assert check(step, allowed).ok


def test_generic_text_passes():
    for lang in ("en", "ro"):
        text = generic("cannot_answer", lang)
        assert check(text, Evidence.from_texts(text)).ok


def test_extract_keeps_ip_parts_out_of_integers():
    facts = extract("Host 10.0.0.5 has port 22 and version 2.3.4.")
    assert facts.ips == ("10.0.0.5",)
    assert facts.versions == {"2.3.4"}
    assert facts.integers == {22}

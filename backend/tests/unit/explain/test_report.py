"""Plan 02 X8: one-page HTML report."""

from __future__ import annotations

import re
from html.parser import HTMLParser

import pytest

from delvara.explain.report import render_report
from delvara.models import ScanDiff
from tests.unit.mock_data import MOCK_NAMES, load_mock

IPV4 = re.compile(r"\d{1,3}(?:\.\d{1,3}){3}")


class _Collector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tags: list[str] = []
        self.attrs: list[tuple[str, str | None]] = []
        self.text: list[str] = []

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        self.attrs += attrs

    def handle_data(self, data):
        self.text.append(data)


def _parse(html: str) -> _Collector:
    collector = _Collector()
    collector.feed(html)
    collector.close()
    return collector


@pytest.fixture(autouse=True)
def _no_llm(monkeypatch):
    for var in ("PROVIDER", "BASE_URL", "MODEL", "API_KEY"):
        monkeypatch.delenv(f"DELVARA_LLM_{var}", raising=False)


@pytest.mark.parametrize("name", MOCK_NAMES)
@pytest.mark.parametrize("lang", ["en", "ro"])
def test_renders_every_mock_safely(name, lang):
    html = render_report(load_mock(name), None, lang)
    parsed = _parse(html)
    assert html.startswith("<!doctype html>")
    assert "script" not in parsed.tags
    # no external assets: no src attributes, no links to other pages
    assert not [v for k, v in parsed.attrs if k in ("src", "href")]
    assert "http://" not in html and "https://" not in html
    assert not IPV4.search(html), "a device IP leaked into the report"


def test_content_v3_en():
    html = render_report(load_mock("V3_small_office"), None, "en")
    assert "Home network check" in html
    assert ">45<" in html  # score
    assert "Server (srv-db)" in html  # most at risk
    assert "A database is open to the network" in html
    assert "Printer (office-printer)" in html
    assert "Good to know" in html and "Safe remote login is on" in html  # SSH (0 points)
    assert "CIS 4.4" in html  # references
    assert "Delvara 0.1.0" in html and "V3_small_office.xml" in html  # footer


def test_content_v3_ro():
    html = render_report(load_mock("V3_small_office"), None, "ro")
    assert 'lang="ro"' in html
    assert "Verificarea rețelei de acasă" in html
    assert "O bază de date este deschisă în rețea" in html


def test_scan_text_is_escaped():
    result = load_mock("V3_small_office")
    evil = "<script>alert(1)</script>"
    device = result.devices[0].model_copy(update={"hostname": evil})
    ports = [p.model_copy(update={"scripts": {"http-title": evil}}) for p in device.ports]
    device = device.model_copy(update={"ports": ports})
    result = result.model_copy(update={"devices": [device, *result.devices[1:]], "file": evil})
    html = render_report(result, None, "en")
    assert "<script" not in html
    assert "&lt;script&gt;" in html


def test_broken_scan():
    html = render_report(load_mock("V7_broken"), None, "en")
    assert "could not be read" in html


def test_clean_scan():
    html = render_report(load_mock("V6b_after"), None, "en")
    assert "No problems were found." in html
    assert ">100<" in html


def test_before_after_table():
    before, after = load_mock("V6a_before"), load_mock("V6b_after")
    diff = ScanDiff(
        prev_scan_id=1,
        curr_scan_id=2,
        new_devices=[],
        removed_devices=[],
        opened_ports=[],
        closed_ports=[],
        new_findings=[],
        resolved_findings=before.findings,
        score_prev=before.score,
        score_curr=after.score,
        alerts=[],
    )
    html = render_report(after, diff, "en")
    assert "Before and after" in html
    assert "60 → <b>100</b>" in html
    assert "Router (router.lan): Settings page without encryption" in html
    assert "Smart gadget (plug-kitchen): Old-style remote login is open" in html
    assert not IPV4.search(html)

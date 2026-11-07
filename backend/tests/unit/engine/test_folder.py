"""Folder mode tests (E3): CSV output, ERROR rows, determinism, CLI and the time limit."""

from __future__ import annotations

import csv
import re
import shutil
import time
from pathlib import Path

import pytest
from typer.testing import CliRunner

from delvara.cli import app
from delvara.engine import DEFAULT_MAX_BYTES, analyze_file
from delvara.engine.folder import analyze_folder

ROOT = Path(__file__).resolve().parents[4]
VALIDATION = ROOT / "tests" / "fixtures" / "validation" / "public_validation_set"
FULL_MAC = re.compile(r"(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}")
runner = CliRunner()


def read_rows(path: Path) -> list[list[str]]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.reader(fh))


@pytest.fixture
def folder(tmp_path) -> Path:
    scans = tmp_path / "scans"
    scans.mkdir()
    for name in ("V1_home_basic.xml", "V7_broken.xml", "V4_legacy.xml"):
        shutil.copy(VALIDATION / name, scans / name)
    (scans / "notes.txt").write_text("not a scan")
    return scans


def test_broken_file_gets_an_error_row_and_the_run_continues(folder, tmp_path):
    results = analyze_folder(folder, tmp_path / "out")
    assert [r.ok for r in results] == [True, True, False]
    assert read_rows(tmp_path / "out" / "scores.csv") == [
        ["file", "network_score"],
        ["V1_home_basic.xml", "90"],
        ["V4_legacy.xml", "25"],
        ["V7_broken.xml", "ERROR"],
    ]
    files = {row[0] for row in read_rows(tmp_path / "out" / "findings.csv")[1:]}
    assert files == {"V1_home_basic.xml", "V4_legacy.xml"}


def test_files_sort_naturally(tmp_path):
    scans = tmp_path / "scans"
    scans.mkdir()
    for name in ("T10.xml", "T2.xml", "t1.xml"):
        shutil.copy(VALIDATION / "V6b_after.xml", scans / name)
    results = analyze_folder(scans, tmp_path / "out")
    assert [r.file for r in results] == ["t1.xml", "T2.xml", "T10.xml"]


def test_empty_folder_writes_headers_only(tmp_path):
    scans = tmp_path / "scans"
    scans.mkdir()
    assert analyze_folder(scans, tmp_path / "a" / "b") == []
    assert read_rows(tmp_path / "a" / "b" / "scores.csv") == [["file", "network_score"]]


def test_validation_csvs_match_the_release_apart_from_line_endings(tmp_path):
    analyze_folder(VALIDATION, tmp_path)
    for name, expected in (
        ("findings.csv", "expected_findings.csv"),
        ("scores.csv", "expected_scores.csv"),
    ):
        released = (VALIDATION / expected).read_bytes().replace(b"\r\n", b"\n")
        assert (tmp_path / name).read_bytes() == released


def test_cli_exits_zero_with_error_rows_and_prints_a_summary(folder, tmp_path):
    out = tmp_path / "out"
    result = runner.invoke(app, ["analyze", str(folder), "--out", str(out)])
    assert result.exit_code == 0, result.output
    assert re.search(r"V7_broken\.xml\s+ERROR", result.output)
    assert re.search(r"V1_home_basic\.xml\s+90\s+1\s+3", result.output)
    assert (out / "findings.csv").exists()
    assert not list(out.glob("*.json"))


def test_cli_json_has_every_result_and_no_full_mac(folder, tmp_path):
    out = tmp_path / "out"
    result = runner.invoke(app, ["analyze", str(folder), "--out", str(out), "--json"])
    assert result.exit_code == 0, result.output
    dumps = sorted(path.name for path in out.glob("*.json"))
    assert dumps == ["V1_home_basic.json", "V4_legacy.json", "V7_broken.json"]
    assert not any(FULL_MAC.search(path.read_text()) for path in out.glob("*.json"))


def test_cli_refuses_a_missing_folder(tmp_path):
    result = runner.invoke(app, ["analyze", str(tmp_path / "missing")])
    assert result.exit_code == 2


def test_largest_allowed_file_finishes_inside_the_time_limit(tmp_path):
    """NFR-07: a file just under the cap, generated here so it is never committed."""
    host = (
        '<host><status state="up"/><address addr="10.{}.{}.{}" addrtype="ipv4"/>'
        '<ports><port protocol="tcp" portid="23"><state state="open"/>'
        '<service name="telnet"/></port></ports></host>\n'
    )
    path = tmp_path / "large.xml"
    with path.open("w") as fh:
        fh.write("<nmaprun>\n")
        size, index = 0, 0
        while size < DEFAULT_MAX_BYTES - 1_000:
            line = host.format(index >> 16 & 255, index >> 8 & 255, index & 255)
            fh.write(line)
            size += len(line)
            index += 1
        fh.write("</nmaprun>\n")

    started = time.monotonic()
    result = analyze_file(path)
    elapsed = time.monotonic() - started
    assert result.ok, result.error
    assert elapsed < 30

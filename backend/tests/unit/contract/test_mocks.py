"""The mock AnalysisResult files are valid, privacy-safe and match the expected CSVs."""

from __future__ import annotations

import csv
import importlib.util
import re
from pathlib import Path

import pytest

from delvara.catalog import score
from delvara.models import AnalysisResult

ROOT = Path(__file__).resolve().parents[4]
MOCKS = ROOT / "tests" / "fixtures" / "mocks"
VALIDATION = ROOT / "tests" / "fixtures" / "validation" / "public_validation_set"
MASKED_MAC = re.compile(r"^[0-9A-F]{2}:[0-9A-F]{2}:[0-9A-F]{2}:XX:XX:XX$")
FULL_MAC = re.compile(r"([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}")

FILES = [
    "V1_home_basic.xml",
    "V2_smart_home.xml",
    "V3_small_office.xml",
    "V4_legacy.xml",
    "V5_nonstandard_ports.xml",
    "V6a_before.xml",
    "V6b_after.xml",
    "V7_broken.xml",
]


def _load(file: str) -> AnalysisResult:
    path = MOCKS / f"{Path(file).stem}.json"
    return AnalysisResult.model_validate_json(path.read_text(encoding="utf-8"))


def _csv(name: str) -> list[dict[str, str]]:
    with (VALIDATION / name).open(newline="") as fh:
        return list(csv.DictReader(fh))


def test_one_mock_per_validation_file():
    assert sorted(p.name for p in MOCKS.glob("*.json")) == sorted(
        f"{Path(f).stem}.json" for f in FILES
    )


@pytest.mark.parametrize("file", FILES)
def test_mock_is_a_valid_analysis_result(file):
    result = _load(file)
    assert result.file == file


@pytest.mark.parametrize("file", FILES)
def test_mock_contains_only_masked_macs(file):
    raw = (MOCKS / f"{Path(file).stem}.json").read_text(encoding="utf-8")
    assert not FULL_MAC.search(raw)
    for device in _load(file).devices:
        assert device.mac_masked is None or MASKED_MAC.match(device.mac_masked)


@pytest.mark.parametrize("file", FILES)
def test_mock_findings_and_score_match_expected_csvs(file):
    result = _load(file)
    expected_rows = [r for r in _csv("expected_findings.csv") if r["file"] == file]
    expected_score = {r["file"]: r["network_score"] for r in _csv("expected_scores.csv")}[file]

    rows = [
        {
            "file": f.file,
            "ip": f.ip,
            "port": "" if f.port is None else str(f.port),
            "finding_code": f.code.value,
            "severity": f.severity.value,
        }
        for f in result.findings
    ]
    assert rows == expected_rows
    if expected_score == "ERROR":
        assert result.ok is False and result.score is None and result.error
    else:
        assert result.ok is True
        assert result.score == score(result.findings) == int(expected_score)


def test_generator_reproduces_committed_mocks():
    spec = importlib.util.spec_from_file_location("generate_mocks", MOCKS / "generate_mocks.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for file, result in module.build().items():
        committed = (MOCKS / f"{Path(file).stem}.json").read_text(encoding="utf-8")
        assert committed == result.model_dump_json(indent=2) + "\n", file

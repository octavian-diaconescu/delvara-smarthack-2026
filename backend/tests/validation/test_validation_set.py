"""Validation harness (docs/plans/00-contract.md §10).

Runs the engine's folder mode on the public Validation Set and compares the CSVs it
writes with the released ``expected_findings.csv`` / ``expected_scores.csv``.
Red until the engine lands; CI runs it with ``continue-on-error`` until then.
"""

from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path

import pytest

from delvara.engine.folder import analyze_folder

ROOT = Path(__file__).resolve().parents[3]
VALIDATION = ROOT / "tests" / "fixtures" / "validation" / "public_validation_set"
FINDINGS_HEADER = "file,ip,port,finding_code,severity"
SCORES_HEADER = "file,network_score"


def _header(path: Path) -> str:
    return path.read_bytes().split(b"\n", 1)[0].rstrip(b"\r").decode("utf-8")


def _rows(path: Path) -> list[tuple[str, ...]]:
    with path.open(newline="", encoding="utf-8") as fh:
        return [tuple(row) for row in csv.reader(fh)][1:]


@pytest.fixture(scope="module")
def out_dir(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("validation_out")
    analyze_folder(VALIDATION, out)
    return out


def test_findings_rows_match_as_multiset(out_dir):
    produced = out_dir / "findings.csv"
    assert _header(produced) == FINDINGS_HEADER

    expected = Counter(_rows(VALIDATION / "expected_findings.csv"))
    actual = Counter(_rows(produced))
    missing = sorted((expected - actual).elements())
    extra = sorted((actual - expected).elements())
    assert not missing and not extra, (
        "\nmissing rows:\n"
        + "\n".join(",".join(r) for r in missing)
        + "\nextra rows:\n"
        + "\n".join(",".join(r) for r in extra)
    )


def test_scores_match(out_dir):
    produced = out_dir / "scores.csv"
    assert _header(produced) == SCORES_HEADER

    expected_rows = _rows(VALIDATION / "expected_scores.csv")
    actual_rows = _rows(produced)
    actual_files = [row[0] for row in actual_rows]
    duplicates = sorted(f for f, n in Counter(actual_files).items() if n > 1)
    assert not duplicates, f"files listed more than once: {duplicates}"
    assert dict(actual_rows) == dict(expected_rows)


def test_output_is_deterministic(tmp_path):
    first, second = tmp_path / "a", tmp_path / "b"
    analyze_folder(VALIDATION, first)
    analyze_folder(VALIDATION, second)
    for name in ("findings.csv", "scores.csv"):
        assert (first / name).read_bytes() == (second / name).read_bytes(), name


def test_findings_row_order_matches_release(out_dir):
    """Q1 default: file, IP ascending, port ascending, own finding before OUTDATED_SERVICE."""
    assert _rows(out_dir / "findings.csv") == _rows(VALIDATION / "expected_findings.csv")

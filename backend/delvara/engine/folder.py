"""Folder mode (FR-15): analyse every XML in a folder, write findings.csv and scores.csv."""

from __future__ import annotations

import csv
import re
from pathlib import Path

from delvara.engine import analyze_file
from delvara.models import AnalysisResult

FINDINGS_HEADER = ("file", "ip", "port", "finding_code", "severity")
SCORES_HEADER = ("file", "network_score")


def analyze_folder(folder: Path, out: Path) -> list[AnalysisResult]:
    """Write ``out/findings.csv`` and ``out/scores.csv``; return one result per file."""
    paths = sorted(
        (path for path in folder.iterdir() if path.suffix.lower() == ".xml" and path.is_file()),
        key=_natural_key,
    )
    results = [analyze_file(path) for path in paths]

    out.mkdir(parents=True, exist_ok=True)
    _write_csv(
        out / "findings.csv",
        FINDINGS_HEADER,
        (
            (f.file, f.ip, f.port, f.code.value, f.severity.value)
            for result in results
            for f in result.findings
        ),
    )
    _write_csv(
        out / "scores.csv",
        SCORES_HEADER,
        ((r.file, r.score if r.ok else "ERROR") for r in results),
    )
    return results


def _natural_key(path: Path) -> tuple[list[str | int], str]:
    parts = re.split(r"(\d+)", path.name.casefold())
    return [int(part) if part.isdigit() else part for part in parts], path.name


def _write_csv(path: Path, header: tuple[str, ...], rows) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)

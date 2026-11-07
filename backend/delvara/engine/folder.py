"""Folder mode (FR-15): analyse every XML in a folder, write findings.csv and scores.csv."""

from __future__ import annotations

from pathlib import Path

from delvara.models import AnalysisResult


def analyze_folder(folder: Path, out: Path) -> list[AnalysisResult]:
    """Write ``out/findings.csv`` and ``out/scores.csv``; return one result per file."""
    raise NotImplementedError("engine: analyze_folder")

"""Engine track: nmap XML -> devices -> findings -> score (owner: engine)."""

from __future__ import annotations

from pathlib import Path

from delvara.models import AnalysisResult

DEFAULT_MAX_BYTES = 50_000_000


def analyze_file(path: Path, *, max_bytes: int = DEFAULT_MAX_BYTES) -> AnalysisResult:
    """Analyse one nmap XML file. Never raises for bad input: returns ``ok=False``."""
    raise NotImplementedError("engine: analyze_file")


__all__ = ["DEFAULT_MAX_BYTES", "analyze_file"]

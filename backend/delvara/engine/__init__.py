"""Engine track: nmap XML -> devices -> findings -> score (owner: engine)."""

from __future__ import annotations

from pathlib import Path

from delvara import __version__
from delvara.engine.parser import DEFAULT_MAX_BYTES, ScanParseError, parse_scan
from delvara.models import AnalysisResult


def analyze_file(path: Path, *, max_bytes: int = DEFAULT_MAX_BYTES) -> AnalysisResult:
    """Analyse one nmap XML file. Never raises for bad input: returns ``ok=False``."""
    try:
        with path.open("rb") as fh:
            data = fh.read(max_bytes + 1)  # one byte over is enough for the parser to refuse
        scan = parse_scan(data, path.name, max_bytes=max_bytes)
    except (ScanParseError, OSError) as exc:
        message = str(exc) if isinstance(exc, ScanParseError) else f"{path.name}: unreadable file"
        return AnalysisResult(file=path.name, ok=False, error=message, analyzer_version=__version__)
    return AnalysisResult(
        file=path.name,
        ok=True,
        devices=scan.devices,
        scan_started=scan.started,
        nmap_args=scan.nmap_args,
        analyzer_version=__version__,
    )


__all__ = ["DEFAULT_MAX_BYTES", "analyze_file"]

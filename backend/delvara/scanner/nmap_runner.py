"""FR-04: run nmap (only the scan step uses sudo; NFR-04)."""

from __future__ import annotations

from pathlib import Path

DEFAULT_RATE = 100


def run_live_scan(target: str, out_xml: Path, *, confirm: bool, rate: int = DEFAULT_RATE) -> Path:
    raise NotImplementedError("engine: run_live_scan")

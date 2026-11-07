"""FR-10/FR-13: diff two scans. Devices are matched by IP, findings by (ip, port, code)."""

from __future__ import annotations

from delvara.models import AnalysisResult, ScanDiff


def diff(prev: AnalysisResult, curr: AnalysisResult, prev_id: int, curr_id: int) -> ScanDiff:
    raise NotImplementedError("product: diff")

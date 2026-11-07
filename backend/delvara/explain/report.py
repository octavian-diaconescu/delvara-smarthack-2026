"""FR-14: one-page HTML report."""

from __future__ import annotations

from delvara.models import AnalysisResult, Lang, ScanDiff


def render_report(result: AnalysisResult, diff: ScanDiff | None, lang: Lang) -> str:
    raise NotImplementedError("explain: render_report")

"""Most dangerous device / what to fix first."""

from __future__ import annotations

from delvara.models import AnalysisResult, Lang, Priority


def rank(result: AnalysisResult, lang: Lang) -> Priority:
    raise NotImplementedError("explain: rank")

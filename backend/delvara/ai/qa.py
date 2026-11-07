"""FR-12: grounded Q&A over one analysis result."""

from __future__ import annotations

from delvara.models import AnalysisResult, Answer, Lang


def answer(question: str, result: AnalysisResult, lang: Lang) -> Answer:
    raise NotImplementedError("explain: answer")

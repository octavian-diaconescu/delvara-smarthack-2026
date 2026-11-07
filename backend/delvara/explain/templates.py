"""FR-07/FR-08: RO/EN templates per finding code (<= 2 sentences, 1-5 steps)."""

from __future__ import annotations

from delvara.models import Explanation, FindingCode, Lang


def explain_template(code: FindingCode, lang: Lang) -> Explanation:
    raise NotImplementedError("explain: explain_template")

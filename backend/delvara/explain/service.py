"""Explanation for one finding (template, or LLM when enabled)."""

from __future__ import annotations

from delvara.models import Device, Explanation, Finding, Lang


def explain(finding: Finding, device: Device | None, lang: Lang) -> Explanation:
    raise NotImplementedError("explain: explain")

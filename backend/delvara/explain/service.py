"""Explanation for one finding (template, or LLM when enabled)."""

from __future__ import annotations

from delvara.explain.templates import explain_template
from delvara.models import Device, Explanation, Finding, Lang


def explain(finding: Finding, device: Device | None, lang: Lang) -> Explanation:
    """Template path only for now; the LLM personalisation lands with plan 02 X5."""
    return explain_template(finding.code, lang)

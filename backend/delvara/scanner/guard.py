"""FR-02: scope guardrail. Refuses anything outside the allowlisted subnet."""

from __future__ import annotations

from delvara.models import ScopeDecision


def check_scope(target: str, allowlist: list[str]) -> ScopeDecision:
    raise NotImplementedError("engine: check_scope")

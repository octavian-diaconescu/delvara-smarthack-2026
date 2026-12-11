"""What the routes call. P1: everything is served from the contract mocks and placeholder fallbacks.

Each method has the same signature it will keep once wired to the engine/explain/history code,
so swapping mocks for real functions never changes a route.
"""

from __future__ import annotations

from pathlib import Path

from delvara.ai.provider import LLMProvider, get_provider
from delvara.api import fallbacks, mocks
from delvara.api.memory_store import MemoryStore
from delvara.api.settings import Settings
from delvara.models import (
    AnalysisResult,
    Answer,
    Device,
    Explanation,
    Finding,
    FindingCode,
    Lang,
    NetworkInfo,
    Priority,
    ScanDiff,
    ScopeDecision,
)


class Services:
    def __init__(self, settings: Settings, store: MemoryStore | None = None) -> None:
        self.settings = settings
        self.store = store if store is not None else MemoryStore()

    # ---- scans
    def analyze_bytes(self, data: bytes, file_name: str) -> AnalysisResult:
        return mocks.for_file_name(self.settings.mocks_dir, file_name)

    def analyze_path(self, path: Path, file_name: str) -> AnalysisResult:
        return mocks.for_file_name(self.settings.mocks_dir, file_name)

    @staticmethod
    def sorted_findings(result: AnalysisResult) -> list[Finding]:
        return sorted(result.findings, key=fallbacks.finding_sort_key)

    # ---- explanations
    def explain(self, finding: Finding, device: Device | None, lang: Lang) -> Explanation:
        return fallbacks.explanation(finding.code, lang)

    def explain_template(self, code: FindingCode, lang: Lang) -> Explanation:
        return fallbacks.explanation(code, lang)

    def rank(self, result: AnalysisResult, lang: Lang) -> Priority:
        return fallbacks.rank(result, lang)

    def report(self, result: AnalysisResult, scan_diff: ScanDiff | None, lang: Lang) -> str:
        return fallbacks.report(result, scan_diff, lang)

    def answer(self, question: str, result: AnalysisResult, lang: Lang) -> Answer:
        return fallbacks.answer(question, result, lang)

    def provider(self) -> LLMProvider:
        return get_provider()

    # ---- history
    def diff(
        self, prev: AnalysisResult, curr: AnalysisResult, prev_id: int, curr_id: int
    ) -> ScanDiff:
        return fallbacks.diff(prev, curr, prev_id, curr_id)

    # ---- guardrail (never scans)
    def check_scope(self, target: str) -> tuple[ScopeDecision, NetworkInfo | None]:
        return fallbacks.check_scope(target, []), None

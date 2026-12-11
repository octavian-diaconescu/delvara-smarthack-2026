"""What the routes call: the engine, explain, AI and history functions behind a thin adapter.

Each dependency is looked up on its module at call time (so it is always the current
implementation) and wrapped by ``_call``: if it still raises ``NotImplementedError`` (stub not
replaced yet) or fails unexpectedly, the route answers with the placeholder from ``fallbacks``
and a warning is logged, so the UI never breaks because another track is late.
"""

from __future__ import annotations

import logging
import shutil
import uuid
from collections.abc import Callable
from pathlib import Path

from delvara import engine
from delvara.ai import provider as ai_provider
from delvara.ai import qa
from delvara.api import fallbacks, mocks
from delvara.api.settings import Settings
from delvara.explain import ranking, templates
from delvara.explain import report as explain_report
from delvara.explain import service as explain_service
from delvara.history import diff as history_diff
from delvara.history.store import HistoryStore, db_path_in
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
from delvara.scanner import guard, netdetect

log = logging.getLogger("delvara.api")


def _call[T](name: str, real: Callable[[], T], fallback: Callable[[], T]) -> T:
    try:
        return real()
    except NotImplementedError:
        log.warning("%s is not implemented yet; serving the placeholder", name)
    except Exception:
        log.exception("%s failed; serving the placeholder", name)
    return fallback()


class Services:
    def __init__(self, settings: Settings, store: HistoryStore | None = None) -> None:
        self.settings = settings
        self.store = store if store is not None else HistoryStore(db_path_in(settings.data_dir))

    # ---- scans
    def analyze_bytes(self, data: bytes, file_name: str) -> AnalysisResult:
        """Write the upload to a private temp dir, analyse it, and always delete it afterwards.

        The raw XML holds full MACs; only the analysed result (masked MACs) is kept (NFR-02).
        ``file_name`` must already be sanitised (base name, safe characters).
        """
        tmp_dir = self.settings.data_dir / "tmp" / uuid.uuid4().hex
        tmp_dir.mkdir(parents=True)
        try:
            path = tmp_dir / file_name
            path.write_bytes(data)
            return self.analyze_path(path, file_name)
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    def analyze_path(self, path: Path, file_name: str) -> AnalysisResult:
        def broken() -> AnalysisResult:
            return AnalysisResult(
                file=file_name,
                ok=False,
                error="Internal analysis error",
                analyzer_version="api",
            )

        def real() -> AnalysisResult:
            return engine.analyze_file(path, max_bytes=self.settings.max_upload_bytes)

        try:
            return real()
        except NotImplementedError:
            log.warning("engine.analyze_file is not implemented yet; serving the mock")
            return mocks.for_file_name(self.settings.mocks_dir, file_name)
        except Exception:
            log.exception("engine.analyze_file raised; storing the scan as failed")
            return broken()

    @staticmethod
    def sorted_findings(result: AnalysisResult) -> list[Finding]:
        return sorted(result.findings, key=fallbacks.finding_sort_key)

    # ---- explanations
    def explain_template(self, code: FindingCode, lang: Lang) -> Explanation:
        return _call(
            "explain_template",
            lambda: templates.explain_template(code, lang),
            lambda: fallbacks.explanation(code, lang),
        )

    def explain(self, finding: Finding, device: Device | None, lang: Lang) -> Explanation:
        return _call(
            "explain",
            lambda: explain_service.explain(finding, device, lang),
            lambda: self.explain_template(finding.code, lang),
        )

    def rank(self, result: AnalysisResult, lang: Lang) -> Priority:
        return _call(
            "rank", lambda: ranking.rank(result, lang), lambda: fallbacks.rank(result, lang)
        )

    def report(self, result: AnalysisResult, scan_diff: ScanDiff | None, lang: Lang) -> str:
        return _call(
            "render_report",
            lambda: explain_report.render_report(result, scan_diff, lang),
            lambda: fallbacks.report(result, scan_diff, lang),
        )

    def answer(self, question: str, result: AnalysisResult, lang: Lang) -> Answer:
        return _call(
            "answer",
            lambda: qa.answer(question, result, lang),
            lambda: fallbacks.answer(question, result, lang),
        )

    def provider(self) -> ai_provider.LLMProvider:
        return _call("get_provider", ai_provider.get_provider, ai_provider.NullProvider)

    # ---- history
    def diff(
        self, prev: AnalysisResult, curr: AnalysisResult, prev_id: int, curr_id: int
    ) -> ScanDiff:
        return _call(
            "diff",
            lambda: history_diff.diff(prev, curr, prev_id, curr_id),
            lambda: fallbacks.diff(prev, curr, prev_id, curr_id),
        )

    # ---- guardrail (never scans)
    def network(self) -> NetworkInfo | None:
        return _call("detect_network", netdetect.detect_network, lambda: None)

    def check_scope(self, target: str) -> tuple[ScopeDecision, NetworkInfo | None]:
        network = self.network()
        allowlist = [network.cidr] if network else []
        decision = _call(
            "check_scope",
            lambda: guard.check_scope(target, allowlist),
            lambda: fallbacks.check_scope(target, allowlist),
        )
        return decision, network

"""Load the contract's mock AnalysisResult files (tests/fixtures/mocks)."""

from __future__ import annotations

from pathlib import Path

from delvara.models import AnalysisResult

ROOT = Path(__file__).resolve().parents[3]
MOCKS = ROOT / "tests" / "fixtures" / "mocks"
MOCK_NAMES = sorted(p.stem for p in MOCKS.glob("*.json"))


def load_mock(name: str) -> AnalysisResult:
    return AnalysisResult.model_validate_json((MOCKS / f"{name}.json").read_text("utf-8"))

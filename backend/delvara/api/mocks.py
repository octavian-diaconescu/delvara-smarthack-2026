"""Contract mock ``AnalysisResult`` files (tests/fixtures/mocks), used until the engine lands."""

from __future__ import annotations

from pathlib import Path

from delvara.models import AnalysisResult

DEFAULT_MOCK = "V1_home_basic"


def available(mocks_dir: Path) -> list[str]:
    return sorted(p.stem for p in mocks_dir.glob("*.json"))


def load(mocks_dir: Path, stem: str) -> AnalysisResult:
    return AnalysisResult.model_validate_json((mocks_dir / f"{stem}.json").read_text("utf-8"))


def for_file_name(mocks_dir: Path, file_name: str) -> AnalysisResult:
    """The mock whose name matches the uploaded file's stem, else V1 (plan P1)."""
    stem = Path(file_name).stem
    names = available(mocks_dir)
    if stem in names:
        return load(mocks_dir, stem)
    lowered = stem.lower()
    for name in names:
        if name.lower() == lowered or lowered.startswith(name.lower()):
            return load(mocks_dir, name)
    return load(mocks_dir, DEFAULT_MOCK)

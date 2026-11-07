"""SQLite history store. Stores masked MACs only (NFR-02)."""

from __future__ import annotations

from pathlib import Path

from delvara.models import AnalysisResult, ScanRecord


class HistoryStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    def add(self, result: AnalysisResult, label: str | None) -> ScanRecord:
        raise NotImplementedError("product: HistoryStore.add")

    def list(self) -> list[ScanRecord]:
        raise NotImplementedError("product: HistoryStore.list")

    def get(self, id: int) -> ScanRecord | None:
        raise NotImplementedError("product: HistoryStore.get")

    def previous(self, id: int) -> ScanRecord | None:
        raise NotImplementedError("product: HistoryStore.previous")

    def delete_all(self) -> int:
        raise NotImplementedError("product: HistoryStore.delete_all")

"""In-memory stand-in for ``history.HistoryStore`` (same interface), used by the mock API (P1)."""

from __future__ import annotations

import threading
from datetime import UTC, datetime

from delvara.models import AnalysisResult, ScanRecord


class MemoryStore:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._records: dict[int, ScanRecord] = {}
        self._next_id = 1

    def add(self, result: AnalysisResult, label: str | None) -> ScanRecord:
        with self._lock:
            record = ScanRecord(
                id=self._next_id,
                file=result.file,
                imported_at=datetime.now(UTC),
                label=label,
                result=result,
            )
            self._records[record.id] = record
            self._next_id += 1
            return record

    def list(self) -> list[ScanRecord]:
        with self._lock:
            return sorted(self._records.values(), key=lambda r: r.id, reverse=True)

    def get(self, id: int) -> ScanRecord | None:
        with self._lock:
            return self._records.get(id)

    def previous(self, id: int) -> ScanRecord | None:
        with self._lock:
            if id not in self._records:
                return None
            earlier = [i for i in self._records if i < id]
            return self._records[max(earlier)] if earlier else None

    def summaries(self) -> list[dict]:
        return [
            {
                "id": r.id,
                "file": r.file,
                "imported_at": r.imported_at,
                "label": r.label,
                "ok": r.result.ok,
                "score": r.result.score,
                "device_count": len(r.result.devices),
                "finding_count": len(r.result.findings),
            }
            for r in self.list()
        ]

    def delete_all(self) -> int:
        with self._lock:
            n = len(self._records)
            self._records.clear()
            return n

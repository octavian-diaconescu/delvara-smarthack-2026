"""SQLite history store. Stores masked MACs only (NFR-02)."""

from __future__ import annotations

import re
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from delvara.models import AnalysisResult, ScanRecord

FULL_MAC = re.compile(r"([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS scans(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    file TEXT NOT NULL,
    label TEXT,
    imported_at TEXT NOT NULL,
    ok INTEGER NOT NULL,
    score INTEGER,
    result_json TEXT NOT NULL
)
"""


def db_path_in(data_dir: Path) -> Path:
    """The history database path; it must live inside ``data_dir``."""
    base = Path(data_dir).resolve()
    path = (base / "history.sqlite").resolve()
    if not path.is_relative_to(base):
        raise ValueError("history database path escapes the data directory")
    return path


def _mask(mac: str) -> str:
    octets = mac.split(":")
    return ":".join(o.upper() for o in octets[:3]) + ":XX:XX:XX"


def _sanitized(result: AnalysisResult) -> AnalysisResult:
    """Return a copy with any full MAC reduced to the masked form."""
    devices = []
    for dev in result.devices:
        if dev.mac_masked and FULL_MAC.search(dev.mac_masked):
            dev = dev.model_copy(update={"mac_masked": _mask(dev.mac_masked)})
        devices.append(dev)
    return result.model_copy(update={"devices": devices})


class _Conn:
    """Short-lived connection: commits on success, always closes (Windows file locks)."""

    def __init__(self, path: Path) -> None:
        self._conn = sqlite3.connect(path, timeout=10, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row

    def __enter__(self) -> sqlite3.Connection:
        return self._conn

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        try:
            if exc_type is None:
                self._conn.commit()
            else:
                self._conn.rollback()
        finally:
            self._conn.close()


class HistoryStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute(_SCHEMA)

    def _connect(self) -> _Conn:
        return _Conn(self.db_path)

    @staticmethod
    def _record(row: sqlite3.Row) -> ScanRecord:
        return ScanRecord(
            id=row["id"],
            file=row["file"],
            imported_at=datetime.fromisoformat(row["imported_at"]),
            label=row["label"],
            result=AnalysisResult.model_validate_json(row["result_json"]),
        )

    def add(self, result: AnalysisResult, label: str | None) -> ScanRecord:
        result = _sanitized(result)
        payload = result.model_dump_json()
        if FULL_MAC.search(payload):
            raise ValueError("refusing to store a full MAC address")
        imported_at = datetime.now(UTC)
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO scans(file, label, imported_at, ok, score, result_json) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    result.file,
                    label,
                    imported_at.isoformat(),
                    1 if result.ok else 0,
                    result.score,
                    payload,
                ),
            )
            new_id = int(cur.lastrowid or 0)
        return ScanRecord(
            id=new_id, file=result.file, imported_at=imported_at, label=label, result=result
        )

    def list(self) -> list[ScanRecord]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM scans ORDER BY id DESC").fetchall()
        return [self._record(r) for r in rows]

    def get(self, id: int) -> ScanRecord | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM scans WHERE id = ?", (id,)).fetchone()
        return self._record(row) if row else None

    def previous(self, id: int) -> ScanRecord | None:
        with self._connect() as conn:
            if conn.execute("SELECT 1 FROM scans WHERE id = ?", (id,)).fetchone() is None:
                return None
            row = conn.execute(
                "SELECT * FROM scans WHERE id < ? ORDER BY id DESC LIMIT 1", (id,)
            ).fetchone()
        return self._record(row) if row else None

    def summaries(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for rec in self.list():
            out.append(
                {
                    "id": rec.id,
                    "file": rec.file,
                    "imported_at": rec.imported_at,
                    "label": rec.label,
                    "ok": rec.result.ok,
                    "score": rec.result.score,
                    "device_count": len(rec.result.devices),
                    "finding_count": len(rec.result.findings),
                }
            )
        return out

    def delete_all(self) -> int:
        """Delete every row (table contents only; never touches any file)."""
        with self._connect() as conn:
            count = conn.execute("DELETE FROM scans").rowcount
        return int(count)

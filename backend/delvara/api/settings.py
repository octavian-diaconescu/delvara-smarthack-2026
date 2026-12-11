"""API settings, read from the environment once at app creation."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_MAX_UPLOAD_BYTES = 50_000_000

# backend/delvara/api/settings.py -> repo root (also /app inside the container).
REPO_ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    inbox_dir: Path
    max_upload_bytes: int
    mocks_dir: Path

    @classmethod
    def from_env(cls) -> Settings:
        data_dir = Path(os.environ.get("DELVARA_DATA_DIR") or REPO_ROOT / "data").resolve()
        inbox_dir = Path(os.environ.get("DELVARA_INBOX_DIR") or data_dir / "inbox").resolve()
        raw_max = os.environ.get("DELVARA_MAX_UPLOAD_BYTES") or ""
        max_upload_bytes = int(raw_max) if raw_max.strip().isdigit() else DEFAULT_MAX_UPLOAD_BYTES
        mocks_dir = Path(
            os.environ.get("DELVARA_MOCKS_DIR") or REPO_ROOT / "tests" / "fixtures" / "mocks"
        ).resolve()
        return cls(
            data_dir=data_dir,
            inbox_dir=inbox_dir,
            max_upload_bytes=max_upload_bytes,
            mocks_dir=mocks_dir,
        )

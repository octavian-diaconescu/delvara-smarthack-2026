from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from delvara.api.app import create_app
from delvara.api.settings import REPO_ROOT, Settings

VALIDATION = REPO_ROOT / "tests" / "fixtures" / "validation" / "public_validation_set"


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    inbox = tmp_path / "data" / "inbox"
    inbox.mkdir(parents=True)
    return Settings(
        data_dir=tmp_path / "data",
        inbox_dir=inbox,
        max_upload_bytes=1_000_000,
        mocks_dir=REPO_ROOT / "tests" / "fixtures" / "mocks",
    )


@pytest.fixture
def client(settings: Settings) -> TestClient:
    return TestClient(create_app(settings))


def upload(client: TestClient, name: str, label: str | None = None) -> dict:
    data = (VALIDATION / name).read_bytes() if (VALIDATION / name).exists() else b"<nmaprun/>"
    form = {"label": label} if label else {}
    res = client.post("/api/scans", files={"file": (name, data, "application/xml")}, data=form)
    assert res.status_code == 201, res.text
    return res.json()

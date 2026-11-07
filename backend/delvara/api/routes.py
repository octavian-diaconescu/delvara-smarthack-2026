"""REST routes of contract §7. All business logic sits behind ``Services`` (see ``services``)."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Body, File, Form, Query, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from delvara import __version__
from delvara.api.errors import ApiError, not_found, too_large
from delvara.api.services import Services
from delvara.models import (
    Answer,
    Device,
    Explanation,
    Finding,
    FindingCode,
    NetworkInfo,
    Priority,
    ScanDiff,
    ScanRecord,
)

router = APIRouter(prefix="/api")

LangQuery = Annotated[Literal["ro", "en"], Query()]
CHUNK = 1024 * 1024
_SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")
# Report pages render untrusted banner text; forbid scripts and remote loads outright.
REPORT_CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; base-uri 'none'"


# --------------------------------------------------------------------------- response shapes


class Health(BaseModel):
    status: str
    version: str


class Config(BaseModel):
    llm_enabled: bool
    llm_provider: str
    languages: list[str]
    max_upload_bytes: int


class ScanSummary(BaseModel):
    id: int
    file: str
    imported_at: datetime
    label: str | None
    ok: bool
    score: int | None
    device_count: int
    finding_count: int


class FindingView(BaseModel):
    finding: Finding
    device: Device | None
    explanation: Explanation


class AskBody(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    lang: Literal["ro", "en"] = "en"


class ImportBody(BaseModel):
    label: str | None = Field(default=None, max_length=100)


class InboxFile(BaseModel):
    name: str
    size: int
    modified: datetime


class ScopeCheck(BaseModel):
    allowed: bool
    target: str
    allowlist: list[str]
    reason_en: str
    reason_ro: str
    network: NetworkInfo | None


class Deleted(BaseModel):
    deleted: int
    inbox_files_deleted: int


class ScanRecordView(ScanRecord):
    """``ScanRecord`` plus a bilingual sentence for failed analyses (``result.ok == False``)."""

    error_en: str | None = None
    error_ro: str | None = None


def _view(record: ScanRecord) -> ScanRecordView:
    view = ScanRecordView(**record.model_dump())
    if not record.result.ok:
        detail = f" ({record.result.error})" if record.result.error else ""
        view.error_en = (
            f"The file {record.file} could not be analysed: it is not a complete, "
            f"valid nmap XML file{detail}."
        )
        view.error_ro = (
            f"Fișierul {record.file} nu a putut fi analizat: nu este un fișier nmap XML "
            f"complet și valid{detail}."
        )
    return view


# --------------------------------------------------------------------------- helpers


def _services(request: Request) -> Services:
    return request.app.state.services


def _record(services: Services, scan_id: int) -> ScanRecord:
    record = services.store.get(scan_id)
    if record is None:
        raise not_found(f"Scan {scan_id}", f"Scanarea {scan_id}")
    return record


def sanitize_file_name(name: str | None) -> str:
    """Base name only, safe characters, bounded length."""
    base = Path((name or "").replace("\\", "/")).name
    cleaned = _SAFE_NAME.sub("_", base).strip("._")[:100]
    if not cleaned:
        raise ApiError(
            400,
            "bad_file_name",
            "The file has no usable name.",
            "Fișierul nu are un nume utilizabil.",
        )
    return cleaned


def _inbox_files(services: Services) -> dict[str, Path]:
    inbox = services.settings.inbox_dir
    if not inbox.is_dir():
        return {}
    return {
        p.name: p
        for p in inbox.iterdir()
        if p.suffix.lower() == ".xml" and p.is_file() and not p.is_symlink()
    }


# --------------------------------------------------------------------------- routes


@router.get("/health", response_model=Health)
def health() -> Health:
    return Health(status="ok", version=__version__)


@router.get("/config", response_model=Config)
def config(request: Request) -> Config:
    services = _services(request)
    provider = services.provider()
    return Config(
        llm_enabled=bool(provider.enabled),
        llm_provider=provider.name,
        languages=["ro", "en"],
        max_upload_bytes=services.settings.max_upload_bytes,
    )


@router.post("/scans", response_model=ScanRecordView, status_code=201)
async def upload_scan(
    request: Request,
    file: Annotated[UploadFile, File()],
    label: Annotated[str | None, Form(max_length=100)] = None,
) -> ScanRecordView:
    services = _services(request)
    limit = services.settings.max_upload_bytes
    name = sanitize_file_name(file.filename)
    chunks: list[bytes] = []
    size = 0
    while chunk := await file.read(CHUNK):
        size += len(chunk)
        if size > limit:
            raise too_large(limit)
        chunks.append(chunk)
    # Analysis and SQLite are blocking: keep them off the event loop.
    result = await run_in_threadpool(services.analyze_bytes, b"".join(chunks), name)
    record = await run_in_threadpool(services.store.add, result, label or None)
    return _view(record)


@router.get("/scans", response_model=list[ScanSummary])
def list_scans(request: Request) -> list[dict]:
    return _services(request).store.summaries()


@router.get("/scans/{scan_id}", response_model=ScanRecordView)
def get_scan(request: Request, scan_id: int) -> ScanRecordView:
    return _view(_record(_services(request), scan_id))


@router.get("/scans/{scan_id}/findings", response_model=list[FindingView])
def scan_findings(request: Request, scan_id: int, lang: LangQuery = "en") -> list[FindingView]:
    services = _services(request)
    result = _record(services, scan_id).result
    devices = {d.ip: d for d in result.devices}
    return [
        FindingView(
            finding=f,
            device=devices.get(f.ip),
            explanation=services.explain(f, devices.get(f.ip), lang),
        )
        for f in services.sorted_findings(result)
    ]


@router.get("/scans/{scan_id}/priority", response_model=Priority)
def scan_priority(request: Request, scan_id: int, lang: LangQuery = "en") -> Priority:
    services = _services(request)
    return services.rank(_record(services, scan_id).result, lang)


@router.get("/scans/{scan_id}/diff", response_model=ScanDiff)
def scan_diff(
    request: Request, scan_id: int, against: Annotated[int | None, Query()] = None
) -> ScanDiff:
    services = _services(request)
    curr = _record(services, scan_id)
    if against is None:
        prev = services.store.previous(scan_id)
        if prev is None:
            raise ApiError(
                404,
                "no_previous_scan",
                "There is no earlier scan to compare with.",
                "Nu există o scanare anterioară cu care să se compare.",
            )
    else:
        prev = _record(services, against)
    return services.diff(prev.result, curr.result, prev.id, curr.id)


@router.get("/scans/{scan_id}/report", response_class=HTMLResponse)
def scan_report(request: Request, scan_id: int, lang: LangQuery = "en") -> HTMLResponse:
    services = _services(request)
    curr = _record(services, scan_id)
    prev = services.store.previous(scan_id)
    scan_diff = services.diff(prev.result, curr.result, prev.id, curr.id) if prev else None
    body = services.report(curr.result, scan_diff, lang)
    return HTMLResponse(
        body,
        headers={"Content-Security-Policy": REPORT_CSP, "X-Content-Type-Options": "nosniff"},
    )


@router.post("/scans/{scan_id}/ask", response_model=Answer)
def scan_ask(request: Request, scan_id: int, body: Annotated[AskBody, Body()]) -> Answer:
    services = _services(request)
    return services.answer(body.question, _record(services, scan_id).result, body.lang)


@router.get("/explanations/{code}", response_model=Explanation)
def explanation(request: Request, code: str, lang: LangQuery = "en") -> Explanation:
    try:
        finding_code = FindingCode(code.upper())
    except ValueError:
        raise not_found(f"Finding code {code[:40]}", f"Codul {code[:40]}") from None
    return _services(request).explain_template(finding_code, lang)


@router.get("/inbox", response_model=list[InboxFile])
def inbox(request: Request) -> list[InboxFile]:
    files = []
    for name, path in sorted(_inbox_files(_services(request)).items()):
        stat = path.stat()
        files.append(
            InboxFile(
                name=name, size=stat.st_size, modified=datetime.fromtimestamp(stat.st_mtime, UTC)
            )
        )
    return sorted(files, key=lambda f: f.modified, reverse=True)


@router.post("/inbox/{name}/import", response_model=ScanRecordView, status_code=201)
def inbox_import(
    request: Request, name: str, body: Annotated[ImportBody | None, Body()] = None
) -> ScanRecordView:
    services = _services(request)
    # The name must be one of the listed files: no path parts, no traversal.
    path = _inbox_files(services).get(name)
    if path is None or Path(name).name != name:
        raise not_found(f"Inbox file {name[:100]}", f"Fișierul {name[:100]} din inbox")
    if path.stat().st_size > services.settings.max_upload_bytes:
        raise too_large(services.settings.max_upload_bytes)
    result = services.analyze_path(path, name)
    return _view(services.store.add(result, body.label if body and body.label else None))


@router.get("/scope/check", response_model=ScopeCheck)
def scope_check(request: Request, target: Annotated[str, Query(max_length=100)]) -> ScopeCheck:
    decision, network = _services(request).check_scope(target)
    return ScopeCheck(**decision.model_dump(), network=network)


@router.delete("/history", response_model=Deleted)
def delete_history(request: Request) -> Deleted:
    services = _services(request)
    deleted = services.store.delete_all()
    inbox_deleted = 0
    for path in _inbox_files(services).values():
        path.unlink(missing_ok=True)
        inbox_deleted += 1
    return Deleted(deleted=deleted, inbox_files_deleted=inbox_deleted)

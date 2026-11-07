"""Error envelope (contract §7): ``{error: {code, message_en, message_ro}}``."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class ApiError(Exception):
    def __init__(self, status: int, code: str, message_en: str, message_ro: str) -> None:
        super().__init__(message_en)
        self.status = status
        self.code = code
        self.message_en = message_en
        self.message_ro = message_ro


def envelope(code: str, message_en: str, message_ro: str) -> dict:
    return {"error": {"code": code, "message_en": message_en, "message_ro": message_ro}}


def error_response(status: int, code: str, message_en: str, message_ro: str) -> JSONResponse:
    return JSONResponse(status_code=status, content=envelope(code, message_en, message_ro))


def not_found(what_en: str, what_ro: str) -> ApiError:
    return ApiError(404, "not_found", f"{what_en} not found.", f"{what_ro} nu a fost găsit.")


def too_large(max_bytes: int) -> ApiError:
    mb = max_bytes / 1_000_000
    return ApiError(
        413,
        "payload_too_large",
        f"The file is too large. The limit is {mb:g} MB.",
        f"Fișierul este prea mare. Limita este {mb:g} MB.",
    )


# Messages for statuses raised by the framework itself (unknown route, wrong method).
_GENERIC = {
    404: ("not_found", "Not found.", "Nu a fost găsit."),
    405: ("method_not_allowed", "Method not allowed.", "Metodă nepermisă."),
    413: ("payload_too_large", "The request is too large.", "Cererea este prea mare."),
}


def install_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError) -> JSONResponse:
        return error_response(exc.status, exc.code, exc.message_en, exc.message_ro)

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code, en, ro = _GENERIC.get(
            exc.status_code, ("bad_request", "Bad request.", "Cerere invalidă.")
        )
        return error_response(exc.status_code, code, en, ro)

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        fields = ", ".join(
            ".".join(str(p) for p in err.get("loc", ()) if p not in ("body", "query", "path"))
            for err in exc.errors()
        )
        detail = f" ({fields})" if fields else ""
        return error_response(
            422,
            "validation_error",
            f"Some request fields are missing or invalid{detail}.",
            f"Unele câmpuri ale cererii lipsesc sau sunt invalide{detail}.",
        )

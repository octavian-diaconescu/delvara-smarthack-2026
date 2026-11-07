"""FastAPI application factory (owner: product). Routes: docs/plans/00-contract.md §7."""

from __future__ import annotations

import os

from fastapi import FastAPI
from starlette.types import ASGIApp, Receive, Scope, Send

from delvara import __version__
from delvara.api.errors import envelope, install_handlers, too_large
from delvara.api.routes import router
from delvara.api.services import Services
from delvara.api.settings import Settings

# Multipart framing (boundaries, headers, the label field) on top of the file itself.
MULTIPART_OVERHEAD = 64 * 1024


class BodySizeLimit:
    """Reject requests whose declared Content-Length is over the limit with 413, before parsing.

    Bodies without a Content-Length (chunked) are still capped while the upload route reads them.
    """

    def __init__(self, app: ASGIApp, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            raw = dict(scope["headers"]).get(b"content-length")
            if raw is not None and raw.isdigit() and int(raw) > self.max_bytes:
                from fastapi.responses import JSONResponse

                err = too_large(self.max_bytes - MULTIPART_OVERHEAD)
                response = JSONResponse(
                    status_code=413, content=envelope(err.code, err.message_en, err.message_ro)
                )
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)


def create_app(settings: Settings | None = None, services: Services | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    app = FastAPI(title="Delvara API", version=__version__)
    app.state.settings = settings
    app.state.services = services or Services(settings)
    install_handlers(app)
    app.include_router(router)
    # No CORS middleware on purpose: the UI reaches the API same-origin through the Vite proxy.
    app.add_middleware(BodySizeLimit, max_bytes=settings.max_upload_bytes + MULTIPART_OVERHEAD)
    return app


app = create_app()


def main() -> None:
    import uvicorn

    uvicorn.run(
        app,
        host=os.environ.get("DELVARA_API_HOST", "127.0.0.1"),
        port=int(os.environ.get("DELVARA_API_PORT", "8000")),
    )

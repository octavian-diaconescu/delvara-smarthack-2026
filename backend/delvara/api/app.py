"""FastAPI application (owner: product).

Contract ships only ``GET /api/health`` so the compose healthcheck passes;
the product track adds every other route from docs/plans/00-contract.md §7.
"""

from __future__ import annotations

from fastapi import FastAPI

from delvara import __version__

app = FastAPI(title="Delvara API", version=__version__)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "version": __version__}


def main() -> None:
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)

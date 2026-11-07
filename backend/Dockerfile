# syntax=docker/dockerfile:1
# Build context: repo root (docker-compose.yml: context ".", dockerfile backend/Dockerfile).

FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS dev
ENV UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT=/app/backend \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
# Non-root user (uid/gid 1000 = compose default UID/GID).
RUN groupadd --gid 1000 app \
 && useradd --uid 1000 --gid 1000 --create-home --shell /usr/sbin/nologin app \
 && mkdir -p /app/backend /app/tests /data/inbox \
 && chown -R app:app /app /data
USER app
WORKDIR /app/backend
# Dependencies first (cached layer), then the project itself (editable).
COPY --chown=app:app backend/pyproject.toml backend/uv.lock backend/.python-version ./
RUN uv sync --frozen --no-install-project
# Source is bind-mounted at run time; it is copied here only so the project installs.
COPY --chown=app:app backend/ ./
RUN uv sync --frozen
WORKDIR /app
EXPOSE 8000
CMD ["uv", "run", "uvicorn", "delvara.api.app:app", "--host", "0.0.0.0", "--port", "8000"]

# CI: same image with the tests and fixtures baked in (no bind mounts needed).
FROM dev AS ci
COPY --chown=app:app tests/ /app/tests/

# Build context is the repo root (see docker-compose.yml) so we can bundle the
# examples/ fixtures alongside the backend.

# ---- Runtime image (production): app + runtime deps only, no test tooling. ----
FROM python:3.12-slim AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app/backend

WORKDIR /app/backend

# Install dependencies first for better layer caching.
COPY backend/requirements.txt ./requirements.txt
RUN pip install --upgrade pip && pip install -r requirements.txt

# Application code + bundled fixtures.
COPY backend/ /app/backend/
COPY examples/ /app/examples/

EXPOSE 8000

# Default command runs the API. The worker service overrides this in compose.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

# ---- Dev/test image: adds pytest, ruff, mypy on top of the runtime image. ----
# Used by the `backend-dev` compose service (profile: dev) for verification.
# Production `backend`/`worker` services build `target: runtime` and never
# include these tools.
FROM runtime AS dev
COPY backend/requirements-dev.txt ./requirements-dev.txt
RUN pip install -r requirements-dev.txt
CMD ["pytest"]



"""FastAPI application entrypoint."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import routes_dashboard, routes_findings, routes_health, routes_reviews
from app.core.config import settings
from app.core.logging import configure_logging, get_logger
from app.db.base import Base
from app.db.session import engine

logger = get_logger(__name__)


def _create_schema_if_needed() -> None:
    """Create tables for SQLite local dev so the app runs with zero setup.

    PostgreSQL deployments use Alembic migrations instead; we only auto-create
    for SQLite to keep the local/demo path frictionless.
    """
    if settings.is_sqlite:
        # Import models so they register on Base.metadata before create_all.
        import app.models  # noqa: F401

        Base.metadata.create_all(bind=engine)
        logger.info("Ensured SQLite schema exists at %s", settings.database_url)


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    _create_schema_if_needed()
    logger.info(
        "%s starting (provider=%s, execution=%s, storage=%s)",
        settings.app_name,
        settings.review_provider,
        settings.review_execution_mode,
        "sqlite" if settings.is_sqlite else "postgresql",
    )
    yield


app = FastAPI(
    title=f"{settings.app_name} API",
    version="0.1.0",
    description="Repo-aware AI code review — analyze a diff, retrieve context, surface findings.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

API_PREFIX = "/api"
app.include_router(routes_health.router, prefix=API_PREFIX)
app.include_router(routes_reviews.router, prefix=API_PREFIX)
app.include_router(routes_findings.router, prefix=API_PREFIX)
app.include_router(routes_dashboard.router, prefix=API_PREFIX)


@app.get("/")
def root() -> dict[str, str]:
    return {"name": settings.app_name, "docs": "/docs", "health": "/api/health"}



"""Health and configuration introspection endpoints."""

from __future__ import annotations

from fastapi import APIRouter

from app.core.config import settings

router = APIRouter(tags=["meta"])


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/config")
def config() -> dict[str, object]:
    """Non-sensitive runtime configuration, useful for the UI and debugging.

    Never exposes secrets — only whether an external provider is configured.
    """
    return {
        "app_name": settings.app_name,
        "env": settings.env,
        "review_provider": settings.review_provider,
        "execution_mode": settings.review_execution_mode,
        "external_provider_available": bool(settings.external_llm_api_key),
        "storage": "sqlite" if settings.is_sqlite else "postgresql",
    }



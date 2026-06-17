"""Application configuration.

Settings are read from environment variables (and an optional ``.env`` file).
The defaults are chosen so the backend runs locally with **no external services
and no paid API keys**: SQLite for storage and inline job execution. Docker
Compose overrides these to use PostgreSQL, Redis, and an RQ worker.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/core/config.py -> repo root is three parents up from this file's package.
BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent
EXAMPLES_DIR = REPO_ROOT / "examples"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "PRSense"
    env: str = "local"
    debug: bool = True

    # Storage. SQLite by default so the app runs with zero infrastructure.
    database_url: str = Field(default=f"sqlite:///{(BACKEND_DIR / 'prsense.db').as_posix()}")

    # Queue. Only used when review_execution_mode == "queue".
    redis_url: str = "redis://localhost:6379/0"

    # "inline" runs the analysis pipeline synchronously inside the request that
    # creates the review (reliable for local demos and tests). "queue" enqueues
    # an RQ job that the worker process picks up.
    review_execution_mode: str = "inline"

    # Provider selection: "local" (deterministic heuristics, default) or
    # "external" (OpenAI-compatible LLM, only used when an API key is present).
    review_provider: str = "local"

    # Optional external LLM provider. Absent by default — the MVP never requires it.
    external_llm_api_key: str | None = None
    external_llm_base_url: str = "https://api.openai.com/v1"
    external_llm_model: str = "gpt-4o-mini"
    external_llm_timeout_seconds: float = 30.0

    # CORS for the Vite dev server / built frontend.
    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:4173", "http://localhost:3000"]

    # Repo context retrieval root. Defaults to the bundled sample repo.
    sample_repo_path: Path = EXAMPLES_DIR / "sample-repo"
    sample_diff_path: Path = EXAMPLES_DIR / "sample-diff.diff"

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_cors(cls, value: object) -> object:
        # Allow a comma-separated string from the environment.
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()



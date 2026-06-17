"""Configuration loaded from the environment.

This is the *correct* pattern the reviewer wants new code to follow: secrets
come from the environment, never from literals checked into source.
"""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str
    api_token: str
    debug: bool


def load_settings() -> Settings:
    return Settings(
        database_url=os.environ.get("DATABASE_URL", "postgresql://localhost/app"),
        api_token=os.environ.get("API_TOKEN", ""),
        debug=os.environ.get("DEBUG", "false").lower() == "true",
    )



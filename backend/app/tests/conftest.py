"""Shared pytest fixtures.

Configures an isolated SQLite database and inline (synchronous) execution
*before* the app is imported, so the whole suite runs with no external services.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

# Must be set before importing anything under `app` (engine binds at import time).
_TMP_DIR = tempfile.mkdtemp(prefix="prsense-test-")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TMP_DIR, 'test.db').as_posix()}"
os.environ["REVIEW_EXECUTION_MODE"] = "inline"
os.environ["REVIEW_PROVIDER"] = "local"
os.environ.pop("EXTERNAL_LLM_API_KEY", None)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import app.models  # noqa: E402,F401  (register models on Base.metadata)
from app.db.base import Base  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import app as fastapi_app  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_database():
    """Recreate the schema before each test for isolation."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def client():
    with TestClient(fastapi_app) as test_client:
        yield test_client



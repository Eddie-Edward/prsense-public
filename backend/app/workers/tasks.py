"""Job functions executed by the RQ worker (or inline).

Kept import-light and side-effect free at module load so the worker can import
it cheaply and the API can call ``run_review_job`` directly in inline mode.
"""

from __future__ import annotations

from app.core.logging import get_logger
from app.db.session import session_scope
from app.services.review.pipeline import run_review_pipeline

logger = get_logger(__name__)


def run_review_job(review_id: int) -> None:
    """Run the full analysis pipeline for a review id in its own DB session."""
    session = session_scope()
    try:
        run_review_pipeline(session, review_id)
    finally:
        session.close()



"""Queue dispatch.

``dispatch_review`` is the single entry point the API uses to start analysis.
It honours ``REVIEW_EXECUTION_MODE``:

  * ``inline``  — run synchronously in-process (default; zero infra, great for demos/tests)
  * ``queue``   — enqueue an RQ job for the worker to pick up

If queue mode is requested but Redis is unreachable, it degrades gracefully to
inline execution so a missing Redis never breaks a demo.
"""

from __future__ import annotations

from app.core.config import settings
from app.core.logging import get_logger
from app.workers.tasks import run_review_job

logger = get_logger(__name__)

QUEUE_NAME = "prsense"


def _enqueue(review_id: int) -> bool:
    """Try to enqueue an RQ job. Returns True on success, False to fall back."""
    try:
        from redis import Redis
        from rq import Queue

        connection = Redis.from_url(settings.redis_url)
        connection.ping()
        queue = Queue(QUEUE_NAME, connection=connection)
        queue.enqueue("app.workers.tasks.run_review_job", review_id, job_timeout=300)
        logger.info("Enqueued review %s on queue '%s'.", review_id, QUEUE_NAME)
        return True
    except Exception as exc:  # noqa: BLE001 - any failure falls back to inline
        logger.warning("Could not enqueue review %s (%s); running inline.", review_id, exc)
        return False


def dispatch_review(review_id: int) -> None:
    if settings.review_execution_mode == "queue" and _enqueue(review_id):
        return
    run_review_job(review_id)



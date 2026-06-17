"""RQ worker entrypoint.

Run with::

    python -m app.workers.worker

Listens on the ``prsense`` queue and executes ``run_review_job`` jobs. Only used
when ``REVIEW_EXECUTION_MODE=queue`` (the Docker Compose default).
"""

from __future__ import annotations

from redis import Redis
from rq import Queue, SimpleWorker, Worker

from app.core.config import settings
from app.core.logging import configure_logging, get_logger
from app.workers.queue import QUEUE_NAME

logger = get_logger(__name__)


def main() -> None:
    configure_logging()
    connection = Redis.from_url(settings.redis_url)
    queue = Queue(QUEUE_NAME, connection=connection)
    # SimpleWorker (no fork) is safer cross-platform; default Worker forks on POSIX.
    worker_cls = Worker if hasattr(__import__("os"), "fork") else SimpleWorker
    logger.info("Starting %s on queue '%s' (%s).", worker_cls.__name__, QUEUE_NAME, settings.redis_url)
    worker = worker_cls([queue], connection=connection)
    worker.work(with_scheduler=False)


if __name__ == "__main__":
    main()



"""Review analysis pipeline.

Orchestrates the end-to-end flow for one review:

    parse diff -> persist files/hunks -> retrieve repo context -> persist snippets
    -> run provider -> persist findings -> update status

It is transactional and idempotent: re-running it for a review clears prior
files/findings/snippets first. It is called both inline (from the API) and from
the RQ worker, so it takes a Session and a review id rather than request state.
"""

from __future__ import annotations

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import get_logger
from app.db.base import utcnow
from app.models import ChangedFile, ContextSnippet, Finding, Hunk, Review
from app.models.enums import FindingStatus, ReviewStatus
from app.services.fixtures import existing_test_file_stems
from app.services.review.context import build_retriever
from app.services.review.diff_parser import parse_diff
from app.services.review.providers import (
    LocalHeuristicProvider,
    ProviderError,
    ReviewInput,
    get_provider,
)

logger = get_logger(__name__)


def _clear_previous_results(session: Session, review_id: int) -> None:
    # Hunks cascade via ChangedFile; delete children explicitly to be backend-agnostic.
    file_ids = [
        fid
        for (fid,) in session.query(ChangedFile.id).filter(ChangedFile.review_id == review_id)
    ]
    if file_ids:
        session.execute(delete(Hunk).where(Hunk.file_id.in_(file_ids)))
    session.execute(delete(ChangedFile).where(ChangedFile.review_id == review_id))
    session.execute(delete(Finding).where(Finding.review_id == review_id))
    session.execute(delete(ContextSnippet).where(ContextSnippet.review_id == review_id))


def run_review_pipeline(session: Session, review_id: int) -> None:
    review = session.get(Review, review_id)
    if review is None:
        logger.warning("run_review_pipeline: review %s not found", review_id)
        return

    review.status = ReviewStatus.RUNNING.value
    review.error = None
    review.updated_at = utcnow()
    session.commit()

    try:
        _clear_previous_results(session, review_id)

        parsed = parse_diff(review.diff_text)

        # Persist changed files + hunks.
        for pf in parsed.files:
            changed = ChangedFile(
                review_id=review.id,
                path=pf.path,
                old_path=pf.old_path,
                change_type=pf.change_type,
                language=pf.language,
                additions=pf.additions,
                deletions=pf.deletions,
                is_binary=pf.is_binary,
            )
            session.add(changed)
            session.flush()  # assign changed.id
            for order, ph in enumerate(pf.hunks):
                session.add(
                    Hunk(
                        file_id=changed.id,
                        order_index=order,
                        old_start=ph.old_start,
                        old_lines=ph.old_lines,
                        new_start=ph.new_start,
                        new_lines=ph.new_lines,
                        section_heading=ph.section_heading,
                        lines=[
                            {
                                "type": ln.type,
                                "old_lineno": ln.old_lineno,
                                "new_lineno": ln.new_lineno,
                                "content": ln.content,
                            }
                            for ln in ph.lines
                        ],
                    )
                )

        # Retrieve repo context.
        retriever = build_retriever(settings.sample_repo_path)
        retrieved = retriever.retrieve(parsed, limit=6)
        for rc in retrieved:
            session.add(
                ContextSnippet(
                    review_id=review.id,
                    file_path=rc.chunk.file_path,
                    start_line=rc.chunk.start_line,
                    end_line=rc.chunk.end_line,
                    symbol=rc.chunk.symbol,
                    reason=rc.reason,
                    score=rc.score,
                    content=rc.chunk.content,
                )
            )

        # Run the provider (with graceful fallback to local).
        payload = ReviewInput(
            diff=parsed,
            diff_text=review.diff_text,
            context=retrieved,
            existing_test_files=existing_test_file_stems(),
        )
        provider = get_provider(settings)
        try:
            raw_findings = provider.review(payload)
            used_provider = provider.name
        except ProviderError as exc:
            logger.warning("Provider %s failed (%s); falling back to local.", provider.name, exc)
            local = LocalHeuristicProvider()
            raw_findings = local.review(payload)
            used_provider = local.name

        for rf in raw_findings:
            session.add(
                Finding(
                    review_id=review.id,
                    rule_id=rf.rule_id,
                    provider=used_provider,
                    file_path=rf.file_path,
                    line_number=rf.line_number,
                    severity=rf.severity,
                    category=rf.category,
                    title=rf.title,
                    explanation=rf.explanation,
                    suggested_fix=rf.suggested_fix,
                    code_snippet=rf.code_snippet,
                    confidence=rf.confidence,
                    status=FindingStatus.OPEN.value,
                )
            )

        review.provider = used_provider
        review.status = ReviewStatus.COMPLETED.value
        review.completed_at = utcnow()
        review.updated_at = utcnow()
        session.commit()
        logger.info(
            "Review %s completed: %d files, %d findings, %d context snippets.",
            review.id,
            len(parsed.files),
            len(raw_findings),
            len(retrieved),
        )
    except Exception as exc:  # noqa: BLE001 - record failure on the review row
        session.rollback()
        review = session.get(Review, review_id)
        if review is not None:
            review.status = ReviewStatus.FAILED.value
            review.error = f"{type(exc).__name__}: {exc}"
            review.updated_at = utcnow()
            session.commit()
        logger.exception("Review %s failed", review_id)
        raise



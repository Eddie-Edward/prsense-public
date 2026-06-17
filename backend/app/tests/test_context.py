"""Tests for repo context retrieval."""

from __future__ import annotations

from app.core.config import settings
from app.services.fixtures import load_sample_diff
from app.services.review.context import KeywordRetriever, build_retriever
from app.services.review.diff_parser import parse_diff


def test_index_is_built_from_sample_repo():
    retriever = KeywordRetriever(settings.sample_repo_path)
    assert retriever.chunk_count > 0


def test_retrieves_relevant_chunks_for_sample_diff():
    retriever = build_retriever(settings.sample_repo_path)
    diff = parse_diff(load_sample_diff())
    results = retriever.retrieve(diff, limit=6)

    assert results, "expected at least one retrieved snippet"
    files = {r.chunk.file_path for r in results}
    # The sample diff imports run_query from app/db.py and edits app/users.py.
    assert any("db.py" in f or "users.py" in f for f in files)

    # Scores are sorted descending and every result carries a human reason.
    scores = [r.score for r in results]
    assert scores == sorted(scores, reverse=True)
    assert all(r.reason for r in results)


def test_missing_repo_returns_no_chunks(tmp_path):
    retriever = KeywordRetriever(tmp_path / "does-not-exist")
    diff = parse_diff(load_sample_diff())
    assert retriever.retrieve(diff) == []


def test_symbol_match_drives_retrieval():
    retriever = build_retriever(settings.sample_repo_path)
    diff = parse_diff(
        "--- a/x.py\n+++ b/x.py\n@@ -0,0 +1,1 @@\n+result = run_query(conn, sql)\n"
    )
    results = retriever.retrieve(diff)
    assert any("db.py" in r.chunk.file_path for r in results)



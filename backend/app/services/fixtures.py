"""Helpers for loading bundled sample data (diff + repo)."""

from __future__ import annotations

from pathlib import Path

from app.core.config import settings


def load_sample_diff() -> str:
    """Return the bundled sample diff text, or a tiny inline fallback."""
    path = settings.sample_diff_path
    if path.exists():
        return path.read_text(encoding="utf-8")
    # Fallback so the "Run sample review" button works even if the file is missing.
    return (
        "--- a/app/service.py\n"
        "+++ b/app/service.py\n"
        "@@ -1,2 +1,4 @@\n"
        " import os\n"
        "+API_KEY = \"aws_key_example_redacted0\"\n"
        "+# TODO: validate input\n"
        " def run():\n"
    )


def existing_test_file_stems(root: Path | None = None) -> set[str]:
    """Collect names of test files present in the repo fixture.

    Used by the 'missing tests' heuristic so it doesn't flag modules that
    already have tests in the repository.
    """
    root = root or settings.sample_repo_path
    stems: set[str] = set()
    if not root.exists():
        return stems
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        name = path.name
        if name.startswith("test_") or name.endswith(("_test.py", ".test.ts", ".spec.ts")):
            stems.add(name)
            stems.add(path.stem)
    return stems



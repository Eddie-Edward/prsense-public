"""Repo context retrieval.

For the MVP this indexes a local repo fixture (``examples/sample-repo`` by
default), splits files into code chunks, and retrieves the chunks most relevant
to a diff using deterministic lexical signals:

  * filename overlap (changed file stems vs. chunk path/symbol)
  * import graph hints (modules imported by changed lines)
  * symbol references (identifiers in added lines vs. chunk symbol)
  * keyword overlap (token overlap between added lines and chunk body)

The :class:`Retriever` interface is deliberately small so an embeddings/vector
backend can be dropped in later without touching the pipeline — it would build
the same :class:`RetrievedChunk` objects from a similarity search instead.
"""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path

from app.services.review.diff_parser import ParsedDiff

_IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_SYMBOL_RE = re.compile(
    r"^\s*(?:export\s+)?(?:async\s+)?(?:def|class|function|interface|type|const|struct|func)\s+([A-Za-z_][A-Za-z0-9_]*)"
)

# Python `import x` / `from x import y`; JS/TS `from 'x'` / `require('x')`.
_PY_IMPORT_RE = re.compile(r"^\s*(?:from\s+([\w.]+)\s+import|import\s+([\w.]+))")
_JS_IMPORT_RE = re.compile(r"""(?:from|require\()\s*['"]([^'"]+)['"]""")

_TEXT_EXTENSIONS = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".go", ".rb", ".java", ".rs",
    ".php", ".c", ".h", ".cpp", ".cs", ".sh", ".sql", ".yml", ".yaml",
    ".json", ".toml", ".md", ".html", ".css",
}
_SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".mypy_cache"}

_STOPWORDS = {
    "the", "and", "for", "with", "this", "that", "from", "import", "return",
    "self", "none", "true", "false", "def", "class", "function", "const",
    "let", "var", "if", "else", "elif", "while", "in", "is", "not", "as",
    "of", "to", "a", "an", "or",
}

_CHUNK_WINDOW = 45  # lines per fallback window chunk


@dataclass
class CodeChunk:
    file_path: str
    start_line: int
    end_line: int
    content: str
    symbol: str | None = None
    tokens: frozenset[str] = field(default_factory=frozenset)


@dataclass
class RetrievedChunk:
    chunk: CodeChunk
    score: float
    reason: str


def _tokenize(text: str) -> set[str]:
    return {
        tok.lower()
        for tok in _IDENT_RE.findall(text)
        if len(tok) > 2 and tok.lower() not in _STOPWORDS
    }


def _chunk_file(rel_path: str, text: str) -> list[CodeChunk]:
    """Split a file into chunks at symbol boundaries, windowing the remainder."""
    lines = text.split("\n")
    if not lines:
        return []

    # Find symbol boundary line indices (0-based).
    boundaries: list[tuple[int, str]] = []
    for idx, line in enumerate(lines):
        m = _SYMBOL_RE.match(line)
        if m:
            boundaries.append((idx, m.group(1)))

    chunks: list[CodeChunk] = []

    if boundaries:
        # Leading section before the first symbol (imports, module docstring).
        if boundaries[0][0] > 0:
            chunks.extend(_window_chunks(rel_path, lines, 0, boundaries[0][0], None))
        for b_index, (start_idx, symbol) in enumerate(boundaries):
            end_idx = (
                boundaries[b_index + 1][0] if b_index + 1 < len(boundaries) else len(lines)
            )
            chunks.extend(_window_chunks(rel_path, lines, start_idx, end_idx, symbol))
    else:
        chunks.extend(_window_chunks(rel_path, lines, 0, len(lines), None))

    return chunks


def _window_chunks(
    rel_path: str, lines: list[str], start: int, end: int, symbol: str | None
) -> list[CodeChunk]:
    out: list[CodeChunk] = []
    pos = start
    while pos < end:
        win_end = min(pos + _CHUNK_WINDOW, end)
        body = "\n".join(lines[pos:win_end])
        if body.strip():
            out.append(
                CodeChunk(
                    file_path=rel_path,
                    start_line=pos + 1,
                    end_line=win_end,
                    content=body,
                    symbol=symbol,
                    tokens=frozenset(_tokenize(body) | ({symbol.lower()} if symbol else set())),
                )
            )
        pos = win_end
    return out


@dataclass
class DiffSignals:
    path_stems: set[str]
    imported_modules: set[str]
    query_tokens: set[str]

    @classmethod
    def from_diff(cls, diff: ParsedDiff) -> DiffSignals:
        stems: set[str] = set()
        imports: set[str] = set()
        tokens: set[str] = set()
        for file in diff.files:
            for candidate in (file.path, file.old_path):
                if candidate:
                    stems.add(Path(candidate).stem.lower())
            for hunk in file.hunks:
                for line in hunk.added_lines:
                    text = line.content
                    tokens |= _tokenize(text)
                    py = _PY_IMPORT_RE.match(text)
                    if py:
                        mod = py.group(1) or py.group(2) or ""
                        if mod:
                            parts = mod.split(".")
                            imports.add(parts[-1].lower())  # e.g. app.db -> "db"
                            imports.add(parts[0].lower())   # e.g. app.db -> "app"
                    for js in _JS_IMPORT_RE.findall(text):
                        imports.add(Path(js).stem.lower())
        imports.discard("")
        return cls(path_stems=stems, imported_modules=imports, query_tokens=tokens)


class Retriever(ABC):
    """Pluggable retrieval interface. Swap in embeddings later by implementing this."""

    @abstractmethod
    def retrieve(self, diff: ParsedDiff, limit: int = 6) -> list[RetrievedChunk]:
        ...


class KeywordRetriever(Retriever):
    """Lexical retriever over a local repo fixture. No external services."""

    def __init__(self, root: Path) -> None:
        self.root = Path(root)
        self._chunks: list[CodeChunk] = []
        if self.root.exists():
            self._build_index()

    def _build_index(self) -> None:
        for path in sorted(self.root.rglob("*")):
            if not path.is_file():
                continue
            if any(part in _SKIP_DIRS for part in path.parts):
                continue
            if path.suffix.lower() not in _TEXT_EXTENSIONS:
                continue
            try:
                if path.stat().st_size > 200_000:
                    continue
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            rel = path.relative_to(self.root).as_posix()
            self._chunks.extend(_chunk_file(rel, text))

    @property
    def chunk_count(self) -> int:
        return len(self._chunks)

    def retrieve(self, diff: ParsedDiff, limit: int = 6) -> list[RetrievedChunk]:
        if not self._chunks:
            return []
        signals = DiffSignals.from_diff(diff)
        scored: list[RetrievedChunk] = []
        for chunk in self._chunks:
            score, reason = self._score(chunk, signals)
            if score > 0:
                scored.append(RetrievedChunk(chunk=chunk, score=round(score, 4), reason=reason))
        scored.sort(key=lambda rc: (rc.score, rc.chunk.file_path, rc.chunk.start_line), reverse=True)
        return scored[:limit]

    @staticmethod
    def _score(chunk: CodeChunk, signals: DiffSignals) -> tuple[float, str]:
        score = 0.0
        reasons: list[str] = []

        chunk_stem = Path(chunk.file_path).stem.lower()
        symbol = (chunk.symbol or "").lower()

        if chunk_stem in signals.path_stems:
            score += 3.0
            reasons.append(f"changed file references {chunk.file_path}")

        if chunk_stem in signals.imported_modules or symbol in signals.imported_modules:
            score += 2.5
            reasons.append(f"imported by the diff ({chunk_stem})")

        if symbol and symbol in signals.query_tokens:
            score += 2.0
            reasons.append(f"symbol '{chunk.symbol}' used in changed lines")

        overlap = signals.query_tokens & chunk.tokens
        if overlap:
            keyword_score = len(overlap) / (len(chunk.tokens) ** 0.5 + 1)
            score += keyword_score
            if not reasons:
                sample = ", ".join(sorted(overlap)[:4])
                reasons.append(f"keyword overlap: {sample}")

        reason = reasons[0] if reasons else "lexical overlap"
        return score, reason


def build_retriever(root: Path) -> Retriever:
    """Factory for the default retriever. Centralizes provider selection."""
    return KeywordRetriever(root)



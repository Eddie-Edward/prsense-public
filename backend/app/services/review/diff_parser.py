"""Unified diff parser.

Turns a raw unified diff (``git diff`` output or a plain ``diff -u``) into a
structured :class:`ParsedDiff` of files, hunks, and individually numbered lines.
It is intentionally dependency-free and deterministic so it is easy to test.

Supported:
  * ``diff --git a/x b/y`` headers and headerless ``---/+++`` diffs
  * added / deleted / modified / renamed files
  * binary files (``Binary files ... differ`` / ``GIT binary patch``)
  * multiple hunks per file with accurate old/new line numbers
  * ``\\ No newline at end of file`` markers
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_HUNK_RE = re.compile(r"^@@+ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@@*(.*)$")

# Map of file extension -> language label used for display and heuristics.
_LANGUAGE_BY_EXT = {
    "py": "python",
    "pyi": "python",
    "js": "javascript",
    "jsx": "javascript",
    "ts": "typescript",
    "tsx": "typescript",
    "go": "go",
    "rb": "ruby",
    "java": "java",
    "kt": "kotlin",
    "rs": "rust",
    "php": "php",
    "c": "c",
    "h": "c",
    "cpp": "cpp",
    "cc": "cpp",
    "cs": "csharp",
    "sh": "shell",
    "bash": "shell",
    "sql": "sql",
    "yml": "yaml",
    "yaml": "yaml",
    "json": "json",
    "toml": "toml",
    "md": "markdown",
    "html": "html",
    "css": "css",
}


@dataclass
class ParsedLine:
    type: str  # "context" | "added" | "removed"
    content: str
    old_lineno: int | None = None
    new_lineno: int | None = None


@dataclass
class ParsedHunk:
    old_start: int
    old_lines: int
    new_start: int
    new_lines: int
    section_heading: str | None = None
    lines: list[ParsedLine] = field(default_factory=list)

    @property
    def added_lines(self) -> list[ParsedLine]:
        return [ln for ln in self.lines if ln.type == "added"]

    @property
    def removed_lines(self) -> list[ParsedLine]:
        return [ln for ln in self.lines if ln.type == "removed"]


@dataclass
class ParsedFile:
    path: str
    old_path: str | None = None
    change_type: str = "modified"
    language: str | None = None
    is_binary: bool = False
    hunks: list[ParsedHunk] = field(default_factory=list)

    @property
    def additions(self) -> int:
        return sum(len(h.added_lines) for h in self.hunks)

    @property
    def deletions(self) -> int:
        return sum(len(h.removed_lines) for h in self.hunks)


@dataclass
class ParsedDiff:
    files: list[ParsedFile] = field(default_factory=list)

    @property
    def is_empty(self) -> bool:
        return not self.files


def _strip_ab_prefix(path: str) -> str:
    path = path.strip()
    # Drop a trailing tab+timestamp that some `diff` implementations emit.
    if "\t" in path:
        path = path.split("\t", 1)[0]
    for prefix in ("a/", "b/"):
        if path.startswith(prefix):
            return path[len(prefix) :]
    return path


def _language_for(path: str | None) -> str | None:
    if not path:
        return None
    _, _, ext = path.rpartition(".")
    return _LANGUAGE_BY_EXT.get(ext.lower()) if ext else None


def _parse_git_header_paths(line: str) -> tuple[str | None, str | None]:
    # `diff --git a/foo b/bar` -> ("foo", "bar"). Best-effort for paths with spaces.
    rest = line[len("diff --git ") :].strip()
    match = re.match(r"^a/(.*) b/(.*)$", rest)
    if match:
        return match.group(1), match.group(2)
    parts = rest.split(" ")
    if len(parts) >= 2:
        return _strip_ab_prefix(parts[0]), _strip_ab_prefix(parts[1])
    return None, None


def parse_diff(diff_text: str) -> ParsedDiff:
    """Parse ``diff_text`` into a :class:`ParsedDiff`."""
    result = ParsedDiff()
    if not diff_text:
        return result

    lines = diff_text.replace("\r\n", "\n").replace("\r", "\n").split("\n")

    current: ParsedFile | None = None
    current_hunk: ParsedHunk | None = None
    old_lineno = 0
    new_lineno = 0
    # Track the header-declared old/new paths separately from `diff --git`.
    header_old: str | None = None
    header_new: str | None = None

    def finalize_file() -> None:
        nonlocal current, current_hunk
        if current is not None:
            result.files.append(current)
        current = None
        current_hunk = None

    def start_file(path: str, old_path: str | None) -> ParsedFile:
        return ParsedFile(
            path=path,
            old_path=old_path,
            language=_language_for(path),
        )

    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]

        if line.startswith("diff --git "):
            finalize_file()
            header_old, header_new = None, None
            a, b = _parse_git_header_paths(line)
            # Provisional path; refined by ---/+++ lines below.
            current = start_file(b or a or "unknown", a)
            i += 1
            continue

        if line.startswith("new file mode"):
            if current is not None:
                current.change_type = "added"
            i += 1
            continue

        if line.startswith("deleted file mode"):
            if current is not None:
                current.change_type = "deleted"
            i += 1
            continue

        if line.startswith("rename from "):
            header_old = line[len("rename from ") :].strip()
            if current is not None:
                current.change_type = "renamed"
            i += 1
            continue

        if line.startswith("rename to "):
            header_new = line[len("rename to ") :].strip()
            if current is not None:
                current.change_type = "renamed"
                current.path = header_new or current.path
                current.old_path = header_old or current.old_path
                current.language = _language_for(current.path)
            i += 1
            continue

        if line.startswith("Binary files ") or line.startswith("GIT binary patch"):
            if current is None:
                current = start_file("unknown", None)
            current.is_binary = True
            i += 1
            continue

        if line.startswith("--- "):
            raw = line[4:].strip()
            if raw == "/dev/null":
                header_old = None
            else:
                header_old = _strip_ab_prefix(raw)
            # Headerless diff: a `---` with no preceding `diff --git` starts a file.
            if current is None:
                current = start_file(header_old or "unknown", header_old)
            else:
                current.old_path = header_old
            i += 1
            continue

        if line.startswith("+++ "):
            raw = line[4:].strip()
            if raw == "/dev/null":
                header_new = None
                if current is not None:
                    current.change_type = "deleted"
            else:
                header_new = _strip_ab_prefix(raw)
            if current is None:
                current = start_file(header_new or "unknown", header_old)
            if current is not None:
                if header_new:
                    current.path = header_new
                    current.language = _language_for(current.path)
                if header_old is None and header_new is not None and current.change_type != "renamed":
                    current.change_type = "added"
                current.old_path = header_old
            i += 1
            continue

        match = _HUNK_RE.match(line)
        if match and current is not None:
            old_start = int(match.group(1))
            old_count = int(match.group(2)) if match.group(2) is not None else 1
            new_start = int(match.group(3))
            new_count = int(match.group(4)) if match.group(4) is not None else 1
            heading = match.group(5).strip() or None
            current_hunk = ParsedHunk(
                old_start=old_start,
                old_lines=old_count,
                new_start=new_start,
                new_lines=new_count,
                section_heading=heading,
            )
            current.hunks.append(current_hunk)
            old_lineno = old_start
            new_lineno = new_start
            i += 1
            continue

        if current_hunk is not None and line and line[0] in {" ", "+", "-", "\\"}:
            marker = line[0]
            content = line[1:]
            if marker == " ":
                current_hunk.lines.append(
                    ParsedLine("context", content, old_lineno, new_lineno)
                )
                old_lineno += 1
                new_lineno += 1
            elif marker == "+":
                current_hunk.lines.append(
                    ParsedLine("added", content, None, new_lineno)
                )
                new_lineno += 1
            elif marker == "-":
                current_hunk.lines.append(
                    ParsedLine("removed", content, old_lineno, None)
                )
                old_lineno += 1
            # marker == "\\": "No newline at end of file" -> metadata, ignore.
            i += 1
            continue

        # Any other line (index, similarity, blank trailer, etc.) is ignored but
        # closes an in-progress hunk so stray lines aren't swallowed.
        if current_hunk is not None and not (line and line[0] in {" ", "+", "-", "\\"}):
            current_hunk = None
        i += 1

    finalize_file()
    return result



"""Deterministic heuristic reviewer.

A set of explainable, regex/AST-light rules that scan the *added* lines of a
diff and emit structured findings. This is the default reviewer and the
ground-truth baseline an LLM provider would be compared against — every finding
is traceable to a rule, a file, and (where possible) a line number.

Each rule documents why it fires and what it suggests. Confidence reflects how
prone the rule is to false positives, not how severe the issue is.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass

from app.services.review.diff_parser import ParsedDiff, ParsedFile

# --------------------------------------------------------------------------- #
# Finding container
# --------------------------------------------------------------------------- #


@dataclass
class RawFinding:
    rule_id: str
    title: str
    explanation: str
    suggested_fix: str
    severity: str  # low | medium | high
    category: str  # bug | security | performance | maintainability | test
    confidence: float
    file_path: str | None = None
    line_number: int | None = None
    code_snippet: str | None = None


@dataclass
class AddedLine:
    file: ParsedFile
    lineno: int
    text: str


# --------------------------------------------------------------------------- #
# Patterns
# --------------------------------------------------------------------------- #

_SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("aws-access-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("github-token", re.compile(r"\b(?:ghp|gho|ghs|ghr)_[0-9A-Za-z]{36}\b")),
    ("github-pat", re.compile(r"\bgithub_pat_[0-9A-Za-z_]{22,}\b")),
    ("slack-token", re.compile(r"\bxox[baprs]-[0-9A-Za-z-]{10,}\b")),
    ("google-api-key", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b")),
    ("stripe-secret-key", re.compile(r"\bsk_live_[0-9A-Za-z]{16,}\b")),
    ("private-key-block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----")),
]

_GENERIC_SECRET_ASSIGN = re.compile(
    r"""(?ix)
    \b(api[_-]?key|secret|secret[_-]?key|token|auth[_-]?token|access[_-]?key|client[_-]?secret)
    \s*[:=]\s*
    ['"]([^'"]{12,})['"]
    """
)
_PASSWORD_ASSIGN = re.compile(
    r"""(?ix)\b(password|passwd|pwd)\s*[:=]\s*['"]([^'"]{4,})['"]"""
)
_ENV_LOOKUP = re.compile(r"(?i)(os\.environ|os\.getenv|getenv|process\.env|config\(|env\()")
_PLACEHOLDER = re.compile(
    r"(?i)(example|changeme|placeholder|your[_-]?|xxxx|redacted|dummy|<[^>]+>|\.\.\.)"
)

_CONN_STRING_CREDS = re.compile(
    r"(?i)\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqp|https?|ftp)://"
    r"[^\s:/'\"]+:[^\s@'\"]+@"
)

_EVAL_EXEC = re.compile(
    r"""(?x)
    (?<![\w.])(?:eval|exec)\s*\(
    | \bos\.system\s*\(
    | \bsubprocess\.(?:call|run|Popen|check_output|check_call)\([^\n]*shell\s*=\s*True
    | \bpickle\.loads\s*\(
    | \byaml\.load\s*\((?![^)]*Loader)
    | \b__import__\s*\(
    | \bnew\s+Function\s*\(
    | \bchild_process\.exec\s*\(
    """
)

_SQL_KEYWORD = re.compile(r"(?i)\b(select|insert\s+into|update\s+|delete\s+from)\b")
_SQL_SINK = re.compile(r"(?i)\.(execute|executemany|executescript|query|raw)\s*\(")
_STRING_INTERP = re.compile(
    r"""(?x) f["'] | \.format\s*\( | ["']\s*% | %\s*[\(\w] | ["']\s*\+ | \+\s*["'] | \$\{ """
)

_USER_INPUT = re.compile(
    r"(?i)\b(request\.(args|form|json|values|data|params|query|get|post|cookies)"
    r"|req\.(body|query|params)"
    r"|flask\.request"
    r"|\.GET\b|\.POST\b)"
)
_DANGEROUS_SINK = re.compile(
    r"(?i)\b(open|os\.path\.join|send_file|Path|subprocess|os\.system|render_template_string)\s*\("
)

_TODO = re.compile(r"(?i)\b(TODO|FIXME|XXX|HACK)\b")

_BROAD_PERMISSION = re.compile(
    r"""(?ix)
    chmod[^\n]*\b0?o?777\b
    | os\.chmod\([^\n]*0o?777
    | \b0o777\b
    | Access-Control-Allow-Origin["'\s:]+\*
    | allow_origins\s*=\s*\[\s*["']\*["']\s*\]
    | ["']Action["']\s*:\s*["']\*["']
    | ["']Resource["']\s*:\s*["']\*["']
    | public-read-write
    """
)

_BARE_EXCEPT = re.compile(r"^\s*except\s*:\s*$")
_BROAD_EXCEPT = re.compile(r"^\s*except\s+(?:Exception|BaseException)\s*(?:as\s+\w+\s*)?:\s*$")
_JS_EMPTY_CATCH = re.compile(r"\bcatch\s*\([^)]*\)\s*\{\s*\}")

_FUNC_DEF = re.compile(r"^\s*(?:export\s+)?(?:async\s+)?(?:def|function|func)\s+([A-Za-z_]\w*)")
_TEST_PATH = re.compile(r"(?i)(^|/)(tests?/|test_|conftest)|(_test|\.test|\.spec)\.")


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #


def _iter_added(diff: ParsedDiff) -> Iterator[AddedLine]:
    for file in diff.files:
        if file.is_binary or file.change_type == "deleted":
            continue
        for hunk in file.hunks:
            for line in hunk.added_lines:
                if line.new_lineno is not None:
                    yield AddedLine(file=file, lineno=line.new_lineno, text=line.content)


def _is_test_file(path: str | None) -> bool:
    return bool(path and _TEST_PATH.search(path))


# --------------------------------------------------------------------------- #
# Rules
# --------------------------------------------------------------------------- #


def _rule_secrets(line: AddedLine) -> Iterable[RawFinding]:
    for rule_suffix, pattern in _SECRET_PATTERNS:
        if pattern.search(line.text):
            yield RawFinding(
                rule_id=f"secret/{rule_suffix}",
                title="Possible hardcoded secret or API key",
                explanation=(
                    f"A value matching a known {rule_suffix.replace('-', ' ')} pattern was added "
                    "in source. Committed credentials are easy to leak via git history and CI logs."
                ),
                suggested_fix="Move the secret to an environment variable or secrets manager and rotate the exposed key.",
                severity="high",
                category="security",
                confidence=0.9,
                file_path=line.file.path,
                line_number=line.lineno,
                code_snippet=line.text.strip(),
            )
            return  # one secret finding per line is enough

    if _ENV_LOOKUP.search(line.text):
        return  # value sourced from env, not hardcoded

    m = _GENERIC_SECRET_ASSIGN.search(line.text)
    if m and not _PLACEHOLDER.search(m.group(2)):
        yield RawFinding(
            rule_id="secret/generic-assignment",
            title="Hardcoded credential assigned in code",
            explanation=(
                f"`{m.group(1)}` is assigned a literal string value. Secrets should not be "
                "stored in source."
            ),
            suggested_fix="Read the value from configuration/environment instead of hardcoding it.",
            severity="high",
            category="security",
            confidence=0.65,
            file_path=line.file.path,
            line_number=line.lineno,
            code_snippet=line.text.strip(),
        )


def _rule_hardcoded_credentials(line: AddedLine) -> Iterable[RawFinding]:
    if _ENV_LOOKUP.search(line.text):
        return
    if _CONN_STRING_CREDS.search(line.text):
        yield RawFinding(
            rule_id="secret/connection-string",
            title="Credentials embedded in connection string",
            explanation="A connection string contains an inline username and password. These leak through logs, error messages, and process listings.",
            suggested_fix="Use a credential-free URL and supply username/password via environment variables.",
            severity="high",
            category="security",
            confidence=0.8,
            file_path=line.file.path,
            line_number=line.lineno,
            code_snippet=line.text.strip(),
        )
        return
    m = _PASSWORD_ASSIGN.search(line.text)
    if m and not _PLACEHOLDER.search(m.group(2)):
        yield RawFinding(
            rule_id="secret/hardcoded-password",
            title="Hardcoded password literal",
            explanation="A password is assigned a literal value in source code.",
            suggested_fix="Load the password from a secret store or environment variable.",
            severity="high",
            category="security",
            confidence=0.6,
            file_path=line.file.path,
            line_number=line.lineno,
            code_snippet=line.text.strip(),
        )


def _rule_eval_exec(line: AddedLine) -> Iterable[RawFinding]:
    if _EVAL_EXEC.search(line.text):
        yield RawFinding(
            rule_id="security/unsafe-exec",
            title="Unsafe dynamic execution",
            explanation="Dynamic execution (eval/exec/os.system/shell=True/pickle/yaml.load) can run attacker-controlled input and lead to remote code execution.",
            suggested_fix="Avoid dynamic execution. Use explicit parsing, `subprocess.run([...], shell=False)`, `yaml.safe_load`, or `json` instead.",
            severity="high",
            category="security",
            confidence=0.75,
            file_path=line.file.path,
            line_number=line.lineno,
            code_snippet=line.text.strip(),
        )


def _rule_sql_injection(line: AddedLine) -> Iterable[RawFinding]:
    text = line.text
    has_sql = bool(_SQL_KEYWORD.search(text))
    has_sink = bool(_SQL_SINK.search(text))
    has_interp = bool(_STRING_INTERP.search(text))
    if (has_sink or has_sql) and has_interp and (has_sql or has_sink):
        if not (has_sql and has_interp):
            return
        yield RawFinding(
            rule_id="security/sql-injection",
            title="SQL built with string interpolation",
            explanation="A SQL statement is assembled using string formatting/concatenation. Interpolating untrusted values enables SQL injection.",
            suggested_fix="Use parameterized queries (e.g. `cursor.execute(sql, (param,))`) or an ORM rather than building SQL strings.",
            severity="high",
            category="security",
            confidence=0.7,
            file_path=line.file.path,
            line_number=line.lineno,
            code_snippet=text.strip(),
        )


def _rule_input_validation(line: AddedLine) -> Iterable[RawFinding]:
    if _USER_INPUT.search(line.text) and _DANGEROUS_SINK.search(line.text):
        yield RawFinding(
            rule_id="security/missing-input-validation",
            title="User input flows into a sensitive sink unvalidated",
            explanation="Request data is passed directly into a filesystem/process sink on the same line with no visible validation, which can enable path traversal or injection.",
            suggested_fix="Validate and normalize the input (allow-list, type/range checks, `os.path.realpath` containment) before using it.",
            severity="medium",
            category="security",
            confidence=0.45,
            file_path=line.file.path,
            line_number=line.lineno,
            code_snippet=line.text.strip(),
        )


def _rule_todo(line: AddedLine) -> Iterable[RawFinding]:
    m = _TODO.search(line.text)
    if m:
        yield RawFinding(
            rule_id="maintainability/todo-comment",
            title=f"{m.group(1).upper()} left in changed code",
            explanation="A TODO/FIXME marker was introduced. These tend to become permanent technical debt and are worth tracking explicitly.",
            suggested_fix="Resolve the item or link it to a tracked issue and reference the issue id in the comment.",
            severity="low",
            category="maintainability",
            confidence=0.95,
            file_path=line.file.path,
            line_number=line.lineno,
            code_snippet=line.text.strip(),
        )


def _rule_broad_permissions(line: AddedLine) -> Iterable[RawFinding]:
    if _BROAD_PERMISSION.search(line.text):
        yield RawFinding(
            rule_id="security/broad-permissions",
            title="Overly broad permissions",
            explanation="World-writable file modes (777), wildcard IAM actions/resources, or `*` CORS origins grant far more access than typically required.",
            suggested_fix="Scope permissions to the minimum required (specific modes, named actions/resources, explicit origin allow-list).",
            severity="medium",
            category="security",
            confidence=0.6,
            file_path=line.file.path,
            line_number=line.lineno,
            code_snippet=line.text.strip(),
        )


_LINE_RULES = (
    _rule_secrets,
    _rule_hardcoded_credentials,
    _rule_eval_exec,
    _rule_sql_injection,
    _rule_input_validation,
    _rule_todo,
    _rule_broad_permissions,
)


def _rule_broad_except(diff: ParsedDiff) -> list[RawFinding]:
    """Block-aware: flags broad/bare except clauses, escalating when the body just swallows."""
    findings: list[RawFinding] = []
    for file in diff.files:
        if file.is_binary:
            continue
        for hunk in file.hunks:
            added = [ln for ln in hunk.added_lines if ln.new_lineno is not None]
            for idx, line in enumerate(added):
                is_bare = bool(_BARE_EXCEPT.match(line.content))
                is_broad = bool(_BROAD_EXCEPT.match(line.content))
                if not (is_bare or is_broad):
                    if _JS_EMPTY_CATCH.search(line.content):
                        findings.append(
                            RawFinding(
                                rule_id="maintainability/empty-catch",
                                title="Empty catch block swallows errors",
                                explanation="A catch block with an empty body silently discards errors, hiding failures from logs and callers.",
                                suggested_fix="Handle, rethrow, or at least log the error inside the catch block.",
                                severity="medium",
                                category="maintainability",
                                confidence=0.7,
                                file_path=file.path,
                                line_number=line.new_lineno,
                                code_snippet=line.content.strip(),
                            )
                        )
                    continue
                swallows = idx + 1 < len(added) and added[idx + 1].content.strip() == "pass"
                findings.append(
                    RawFinding(
                        rule_id="maintainability/broad-except",
                        title="Broad exception handler" + (" swallows the error" if swallows else ""),
                        explanation=(
                            "A bare `except:`" if is_bare else "An `except Exception:`"
                        )
                        + " catches everything"
                        + (
                            " and the body is just `pass`, hiding real failures and masking bugs."
                            if swallows
                            else ", which can hide unexpected errors and complicate debugging."
                        ),
                        suggested_fix="Catch the narrowest exception type you can handle and log or re-raise the rest.",
                        severity="medium" if swallows else "low",
                        category="bug" if swallows else "maintainability",
                        confidence=0.75 if swallows else 0.55,
                        file_path=file.path,
                        line_number=line.new_lineno,
                        code_snippet=line.content.strip(),
                    )
                )
    return findings


def _rule_missing_tests(
    diff: ParsedDiff, existing_test_files: set[str] | None
) -> list[RawFinding]:
    """Flag changed source files that add functions but have no associated test."""
    existing_test_files = existing_test_files or set()
    diff_has_tests = any(_is_test_file(f.path) for f in diff.files)

    findings: list[RawFinding] = []
    for file in diff.files:
        if file.is_binary or file.change_type == "deleted" or _is_test_file(file.path):
            continue
        added_funcs = [
            (ln.new_lineno, _FUNC_DEF.match(ln.content).group(1))  # type: ignore[union-attr]
            for hunk in file.hunks
            for ln in hunk.added_lines
            if ln.new_lineno is not None and _FUNC_DEF.match(ln.content)
        ]
        if not added_funcs:
            continue
        # If the repo already ships a plausible test file for this module, don't nag.
        stem = file.path.rsplit("/", 1)[-1].rsplit(".", 1)[0]
        has_existing_test = any(stem and stem in tf for tf in existing_test_files)
        if diff_has_tests or has_existing_test:
            continue
        names = ", ".join(name for _, name in added_funcs[:5])
        findings.append(
            RawFinding(
                rule_id="test/missing-tests",
                title="Changed functions lack accompanying tests",
                explanation=(
                    f"`{file.path}` adds function(s) ({names}) but the diff touches no test file "
                    "and no matching test file was found in the repository context."
                ),
                suggested_fix=f"Add unit tests covering the new behavior (e.g. tests/test_{stem}.py).",
                severity="medium" if len(added_funcs) > 1 else "low",
                category="test",
                confidence=0.5,
                file_path=file.path,
                line_number=added_funcs[0][0],
                code_snippet=None,
            )
        )
    return findings


# --------------------------------------------------------------------------- #
# Entry point
# --------------------------------------------------------------------------- #


def run_heuristics(
    diff: ParsedDiff, *, existing_test_files: set[str] | None = None
) -> list[RawFinding]:
    """Run all heuristic rules over ``diff`` and return findings sorted by severity."""
    findings: list[RawFinding] = []

    for added in _iter_added(diff):
        for rule in _LINE_RULES:
            findings.extend(rule(added))

    findings.extend(_rule_broad_except(diff))
    findings.extend(_rule_missing_tests(diff, existing_test_files))

    severity_rank = {"high": 0, "medium": 1, "low": 2}
    findings.sort(
        key=lambda f: (
            severity_rank.get(f.severity, 3),
            -f.confidence,
            f.file_path or "",
            f.line_number or 0,
        )
    )
    return findings



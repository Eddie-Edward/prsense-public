"""Tests for the deterministic heuristic reviewer rules."""

from __future__ import annotations

from app.services.review.diff_parser import parse_diff
from app.services.review.heuristics import run_heuristics


def _findings_for(added_body: str, path: str = "app/payments.py"):
    """Build a single-file 'new file' diff from a block of added lines."""
    body = "\n".join(f"+{line}" for line in added_body.split("\n"))
    diff_text = (
        f"diff --git a/{path} b/{path}\n"
        "new file mode 100644\n"
        "--- /dev/null\n"
        f"+++ b/{path}\n"
        f"@@ -0,0 +1,{len(added_body.splitlines())} @@\n"
        f"{body}\n"
    )
    parsed = parse_diff(diff_text)
    return run_heuristics(parsed, existing_test_files=set())


def _rule_ids(findings) -> set[str]:
    return {f.rule_id for f in findings}


def test_detects_aws_secret():
    findings = _findings_for('AWS_KEY = "AKIA" + "IOSFODNN7EXAMPLE"')
    ids = _rule_ids(findings)
    assert "secret/aws-access-key" in ids
    aws = next(f for f in findings if f.rule_id == "secret/aws-access-key")
    assert aws.severity == "high"
    assert aws.category == "security"
    assert aws.line_number == 1


def test_detects_generic_secret_assignment():
    findings = _findings_for('api_key = "abcd1234efgh5678ijkl"')
    assert "secret/generic-assignment" in _rule_ids(findings)


def test_env_sourced_secret_is_not_flagged():
    findings = _findings_for('api_key = os.environ["API_KEY"]')
    assert not any(f.rule_id.startswith("secret/") for f in findings)


def test_connection_string_credentials():
    findings = _findings_for('DB = "postgresql://admin:hunter2pass@db.internal/app"')
    assert "secret/connection-string" in _rule_ids(findings)


def test_unsafe_eval():
    findings = _findings_for("result = eval(user_supplied)")
    assert "security/unsafe-exec" in _rule_ids(findings)


def test_unsafe_subprocess_shell():
    findings = _findings_for('subprocess.call("rm -rf " + path, shell=True)')
    assert "security/unsafe-exec" in _rule_ids(findings)


def test_sql_injection_fstring():
    findings = _findings_for('sql = f"SELECT * FROM t WHERE id = {uid}"')
    assert "security/sql-injection" in _rule_ids(findings)


def test_sql_injection_percent():
    findings = _findings_for('q = "SELECT * FROM t WHERE id = \'%s\'" % uid')
    assert "security/sql-injection" in _rule_ids(findings)


def test_parameterized_sql_not_flagged():
    findings = _findings_for('cursor.execute("SELECT * FROM t WHERE id = ?", (uid,))')
    assert "security/sql-injection" not in _rule_ids(findings)


def test_todo_comment():
    findings = _findings_for("# TODO: handle the error case")
    todo = next(f for f in findings if f.rule_id == "maintainability/todo-comment")
    assert todo.severity == "low"
    assert todo.confidence >= 0.9


def test_broad_except_swallow_escalates():
    body = "try:\n    do_thing()\nexcept Exception:\n    pass"
    findings = _findings_for(body)
    broad = [f for f in findings if f.rule_id == "maintainability/broad-except"]
    assert broad
    assert broad[0].severity == "medium"
    assert broad[0].category == "bug"  # escalated because the body is `pass`


def test_broad_permissions_chmod():
    findings = _findings_for("os.chmod(path, 0o777)")
    assert "security/broad-permissions" in _rule_ids(findings)


def test_missing_input_validation():
    findings = _findings_for('return open(request.args.get("path")).read()')
    assert "security/missing-input-validation" in _rule_ids(findings)


def test_missing_tests_flagged_when_absent():
    findings = _findings_for("def charge(account):\n    return account")
    assert "test/missing-tests" in _rule_ids(findings)


def test_missing_tests_suppressed_when_test_exists():
    diff_text = (
        "diff --git a/app/charge.py b/app/charge.py\n"
        "new file mode 100644\n--- /dev/null\n+++ b/app/charge.py\n"
        "@@ -0,0 +1,2 @@\n+def charge(account):\n+    return account\n"
    )
    parsed = parse_diff(diff_text)
    findings = run_heuristics(parsed, existing_test_files={"test_charge.py", "charge"})
    assert "test/missing-tests" not in {f.rule_id for f in findings}


def test_findings_sorted_high_severity_first():
    body = '# TODO: later\nAWS_KEY = "AKIA" + "IOSFODNN7EXAMPLE"'
    findings = _findings_for(body)
    severities = [f.severity for f in findings]
    assert severities[0] == "high"  # high severity sorts before low


def test_every_finding_has_required_fields():
    body = (
        'AWS_KEY = "aws_key_example_redacted"\n'
        "result = eval(x)\n"
        "# FIXME: broken"
    )
    findings = _findings_for(body)
    assert findings
    for f in findings:
        assert f.title and f.explanation and f.suggested_fix
        assert f.severity in {"low", "medium", "high"}
        assert f.category in {"bug", "security", "performance", "maintainability", "test"}
        assert 0.0 <= f.confidence <= 1.0



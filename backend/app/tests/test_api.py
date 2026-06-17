"""End-to-end API tests (inline execution, SQLite)."""

from __future__ import annotations


def test_health_and_config(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    config = client.get("/api/config").json()
    assert config["review_provider"] == "local"
    assert config["external_provider_available"] is False


def test_create_sample_review_completes_with_findings(client):
    resp = client.post("/api/reviews", json={"name": "Sample run", "use_sample": True})
    assert resp.status_code == 201
    review_id = resp.json()["id"]
    # Inline execution => completed by the time the request returns.
    assert resp.json()["status"] == "completed"

    detail = client.get(f"/api/reviews/{review_id}").json()
    assert detail["status"] == "completed"
    assert detail["files_count"] >= 1
    assert detail["findings_count"] >= 5

    rule_ids = {f["rule_id"] for f in detail["findings"]}
    assert any(r.startswith("secret/") for r in rule_ids)
    assert "security/sql-injection" in rule_ids
    assert "security/unsafe-exec" in rule_ids

    # Context snippets were retrieved from the sample repo.
    assert len(detail["snippets"]) >= 1


def test_create_review_requires_diff(client):
    resp = client.post("/api/reviews", json={"name": "no diff"})
    assert resp.status_code == 422


def test_create_review_with_pasted_diff(client):
    diff = (
        "--- a/x.py\n+++ b/x.py\n@@ -0,0 +1,1 @@\n"
        '+token = "ghp_0123456789012345678901234567890123ab"\n'
    )
    resp = client.post("/api/reviews", json={"name": "pasted", "diff_text": diff})
    review_id = resp.json()["id"]
    detail = client.get(f"/api/reviews/{review_id}").json()
    assert detail["source"] == "pasted"
    assert detail["findings_count"] >= 1


def test_feedback_updates_precision(client):
    review_id = client.post(
        "/api/reviews", json={"name": "feedback", "use_sample": True}
    ).json()["id"]
    detail = client.get(f"/api/reviews/{review_id}").json()
    findings = detail["findings"]

    # Accept the first, dismiss the second.
    client.post(f"/api/findings/{findings[0]['id']}/feedback", json={"status": "accepted"})
    client.post(f"/api/findings/{findings[1]['id']}/feedback", json={"status": "dismissed"})

    updated = client.get(f"/api/reviews/{review_id}").json()
    assert updated["accepted_count"] == 1
    assert updated["dismissed_count"] == 1
    assert updated["precision"] == 0.5


def test_list_reviews(client):
    client.post("/api/reviews", json={"name": "one", "use_sample": True})
    client.post("/api/reviews", json={"name": "two", "use_sample": True})
    reviews = client.get("/api/reviews").json()
    assert len(reviews) == 2
    assert {r["name"] for r in reviews} == {"one", "two"}


def test_export_markdown(client):
    review_id = client.post(
        "/api/reviews", json={"name": "export me", "use_sample": True}
    ).json()["id"]
    resp = client.get(f"/api/reviews/{review_id}/export.md")
    assert resp.status_code == 200
    assert "text/markdown" in resp.headers["content-type"]
    body = resp.text
    assert "# Code Review: export me" in body
    assert "## Findings" in body


def test_dashboard_metrics(client):
    review_id = client.post(
        "/api/reviews", json={"name": "dash", "use_sample": True}
    ).json()["id"]
    detail = client.get(f"/api/reviews/{review_id}").json()
    client.post(
        f"/api/findings/{detail['findings'][0]['id']}/feedback",
        json={"status": "accepted"},
    )

    metrics = client.get("/api/dashboard").json()
    assert metrics["total_reviews"] == 1
    assert metrics["total_findings"] >= 5
    assert metrics["accepted_count"] == 1
    assert metrics["estimated_precision"] == 1.0


def test_delete_review(client):
    review_id = client.post(
        "/api/reviews", json={"name": "delete me", "use_sample": True}
    ).json()["id"]
    assert client.delete(f"/api/reviews/{review_id}").status_code == 204
    assert client.get(f"/api/reviews/{review_id}").status_code == 404


def test_status_endpoint(client):
    review_id = client.post(
        "/api/reviews", json={"name": "status", "use_sample": True}
    ).json()["id"]
    status = client.get(f"/api/reviews/{review_id}/status").json()
    assert status["status"] == "completed"
    assert status["findings_count"] >= 5



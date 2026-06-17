"""Tests for the provider interface and selection."""

from __future__ import annotations

from app.core.config import Settings
from app.services.fixtures import load_sample_diff
from app.services.review.diff_parser import parse_diff
from app.services.review.providers import (
    ExternalLLMProvider,
    LocalHeuristicProvider,
    ReviewInput,
    get_provider,
)


def _payload() -> ReviewInput:
    diff_text = load_sample_diff()
    return ReviewInput(diff=parse_diff(diff_text), diff_text=diff_text)


def test_local_provider_is_always_available():
    assert LocalHeuristicProvider().is_available() is True


def test_local_provider_returns_findings():
    findings = LocalHeuristicProvider().review(_payload())
    assert findings
    assert any(f.category == "security" for f in findings)


def test_external_provider_disabled_without_key():
    config = Settings(external_llm_api_key=None)
    assert ExternalLLMProvider(config).is_available() is False


def test_external_provider_enabled_with_key():
    config = Settings(external_llm_api_key="sk-test", review_provider="external")
    assert ExternalLLMProvider(config).is_available() is True


def test_get_provider_defaults_to_local():
    config = Settings(review_provider="local")
    assert get_provider(config).name == "local"


def test_get_provider_falls_back_to_local_when_external_unconfigured():
    config = Settings(review_provider="external", external_llm_api_key=None)
    # Requested external, but no key -> safe fallback to local.
    assert get_provider(config).name == "local"


def test_get_provider_selects_external_when_configured():
    config = Settings(review_provider="external", external_llm_api_key="sk-test")
    assert get_provider(config).name == "external"


def test_external_response_parsing():
    raw = (
        '[{"rule_id": "llm/bug", "title": "Off-by-one", "explanation": "x", '
        '"suggested_fix": "y", "severity": "high", "category": "bug", '
        '"confidence": 0.8, "file_path": "a.py", "line_number": 12}]'
    )
    findings = ExternalLLMProvider._parse_response(raw)
    assert len(findings) == 1
    assert findings[0].severity == "high"
    assert findings[0].category == "bug"
    assert findings[0].line_number == 12


def test_external_response_parsing_normalizes_invalid_enums():
    raw = '[{"title": "x", "severity": "catastrophic", "category": "nonsense"}]'
    findings = ExternalLLMProvider._parse_response(raw)
    assert findings[0].severity == "low"
    assert findings[0].category == "maintainability"



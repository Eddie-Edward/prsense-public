"""Review provider interface and implementations.

``ReviewProvider`` is the seam that lets the AI layer be swapped without touching
the pipeline, API, or storage:

  * :class:`LocalHeuristicProvider` — the deterministic default. No network, no
    keys. Always available.
  * :class:`ExternalLLMProvider` — an OpenAI-compatible LLM provider that is
    **disabled unless** ``EXTERNAL_LLM_API_KEY`` is set. It is a thin, optional
    stub for the MVP: it builds a prompt from the diff + retrieved context and
    expects a JSON array of findings back. The MVP never requires it.
"""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from app.core.config import Settings
from app.core.config import settings as default_settings
from app.core.logging import get_logger
from app.services.review.context import RetrievedChunk
from app.services.review.diff_parser import ParsedDiff
from app.services.review.heuristics import RawFinding, run_heuristics

logger = get_logger(__name__)

_VALID_SEVERITY = {"low", "medium", "high"}
_VALID_CATEGORY = {"bug", "security", "performance", "maintainability", "test"}


class ProviderError(RuntimeError):
    """Raised when a provider fails to produce findings."""


@dataclass
class ReviewInput:
    """Everything a provider needs to review a change."""

    diff: ParsedDiff
    diff_text: str
    context: list[RetrievedChunk] = field(default_factory=list)
    existing_test_files: set[str] = field(default_factory=set)


class ReviewProvider(ABC):
    name: str = "base"

    @abstractmethod
    def is_available(self) -> bool:
        ...

    @abstractmethod
    def review(self, payload: ReviewInput) -> list[RawFinding]:
        ...


class LocalHeuristicProvider(ReviewProvider):
    name = "local"

    def is_available(self) -> bool:
        return True

    def review(self, payload: ReviewInput) -> list[RawFinding]:
        findings = run_heuristics(
            payload.diff, existing_test_files=payload.existing_test_files
        )
        # Lightly enrich findings with retrieved context so the reviewer feels
        # repo-aware: if a related context file was retrieved, mention it.
        if payload.context:
            top = payload.context[0]
            note = (
                f" Related repo context: `{top.chunk.file_path}`"
                f" (lines {top.chunk.start_line}-{top.chunk.end_line})."
            )
            for finding in findings:
                if finding.category in {"security", "bug"}:
                    finding.explanation += note
                    break
        return findings


class ExternalLLMProvider(ReviewProvider):
    """Optional OpenAI-compatible provider. Off unless an API key is configured."""

    name = "external"

    def __init__(self, config: Settings | None = None) -> None:
        self.config = config or default_settings

    def is_available(self) -> bool:
        return bool(self.config.external_llm_api_key)

    def _build_prompt(self, payload: ReviewInput) -> list[dict[str, str]]:
        context_blocks = "\n\n".join(
            f"# {c.chunk.file_path}:{c.chunk.start_line}-{c.chunk.end_line}\n{c.chunk.content}"
            for c in payload.context[:6]
        )
        system = (
            "You are a senior code reviewer. Return ONLY a JSON array of findings. "
            "Each finding object must have: rule_id, title, explanation, suggested_fix, "
            "severity (low|medium|high), category (bug|security|performance|maintainability|test), "
            "confidence (0-1), file_path, line_number (or null)."
        )
        user = (
            "Review this unified diff. Use the repo context only to inform your reasoning.\n\n"
            f"## Repo context\n{context_blocks or '(none)'}\n\n"
            f"## Diff\n{payload.diff_text}"
        )
        return [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ]

    def review(self, payload: ReviewInput) -> list[RawFinding]:
        if not self.is_available():
            raise ProviderError("ExternalLLMProvider is not configured (no API key).")
        # Imported lazily so the dependency isn't required when the provider is off.
        import httpx

        body = {
            "model": self.config.external_llm_model,
            "messages": self._build_prompt(payload),
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
        }
        try:
            response = httpx.post(
                f"{self.config.external_llm_base_url.rstrip('/')}/chat/completions",
                json=body,
                headers={"Authorization": f"Bearer {self.config.external_llm_api_key}"},
                timeout=self.config.external_llm_timeout_seconds,
            )
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
        except Exception as exc:  # noqa: BLE001 - surfaced to pipeline for fallback
            raise ProviderError(f"External LLM request failed: {exc}") from exc

        return self._parse_response(content)

    @staticmethod
    def _parse_response(content: str) -> list[RawFinding]:
        try:
            data = json.loads(content)
        except json.JSONDecodeError as exc:
            raise ProviderError(f"External LLM returned non-JSON content: {exc}") from exc
        if isinstance(data, dict):
            data = data.get("findings", [])
        findings: list[RawFinding] = []
        for item in data or []:
            if not isinstance(item, dict):
                continue
            severity = str(item.get("severity", "low")).lower()
            category = str(item.get("category", "maintainability")).lower()
            findings.append(
                RawFinding(
                    rule_id=str(item.get("rule_id", "llm/finding")),
                    title=str(item.get("title", "LLM finding")),
                    explanation=str(item.get("explanation", "")),
                    suggested_fix=str(item.get("suggested_fix", "")),
                    severity=severity if severity in _VALID_SEVERITY else "low",
                    category=category if category in _VALID_CATEGORY else "maintainability",
                    confidence=float(item.get("confidence", 0.5) or 0.5),
                    file_path=item.get("file_path"),
                    line_number=item.get("line_number"),
                    code_snippet=item.get("code_snippet"),
                )
            )
        return findings


def get_provider(config: Settings | None = None) -> ReviewProvider:
    """Select a provider from configuration, falling back to local when needed."""
    config = config or default_settings
    if config.review_provider == "external":
        external = ExternalLLMProvider(config)
        if external.is_available():
            return external
        logger.warning(
            "REVIEW_PROVIDER=external but EXTERNAL_LLM_API_KEY is unset; using local provider."
        )
    return LocalHeuristicProvider()


def get_local_provider() -> ReviewProvider:
    return LocalHeuristicProvider()



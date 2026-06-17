# Architecture

PRSense is a small full-stack service that turns a unified diff into structured,
explainable code-review findings. It is built so the "AI" layer is a pluggable
interface — the default is a deterministic local reviewer, and an external LLM
can be added later through environment variables without touching the rest of
the system.

## High-level flow

```
                 ┌─────────────┐
   create review │   React UI  │  poll status / fetch findings
  ───────────────►  (Vite/TS)  ◄───────────────────────────────┐
                 └──────┬──────┘                                │
                        │ POST /api/reviews                     │
                        ▼                                       │
                 ┌─────────────┐   enqueue (queue mode)  ┌──────┴──────┐
                 │  FastAPI    │ ───────────────────────►│  RQ worker  │
                 │   API       │                         └──────┬──────┘
                 └──────┬──────┘   inline mode (default)        │
                        │  run pipeline directly ───────────────┤
                        ▼                                        ▼
                 ┌───────────────────────── Review pipeline ─────────────────────────┐
                 │  1. parse diff      (services/review/diff_parser.py)               │
                 │  2. retrieve context(services/review/context.py)  ◄── examples/    │
                 │  3. run provider    (services/review/providers.py)     sample-repo │
                 │       └─ LocalHeuristicProvider (heuristics.py)  [default]         │
                 │       └─ ExternalLLMProvider     [opt-in, env-gated]               │
                 │  4. persist files, hunks, snippets, findings                       │
                 └────────────────────────────┬──────────────────────────────────────┘
                                               ▼
                                   ┌────────────────────┐
                                   │   PostgreSQL        │  (SQLite locally)
                                   │   reviews/files/    │
                                   │   hunks/findings/   │
                                   │   context_snippets  │
                                   └────────────────────┘
```

## Components

| Layer | Tech | Responsibility |
|-------|------|----------------|
| Frontend | React + TypeScript + Vite + Tailwind | Create reviews, view findings/diff/context, accept/dismiss feedback, dashboard, export Markdown |
| API | FastAPI | REST endpoints, validation, metrics aggregation, Markdown export |
| Review engine | Pure Python | Diff parsing, context retrieval, heuristic rules, provider interface |
| Queue | Redis + RQ | Async job execution (`queue` mode); the API degrades to inline if Redis is down |
| Storage | PostgreSQL + SQLAlchemy + Alembic | Persist reviews and results; SQLite for local/test |

## Data model

- **Review** — one analysis run (name, repo/branches, raw diff, status, provider).
- **ChangedFile** — a file in the diff (path, change type, language, +/− counts).
- **Hunk** — a hunk within a file, including structured per-line data (type + old/new line numbers) stored as JSON for easy rendering.
- **Finding** — a single issue (rule_id, severity, category, title, explanation, suggested fix, confidence, line number, feedback status).
- **ContextSnippet** — a repo chunk retrieved as context (path, line range, symbol, reason, score).

## The review pipeline (`services/review/pipeline.py`)

The pipeline is transactional and idempotent (re-running clears prior results),
and is invoked identically whether inline or from the worker. It:

1. parses the diff into files/hunks/lines,
2. builds a `Retriever` over the repo fixture and pulls the top-N relevant chunks,
3. selects a `ReviewProvider` (`get_provider`) and runs it, falling back to the
   local provider if an external provider errors,
4. persists everything and flips the review to `completed` (or `failed` with the error).

## Retrieval layer (`services/review/context.py`)

`Retriever` is an abstract interface; `KeywordRetriever` is the default. It
chunks files at symbol boundaries (with windowed fallback) and scores chunks
against the diff using filename overlap, import hints, symbol references, and
keyword overlap. An embeddings/vector backend can implement the same interface
and produce the same `RetrievedChunk` objects without changing the pipeline.

## Provider layer (`services/review/providers.py`)

`ReviewProvider` exposes `is_available()` and `review(payload) -> [RawFinding]`.

- `LocalHeuristicProvider` — always available; runs the rules in `heuristics.py`.
- `ExternalLLMProvider` — `is_available()` is `True` only when `EXTERNAL_LLM_API_KEY`
  is set. It builds a prompt from the diff + context and parses a JSON findings
  array from an OpenAI-compatible endpoint. Selection is config-driven and falls
  back to local on any error, so the MVP never requires an external key.

## Execution modes

- `inline` (default): the API runs the pipeline synchronously. Zero infra, ideal
  for local demos and CI.
- `queue`: the API enqueues an RQ job; the worker runs the pipeline. The frontend
  polls `GET /api/reviews/{id}/status` until the review completes.



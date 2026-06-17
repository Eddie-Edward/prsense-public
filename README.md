# PRSense

**Repo-aware AI code review for pull requests and diffs.**

PRSense takes a GitHub-style unified diff (pasted or from a bundled sample),
retrieves relevant context from the surrounding repository, runs a deterministic
reviewer, and produces **structured, explainable findings** — each with a
severity, category, confidence, reasoning, and a suggested fix. You accept or
dismiss findings, and PRSense turns that feedback into a measurable
**review-quality (precision) metric**.

It runs locally with **no paid API keys**. The reviewer is a deterministic local
engine by default; an external LLM provider can be plugged in later through
environment variables without changing the API, storage, or UI.

> This is a portfolio project built to demonstrate full-stack + applied-AI
> engineering: a real diff parser, a pluggable retrieval layer, an explainable
> rule engine, an async worker pipeline, and a polished React dashboard — not a
> chatbot wrapper.

---

## Demo

![PRSense — run a sample review and walk the findings](docs/assets/demo.gif)

_Create a review from a diff, then walk findings → repo context → accept/dismiss → Markdown export. Runs with no API keys._

### Screenshots

**Reviews** — every analyzed diff with status, finding counts, and feedback-driven precision.

![PRSense reviews list](docs/assets/reviews.png)

**Review detail** — findings grouped by severity with reasoning, suggested fixes, retrieved context snippets, and accept/dismiss controls.

![PRSense review detail](docs/assets/review-detail.png)

**Dashboard** — findings by severity and category, plus accepted-vs-dismissed precision across all reviews.

![PRSense dashboard](docs/assets/dashboard.png)

**Real repo diff test** — findings produced from a unified diff generated against a real local repository (see [Real repo smoke test](docs/demo-script.md#real-repo-smoke-test)).

![PRSense reviewing a diff from a real local repository](docs/assets/real-repo-review.png)

---

## Why it's interesting

- **Explainable, not magic.** Every finding maps to a named rule (`secret/aws-access-key`,
  `security/sql-injection`, `maintainability/broad-except`, …) with a confidence
  score. No opaque model output you can't trace.
- **Repo-aware.** A retrieval layer chunks the repo and pulls the snippets most
  relevant to the diff (by filename, imports, symbols, and keyword overlap). It's
  an interface, so embeddings/vector search can drop in later.
- **Pluggable AI.** `ReviewProvider` is the seam. `LocalHeuristicProvider` is the
  default; `ExternalLLMProvider` is env-gated and optional.
- **Measurable quality.** Accept/dismiss feedback yields an estimated precision
  metric per review and across the dashboard.

## Architecture

See **[docs/architecture.md](docs/architecture.md)** for the full diagram and data model.

```
React/Vite UI ──► FastAPI ──► review pipeline ──► PostgreSQL
                     │              │  parse diff → retrieve context → run provider → persist
                     └─(queue)─► Redis + RQ worker ┘
```

- **Frontend:** React + TypeScript + Vite + Tailwind
- **Backend:** FastAPI + SQLAlchemy + Alembic
- **Queue:** Redis + RQ (with an inline fallback)
- **Storage:** PostgreSQL (SQLite for local/test)
- **Infra:** Docker Compose · **CI:** GitHub Actions

## Quickstart

### Option A — Docker Compose (full stack)

```bash
cp .env.example .env          # optional; sensible defaults are baked in
docker compose up --build
```

- Frontend: http://localhost:3000
- API + docs: http://localhost:8000/docs

This brings up PostgreSQL, Redis, the API, an RQ worker (`queue` mode), and the
frontend. Click **▶ Run sample review** to see it work instantly.

### Option B — Local dev (no Docker, no infra)

Backend (SQLite + inline execution — zero setup):

```bash
cd backend
python -m venv .venv && . .venv/Scripts/activate   # Windows
# source .venv/bin/activate                          # macOS/Linux
pip install -r requirements-dev.txt
uvicorn app.main:app --reload                        # http://localhost:8000
```

Frontend (in a second terminal):

```bash
cd frontend
npm install
npm run dev                                           # Vite dev server, local-only
```

The Vite dev server proxies `/api` to the backend, so no CORS setup is needed.

> **Which URL?** When running the app (the Docker stack), open **http://localhost:3000**.
> `http://localhost:5173` is *only* the optional Vite dev server from Option B's
> `npm run dev`; it is not used by the Docker stack.

## How the local reviewer works

The default reviewer ([`backend/app/services/review/heuristics.py`](backend/app/services/review/heuristics.py))
scans the **added** lines of a diff with a set of explainable rules:

| Rule id | Detects | Severity | Category |
|---|---|---|---|
| `secret/*` | AWS / GitHub / Slack / Google / Stripe keys, private-key blocks, generic `api_key=`/`token=` literals | high | security |
| `secret/connection-string`, `secret/hardcoded-password` | credentials embedded in connection strings or password literals | high | security |
| `security/unsafe-exec` | `eval`/`exec`, `os.system`, `shell=True`, `pickle.loads`, `yaml.load`, `new Function` | high | security |
| `security/sql-injection` | SQL assembled via f-strings, `%`, `.format`, or `+` | high | security |
| `security/missing-input-validation` | request data flowing into a filesystem/process sink unvalidated | medium | security |
| `security/broad-permissions` | `chmod 0o777`, wildcard IAM action/resource, `*` CORS origins | medium | security |
| `maintainability/broad-except`, `empty-catch` | broad/bare `except` (escalated when it just `pass`es), empty JS `catch {}` | low–medium | maintainability/bug |
| `maintainability/todo-comment` | `TODO`/`FIXME`/`XXX`/`HACK` introduced in changed code | low | maintainability |
| `test/missing-tests` | changed file adds functions but has no associated test (and none exists in repo) | low–medium | test |

Each finding includes: file path, line number (when available), severity, category,
title, explanation, suggested fix, and a confidence score. Findings are sorted
by severity then confidence. To reduce false positives, secret rules skip values
sourced from the environment (`os.environ`, `process.env`, …) and obvious
placeholders.

### Plugging in an external LLM (optional)

Set these and PRSense will use an OpenAI-compatible endpoint instead, falling
back to local on any error:

```bash
export REVIEW_PROVIDER=external
export EXTERNAL_LLM_API_KEY=sk-...          # never commit this
export EXTERNAL_LLM_BASE_URL=https://api.openai.com/v1
export EXTERNAL_LLM_MODEL=gpt-4o-mini
```

No key, no problem — the MVP never requires one.

## API endpoints

Base path: `/api`

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Liveness check |
| `GET` | `/config` | Non-sensitive runtime config (provider, execution mode, storage) |
| `POST` | `/reviews` | Create a review from `diff_text` or `use_sample: true`; starts analysis |
| `GET` | `/reviews` | List review summaries (status, counts, precision) |
| `GET` | `/reviews/{id}` | Full review: files, hunks, findings, context snippets |
| `GET` | `/reviews/{id}/status` | Lightweight status for polling |
| `POST` | `/reviews/{id}/rerun` | Re-run analysis for a review |
| `GET` | `/reviews/{id}/export.md` | Download a Markdown review summary |
| `DELETE` | `/reviews/{id}` | Delete a review |
| `POST` | `/findings/{id}/feedback` | Set a finding's status (`accepted` / `dismissed` / `open`) |
| `GET` | `/dashboard` | Aggregate metrics across all reviews |

Interactive docs: `http://localhost:8000/docs`.

## Project structure

```
prsense/
├── backend/
│   ├── app/
│   │   ├── api/            # FastAPI routers (reviews, findings, dashboard, health)
│   │   ├── core/           # config, logging
│   │   ├── db/             # engine/session, declarative base
│   │   ├── models/         # SQLAlchemy models + enums
│   │   ├── schemas/        # Pydantic request/response models
│   │   ├── services/
│   │   │   ├── review/     # diff_parser, context, heuristics, providers, pipeline
│   │   │   ├── metrics.py  # summaries + dashboard aggregation
│   │   │   └── markdown_export.py
│   │   ├── workers/        # RQ queue dispatch + worker entrypoint
│   │   ├── tests/          # pytest suite
│   │   └── main.py
│   └── alembic/            # migrations
├── frontend/
│   └── src/
│       ├── components/     # Layout, Badges, FindingCard, DiffView, Ui
│       ├── pages/          # CreateReview, ReviewList, ReviewDetail, Dashboard
│       └── lib/            # api client, types, formatting
├── examples/
│   ├── sample-repo/        # small repo used as retrieval context
│   └── sample-diff.diff    # diff with intentional issues
├── docs/                   # architecture, demo-script, security
├── scripts/                # setup.ps1 / verify.ps1 (Windows verification)
├── Makefile                # setup · test · lint · build · verify · docker-verify
├── docker-compose.yml      # prod stack + dev-only verification services
└── .github/workflows/ci.yml
```

## Testing & quality

There are three equivalent ways to run the checks — pick what fits your setup.

> ⚠️ The **production** containers are intentionally lean: the `backend`/`worker`
> images contain no test tooling and the `frontend` image is Nginx (no Node). So
> `docker compose run --rm backend pytest` or `... frontend npm run build` will
> **not** work. Use the dev-only services below (`backend-dev`, `frontend-dev`)
> or the local commands instead.

**1) Windows (PowerShell) — no toolchain juggling:**

```powershell
powershell -File scripts/setup.ps1     # once: create venv + install all deps
powershell -File scripts/verify.ps1    # ruff + mypy + pytest + typecheck + build
```

**2) make (macOS / Linux / WSL / CI):**

```bash
make setup      # once
make verify     # lint (ruff+mypy) + test (pytest) + build (frontend)
# individually: make test | make lint | make build
```

**3) In Docker (no local Python/Node needed) — uses the dev-only services:**

```bash
make docker-verify
# or directly:
docker compose --profile dev run --rm backend-dev sh -c "ruff check app && mypy app && pytest"
docker compose --profile dev run --rm frontend-dev sh -c "npm ci && npm run typecheck && npm run build"
```

Or run the raw tools yourself — backend from `backend/` with the venv active:

```bash
pytest          # unit + API tests (SQLite, inline)
ruff check app  # lint
mypy app        # types
```

…and the frontend from `frontend/`:

```bash
npm run typecheck
npm run build   # also runs typecheck (tsc --noEmit && vite build)
```

CI runs lint, types, tests, and the frontend build on every push/PR
(see `.github/workflows/ci.yml`).

## Limitations

- **No auth/multi-tenancy.** Don't expose the API publicly as-is.
- **No live GitHub integration yet** — input is a pasted diff or the bundled
  sample (the PR-URL path is on the roadmap).
- The local reviewer is **lexical**, not a full parser/type checker: it favors
  precision-with-explanations over exhaustive coverage, and can miss issues or
  occasionally over-flag. Confidence scores reflect this.
- Retrieval is **keyword-based** in the MVP (no embeddings).
- No benchmark numbers are claimed; the only quality signal is your own
  accept/dismiss feedback.

## Roadmap

- [ ] Fetch diffs directly from a GitHub PR URL (Octokit/REST)
- [ ] Embeddings-based retriever behind the existing `Retriever` interface
- [ ] Tree-sitter parsing for language-aware rules and accurate symbol graphs
- [ ] Inline PR comments via the GitHub API
- [ ] Per-rule precision tracking to tune confidence thresholds
- [ ] AuthN/AuthZ and multi-project organization

## License

MIT — see [LICENSE](LICENSE).



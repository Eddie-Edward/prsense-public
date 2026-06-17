# Security notes

PRSense is a portfolio MVP, not a hardened production service. This document is
honest about what is and isn't protected.

## Secrets handling

- **No secrets are committed.** `.env` and `.env.*` are gitignored; only
  `.env.example` files (with placeholders) are tracked.
- The external LLM provider reads its key from `EXTERNAL_LLM_API_KEY` at runtime
  and is **disabled** when the variable is absent. The key is never logged.
- The `/api/config` endpoint reports only whether an external provider is
  *available* (a boolean) — never the key itself.
- The sample diff intentionally contains **fake** secrets (e.g. the well-known
  `aws_key_example_redacted` placeholder and a sample Stripe test-style key) so the
  detector has something to find. These are not real credentials.

## The diff PRSense analyzes is untrusted input

- The diff is **parsed as text only**. PRSense never executes, imports, or
  `eval`s the code in a submitted diff.
- The retrieval layer reads from a configured local repo fixture, with directory
  skips (`.git`, `node_modules`, …) and a per-file size cap. It does not clone
  remote repositories in the MVP.

## What is intentionally out of scope (MVP)

- **No authentication / authorization.** Anyone who can reach the API can create
  and read reviews. Do not expose it publicly as-is.
- **No multi-tenancy, rate limiting, or audit logging.**
- CORS defaults to localhost origins; widen deliberately.

## Database & deployment

- Compose uses throwaway local credentials (`prsense`/`prsense`) for Postgres.
  Replace them and inject via secrets for any non-local use.
- SQLite is the zero-setup local/test default; PostgreSQL (via Alembic
  migrations) is the intended persistent backend.

## Reporting

This is a learning project. If you spot something worth fixing, open an issue
or PR.



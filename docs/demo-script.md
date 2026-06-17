# Demo script

A ~3-minute walkthrough that shows PRSense end to end. Works with **no API keys**.

## 0. Start the app

Pick one:

- **Docker (recommended):** `docker compose up --build` → open **http://localhost:3000**
- **Local dev:** backend `uvicorn app.main:app --reload` (port 8000) + frontend `npm run dev`
  (the Vite dev server on port 5173 — only for local development, not the Docker stack)

## 1. Run the sample review (instant)

1. Open the app. On the **Reviews** page, click **▶ Run sample review**.
2. You're taken to the review detail page. In `queue` mode you'll briefly see a
   "Analyzing…" state while the worker runs; in `inline` mode it's already done.

> The sample analyzes `examples/sample-diff.diff` (which adds a deliberately
> insecure `app/payments.py`) against `examples/sample-repo`.

## 2. Walk the findings

Point out, in the **Findings** tab:

- **High severity, security:** hardcoded AWS key and Stripe key, a DB connection
  string with embedded credentials, `eval()` of a built command, SQL built via
  f-string and `%` interpolation, world-writable `chmod 0o777`, and a
  `subprocess(..., shell=True)`.
- **Medium:** a broad `except Exception: pass` that swallows errors; user input
  flowing into `open(...)` with no validation.
- **Test:** `payments.py` adds functions but has no test file, so it's flagged —
  while `users.py` is *not* flagged because `tests/test_users.py` exists.
- Each finding shows a **confidence** bar, an **explanation**, a **suggested fix**,
  and the exact **file:line**.

Use the **category chips** to filter (e.g. just `security`).

## 3. Show repo-awareness

Open the **Context** tab: PRSense retrieved chunks from `app/db.py` / `app/users.py`
because the diff imports `run_query` and edits `users.py`. Each snippet shows
*why* it was retrieved and its score — this is the retrieval layer that an
embeddings backend would later plug into.

## 4. Show the diff

Open the **Changed files** tab to see the parsed unified diff with per-line
old/new line numbers and add/remove highlighting.

## 5. Give feedback → drive precision

1. Back in **Findings**, click **✓ Accept** on a couple of real issues and
   **✕ Dismiss** on one you consider noisy.
2. The **Precision** stat updates live (accepted ÷ reviewed).
3. Click **⬇ Export .md** to download a shareable Markdown review summary.

## 6. Dashboard

Go to **Dashboard** to show aggregate metrics: total reviews, findings by
severity and category, accepted vs dismissed, and estimated precision across all
reviews.

## Talking points

- The reviewer is **deterministic and explainable** — every finding maps to a
  named rule, not an opaque model call.
- The **provider interface** means an LLM can be added via env vars without
  changing the API, storage, or UI.
- **Precision is feedback-driven**, giving the product a measurable quality signal.

## Real repo smoke test

Beyond the bundled fixture, PRSense has been exercised against a **diff generated
from a real repository** (my RLArena project). The workflow is fully local and
uses PRSense's existing pasted-diff input — there is **no live GitHub
integration**; see the note at the end.

1. **Clone a real repo locally** and enter it:

   ```bash
   git clone https://github.com/Eddie-Edward/RLArena.git
   cd RLArena
   ```

2. **Create a throwaway test branch:**

   ```bash
   git checkout -b prsense-smoke-test
   ```

3. **Add an intentionally risky demo file.** Write a small file that contains
   patterns the reviewer is designed to catch — for example a hardcoded-looking
   credential assignment, an `eval()` of a constructed string, a SQL query built
   by string interpolation, and a broad `except: pass`. *Use placeholder values
   only — never commit real credentials.*

4. **Generate a unified diff** of the branch against the base:

   ```bash
   git add path/to/risky_demo.py
   git commit -m "Add intentionally risky demo file (smoke test)"
   git diff main..prsense-smoke-test > prsense-smoke.diff
   ```

5. **Paste the diff into PRSense.** Open the app, go to **New review**, paste the
   contents of `prsense-smoke.diff`, and (optionally) fill in the repo URL and the
   base/head branch names for labeling. Click **Create review**.

6. **Result.** PRSense parsed the diff into files/hunks/lines, retrieved relevant
   chunks from the repository as context, and produced findings across the
   security/maintainability/test categories — each with a severity, confidence,
   explanation, and suggested fix. Accepting the genuine issues and dismissing the
   noisy ones updated the **precision** metric (accepted ÷ reviewed) on the review
   and the dashboard.

> **Scope / roadmap:** this test feeds PRSense a diff produced locally with
> `git diff`. PRSense does **not** fetch GitHub pull requests directly yet —
> live GitHub PR ingestion (analyze by PR URL) is on the [roadmap](../README.md#roadmap).



import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { ErrorBanner } from "../components/Ui";
import { api } from "../lib/api";

export function CreateReview() {
  const navigate = useNavigate();
  const [name, setName] = useState("");
  const [repoUrl, setRepoUrl] = useState("");
  const [baseBranch, setBaseBranch] = useState("main");
  const [headBranch, setHeadBranch] = useState("");
  const [diffText, setDiffText] = useState("");
  const [useSample, setUseSample] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(sample: boolean) {
    setError(null);
    setSubmitting(true);
    try {
      const { id } = await api.createReview({
        name: name.trim() || (sample ? "Sample review" : "Untitled review"),
        repo_url: repoUrl || undefined,
        base_branch: baseBranch || undefined,
        head_branch: headBranch || undefined,
        diff_text: sample ? undefined : diffText,
        use_sample: sample,
      });
      navigate(`/reviews/${id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create review.");
      setSubmitting(false);
    }
  }

  return (
    <div className="mx-auto max-w-3xl">
      <div className="mb-6 flex items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-white">New review</h1>
          <p className="mt-1 text-sm text-ink-400">
            Paste a unified diff, or run the bundled sample to see PRSense end-to-end.
          </p>
        </div>
        <button
          className="btn-ghost"
          disabled={submitting}
          onClick={() => submit(true)}
          title="Analyze the bundled sample diff against the sample repo"
        >
          ▶ Run sample review
        </button>
      </div>

      {error && (
        <div className="mb-4">
          <ErrorBanner message={error} />
        </div>
      )}

      <form
        className="card space-y-5 p-6"
        onSubmit={(e) => {
          e.preventDefault();
          submit(false);
        }}
      >
        <div>
          <label className="label" htmlFor="name">
            Review name
          </label>
          <input
            id="name"
            className="input"
            placeholder="Add payments module"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
        </div>

        <div>
          <label className="label" htmlFor="repo">
            Repository URL <span className="text-ink-500">(optional)</span>
          </label>
          <input
            id="repo"
            className="input"
            placeholder="https://github.com/acme/app"
            value={repoUrl}
            onChange={(e) => setRepoUrl(e.target.value)}
          />
        </div>

        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="label" htmlFor="base">
              Base branch
            </label>
            <input
              id="base"
              className="input"
              placeholder="main"
              value={baseBranch}
              onChange={(e) => setBaseBranch(e.target.value)}
            />
          </div>
          <div>
            <label className="label" htmlFor="head">
              Head branch
            </label>
            <input
              id="head"
              className="input"
              placeholder="feature/payments"
              value={headBranch}
              onChange={(e) => setHeadBranch(e.target.value)}
            />
          </div>
        </div>

        <label className="flex items-center gap-2 text-sm text-ink-300">
          <input
            type="checkbox"
            className="h-4 w-4 rounded border-ink-600 bg-ink-950"
            checked={useSample}
            onChange={(e) => setUseSample(e.target.checked)}
          />
          Use the bundled sample diff instead of pasting one
        </label>

        <div>
          <label className="label" htmlFor="diff">
            Unified diff
          </label>
          <textarea
            id="diff"
            className="input min-h-[220px] font-mono text-xs"
            placeholder="diff --git a/app/payments.py b/app/payments.py..."
            value={diffText}
            disabled={useSample}
            onChange={(e) => setDiffText(e.target.value)}
          />
          {useSample && (
            <p className="mt-1.5 text-xs text-ink-500">
              The bundled sample diff will be used; the textarea is ignored.
            </p>
          )}
        </div>

        <div className="flex items-center justify-end gap-2">
          <button
            type="button"
            className="btn-ghost"
            disabled={submitting}
            onClick={() => submit(useSample)}
          >
            {useSample ? "Run sample review" : "Analyze diff"}
          </button>
          <button type="submit" className="btn-primary" disabled={submitting || useSample}>
            {submitting ? "Analyzing…" : "Create review"}
          </button>
        </div>
      </form>
    </div>
  );
}



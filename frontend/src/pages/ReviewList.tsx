import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { StatusBadge } from "../components/Badges";
import { EmptyState, ErrorBanner, Spinner } from "../components/Ui";
import { api } from "../lib/api";
import { formatDate, formatPercent } from "../lib/format";
import type { ReviewSummary } from "../lib/types";

export function ReviewList() {
  const navigate = useNavigate();
  const [reviews, setReviews] = useState<ReviewSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [runningSample, setRunningSample] = useState(false);

  async function load() {
    try {
      setReviews(await api.listReviews());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load reviews.");
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function runSample() {
    setRunningSample(true);
    try {
      const { id } = await api.createReview({ name: "Sample review", use_sample: true });
      navigate(`/reviews/${id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run sample.");
      setRunningSample(false);
    }
  }

  return (
    <div>
      <div className="mb-6 flex items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-white">Reviews</h1>
          <p className="mt-1 text-sm text-ink-400">
            Every analyzed diff, with findings and reviewer precision.
          </p>
        </div>
        <button className="btn-ghost" disabled={runningSample} onClick={runSample}>
          {runningSample ? "Running…" : "▶ Run sample review"}
        </button>
      </div>

      {error && (
        <div className="mb-4">
          <ErrorBanner message={error} />
        </div>
      )}

      {reviews === null ? (
        <div className="card p-6">
          <Spinner label="Loading reviews…" />
        </div>
      ) : reviews.length === 0 ? (
        <EmptyState
          title="No reviews yet"
          description="Create a review from a pasted diff, or run the bundled sample to see PRSense in action."
          action={
            <div className="flex items-center justify-center gap-2">
              <button className="btn-primary" onClick={runSample}>
                ▶ Run sample review
              </button>
              <Link to="/new" className="btn-ghost">
                New review
              </Link>
            </div>
          }
        />
      ) : (
        <div className="card overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-ink-800 text-left text-xs uppercase tracking-wide text-ink-500">
                <th className="px-4 py-3 font-medium">Review</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 text-right font-medium">Findings</th>
                <th className="px-4 py-3 text-right font-medium">High</th>
                <th className="px-4 py-3 text-right font-medium">Precision</th>
                <th className="px-4 py-3 text-right font-medium">Created</th>
              </tr>
            </thead>
            <tbody>
              {reviews.map((r) => (
                <tr
                  key={r.id}
                  className="cursor-pointer border-b border-ink-800/60 last:border-0 hover:bg-ink-800/40"
                  onClick={() => navigate(`/reviews/${r.id}`)}
                >
                  <td className="px-4 py-3">
                    <div className="font-medium text-white">{r.name}</div>
                    <div className="text-xs text-ink-500">
                      {r.source === "sample" ? "sample diff" : "pasted diff"} · {r.files_count} files
                    </div>
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge status={r.status} />
                  </td>
                  <td className="px-4 py-3 text-right tabular-nums">{r.findings_count}</td>
                  <td className="px-4 py-3 text-right tabular-nums">
                    {r.high_severity_count > 0 ? (
                      <span className="text-red-300">{r.high_severity_count}</span>
                    ) : (
                      <span className="text-ink-500">0</span>
                    )}
                  </td>
                  <td className="px-4 py-3 text-right tabular-nums text-ink-300">
                    {formatPercent(r.precision)}
                  </td>
                  <td className="px-4 py-3 text-right text-xs text-ink-500">
                    {formatDate(r.created_at)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}



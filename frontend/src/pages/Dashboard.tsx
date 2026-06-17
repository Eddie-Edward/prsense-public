import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { EmptyState, ErrorBanner, SeverityMeter, Spinner, StatCard } from "../components/Ui";
import { api } from "../lib/api";
import { formatPercent } from "../lib/format";
import type { DashboardMetrics } from "../lib/types";

const categoryColors: Record<string, string> = {
  security: "bg-rose-500",
  bug: "bg-orange-500",
  performance: "bg-violet-500",
  maintainability: "bg-teal-500",
  test: "bg-indigo-500",
};

export function Dashboard() {
  const [metrics, setMetrics] = useState<DashboardMetrics | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getDashboard()
      .then(setMetrics)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load metrics."));
  }, []);

  if (error) return <ErrorBanner message={error} />;
  if (!metrics) {
    return (
      <div className="card p-6">
        <Spinner label="Loading metrics…" />
      </div>
    );
  }

  if (metrics.total_reviews === 0) {
    return (
      <EmptyState
        title="No data yet"
        description="Run a review to populate review-quality metrics."
        action={
          <Link to="/new" className="btn-primary">
            Create a review
          </Link>
        }
      />
    );
  }

  const sev = metrics.findings_by_severity;
  const maxCategory = Math.max(1, ...Object.values(metrics.findings_by_category));

  return (
    <div>
      <h1 className="text-2xl font-semibold text-white">Dashboard</h1>
      <p className="mt-1 text-sm text-ink-400">
        Aggregate review-quality metrics across all reviews. Precision is feedback-driven:
        accepted findings divided by reviewed (accepted + dismissed).
      </p>

      <div className="mt-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard label="Total reviews" value={metrics.total_reviews} />
        <StatCard
          label="Total findings"
          value={metrics.total_findings}
          hint={`${sev.high ?? 0} high · ${sev.medium ?? 0} medium · ${sev.low ?? 0} low`}
        />
        <StatCard
          label="Estimated precision"
          value={formatPercent(metrics.estimated_precision)}
          hint={`${metrics.accepted_count} accepted / ${metrics.reviewed_count} reviewed`}
        />
        <StatCard
          label="Feedback given"
          value={metrics.reviewed_count}
          hint={`${metrics.open_count} still open`}
        />
      </div>

      <div className="mt-6 grid gap-4 lg:grid-cols-2">
        <div className="card p-5">
          <h2 className="mb-4 text-sm font-semibold text-ink-200">Findings by severity</h2>
          <SeverityMeter high={sev.high ?? 0} medium={sev.medium ?? 0} low={sev.low ?? 0} />
          <div className="mt-4 grid grid-cols-3 gap-3 text-center">
            <SeverityStat label="High" value={sev.high ?? 0} dot="bg-red-500" />
            <SeverityStat label="Medium" value={sev.medium ?? 0} dot="bg-amber-500" />
            <SeverityStat label="Low" value={sev.low ?? 0} dot="bg-sky-500" />
          </div>
        </div>

        <div className="card p-5">
          <h2 className="mb-4 text-sm font-semibold text-ink-200">Findings by category</h2>
          <div className="space-y-2.5">
            {Object.entries(metrics.findings_by_category).map(([category, count]) => (
              <div key={category} className="flex items-center gap-3">
                <span className="w-28 text-xs capitalize text-ink-400">{category}</span>
                <div className="h-2 flex-1 overflow-hidden rounded-full bg-ink-800">
                  <div
                    className={`h-full rounded-full ${categoryColors[category] ?? "bg-ink-500"}`}
                    style={{ width: `${(count / maxCategory) * 100}%` }}
                  />
                </div>
                <span className="w-6 text-right text-xs tabular-nums text-ink-300">{count}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="card p-5">
          <h2 className="mb-4 text-sm font-semibold text-ink-200">Accepted vs dismissed</h2>
          <div className="flex h-3 overflow-hidden rounded-full bg-ink-800">
            {metrics.accepted_count > 0 && (
              <div
                className="bg-emerald-500"
                style={{
                  width: `${(metrics.accepted_count / Math.max(1, metrics.reviewed_count)) * 100}%`,
                }}
              />
            )}
            {metrics.dismissed_count > 0 && (
              <div
                className="bg-ink-500"
                style={{
                  width: `${(metrics.dismissed_count / Math.max(1, metrics.reviewed_count)) * 100}%`,
                }}
              />
            )}
          </div>
          <div className="mt-4 flex items-center justify-around text-center">
            <SeverityStat label="Accepted" value={metrics.accepted_count} dot="bg-emerald-500" />
            <SeverityStat label="Dismissed" value={metrics.dismissed_count} dot="bg-ink-500" />
            <SeverityStat label="Open" value={metrics.open_count} dot="bg-brand-500" />
          </div>
        </div>

        <div className="card p-5">
          <h2 className="mb-4 text-sm font-semibold text-ink-200">Reviews by status</h2>
          <div className="space-y-2.5">
            {Object.entries(metrics.reviews_by_status).map(([status, count]) => (
              <div key={status} className="flex items-center justify-between text-sm">
                <span className="capitalize text-ink-300">{status}</span>
                <span className="tabular-nums text-ink-200">{count}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

function SeverityStat({ label, value, dot }: { label: string; value: number; dot: string }) {
  return (
    <div>
      <div className="flex items-center justify-center gap-1.5">
        <span className={`h-2 w-2 rounded-full ${dot}`} />
        <span className="text-xs text-ink-400">{label}</span>
      </div>
      <div className="mt-1 text-xl font-semibold text-white">{value}</div>
    </div>
  );
}



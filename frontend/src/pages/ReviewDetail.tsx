import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { SeverityBadge, StatusBadge } from "../components/Badges";
import { DiffView } from "../components/DiffView";
import { FindingCard } from "../components/FindingCard";
import { EmptyState, ErrorBanner, SeverityMeter, Spinner, StatCard } from "../components/Ui";
import { api } from "../lib/api";
import { formatPercent, severityOrder } from "../lib/format";
import type { Category, FindingStatus, ReviewDetail as ReviewDetailType } from "../lib/types";
import { useCallbackRef } from "../lib/useCallbackRef";

type Tab = "findings" | "files" | "context";

export function ReviewDetail() {
  const { id } = useParams();
  const reviewId = Number(id);
  const navigate = useNavigate();

  const [review, setReview] = useState<ReviewDetailType | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("findings");
  const [categoryFilter, setCategoryFilter] = useState<Category | "all">("all");
  const pollRef = useRef<number | null>(null);

  const loadDetail = useCallbackRef(async () => {
    try {
      const detail = await api.getReview(reviewId);
      setReview(detail);
      return detail.status;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load review.");
      return "failed";
    }
  });

  useEffect(() => {
    let cancelled = false;

    function stopPolling() {
      if (pollRef.current !== null) {
        window.clearInterval(pollRef.current);
        pollRef.current = null;
      }
    }

    loadDetail().then((status) => {
      if (cancelled) return;
      if (status === "pending" || status === "running") {
        pollRef.current = window.setInterval(async () => {
          const s = await api.getReviewStatus(reviewId).catch(() => null);
          if (s && (s.status === "completed" || s.status === "failed")) {
            stopPolling();
            loadDetail();
          }
        }, 1200);
      }
    });

    return () => {
      cancelled = true;
      stopPolling();
    };
  }, [reviewId, loadDetail]);

  async function onFeedback(findingId: number, status: FindingStatus) {
    const updated = await api.submitFeedback(findingId, status);
    setReview((prev) =>
      prev
        ? { ...prev, findings: prev.findings.map((f) => (f.id === findingId ? updated : f)) }
        : prev,
    );
  }

  async function rerun() {
    await api.rerunReview(reviewId);
    await loadDetail();
    navigate(0); // simplest reliable way to restart polling
  }

  async function remove() {
    if (!window.confirm("Delete this review?")) return;
    await api.deleteReview(reviewId);
    navigate("/");
  }

  const stats = useMemo(() => {
    const findings = review?.findings ?? [];
    const accepted = findings.filter((f) => f.status === "accepted").length;
    const dismissed = findings.filter((f) => f.status === "dismissed").length;
    const reviewed = accepted + dismissed;
    return {
      total: findings.length,
      high: findings.filter((f) => f.severity === "high").length,
      medium: findings.filter((f) => f.severity === "medium").length,
      low: findings.filter((f) => f.severity === "low").length,
      accepted,
      dismissed,
      precision: reviewed ? accepted / reviewed : null,
    };
  }, [review]);

  if (error && !review) {
    return <ErrorBanner message={error} />;
  }

  if (!review) {
    return (
      <div className="card p-6">
        <Spinner label="Loading review…" />
      </div>
    );
  }

  const isProcessing = review.status === "pending" || review.status === "running";
  const categories = Array.from(new Set(review.findings.map((f) => f.category))) as Category[];
  const visibleFindings =
    categoryFilter === "all"
      ? review.findings
      : review.findings.filter((f) => f.category === categoryFilter);

  return (
    <div>
      <div className="mb-2">
        <Link to="/" className="text-sm text-ink-400 hover:text-ink-200">
          ← All reviews
        </Link>
      </div>

      <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-semibold text-white">{review.name}</h1>
            <StatusBadge status={review.status} />
          </div>
          <p className="mt-1 font-mono text-xs text-ink-400">
            {review.repo_url ? `${review.repo_url} · ` : ""}
            {review.base_branch ?? "base"} → {review.head_branch ?? "head"} · provider:{" "}
            {review.provider}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <a className="btn-ghost" href={api.exportMarkdownUrl(reviewId)} download>
            ⬇ Export .md
          </a>
          <button className="btn-ghost" onClick={rerun}>
            ↻ Re-run
          </button>
          <button className="btn-ghost text-red-300 hover:bg-red-500/10" onClick={remove}>
            Delete
          </button>
        </div>
      </div>

      {review.status === "failed" && review.error && (
        <div className="mb-6">
          <ErrorBanner message={`Analysis failed: ${review.error}`} />
        </div>
      )}

      {isProcessing && (
        <div className="card mb-6 p-4">
          <Spinner label="Analyzing diff — retrieving context and running the reviewer…" />
        </div>
      )}

      <div className="mb-6 grid grid-cols-2 gap-4 sm:grid-cols-4">
        <StatCard label="Files changed" value={review.files_count} />
        <StatCard label="Findings" value={stats.total} hint={`${stats.high} high severity`} />
        <StatCard label="Context snippets" value={review.snippets.length} />
        <StatCard
          label="Precision"
          value={formatPercent(stats.precision)}
          hint={`${stats.accepted} accepted / ${stats.accepted + stats.dismissed} reviewed`}
        />
      </div>

      <div className="mb-5">
        <SeverityMeter high={stats.high} medium={stats.medium} low={stats.low} />
      </div>

      <div className="mb-4 flex items-center gap-1 border-b border-ink-800">
        {(["findings", "files", "context"] as Tab[]).map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`-mb-px border-b-2 px-3 py-2 text-sm font-medium capitalize transition ${
              tab === t
                ? "border-brand-500 text-white"
                : "border-transparent text-ink-400 hover:text-ink-200"
            }`}
          >
            {t === "files" ? "Changed files" : t}{" "}
            <span className="text-ink-600">
              (
              {t === "findings"
                ? review.findings.length
                : t === "files"
                  ? review.files.length
                  : review.snippets.length}
              )
            </span>
          </button>
        ))}
      </div>

      {tab === "findings" && (
        <FindingsTab
          categories={categories}
          categoryFilter={categoryFilter}
          setCategoryFilter={setCategoryFilter}
          findings={visibleFindings}
          onFeedback={onFeedback}
          isProcessing={isProcessing}
        />
      )}

      {tab === "files" && (
        <div className="space-y-4">
          {review.files.length === 0 ? (
            <EmptyState title="No changed files parsed" />
          ) : (
            review.files.map((file) => <DiffView key={file.id} file={file} />)
          )}
        </div>
      )}

      {tab === "context" && (
        <div className="space-y-3">
          {review.snippets.length === 0 ? (
            <EmptyState
              title="No context retrieved"
              description="The retriever found no relevant chunks in the sample repo for this diff."
            />
          ) : (
            review.snippets.map((s) => (
              <div key={s.id} className="card overflow-hidden">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-ink-800 bg-ink-900/70 px-4 py-2 text-xs">
                  <span className="font-mono text-ink-200">
                    {s.file_path}:{s.start_line}-{s.end_line}
                    {s.symbol ? ` · ${s.symbol}` : ""}
                  </span>
                  <span className="text-ink-500">
                    {s.reason} · score {s.score.toFixed(2)}
                  </span>
                </div>
                <pre className="overflow-x-auto px-4 py-3 font-mono text-xs text-ink-200">
                  <code>{s.content}</code>
                </pre>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}

function FindingsTab({
  categories,
  categoryFilter,
  setCategoryFilter,
  findings,
  onFeedback,
  isProcessing,
}: {
  categories: Category[];
  categoryFilter: Category | "all";
  setCategoryFilter: (c: Category | "all") => void;
  findings: ReviewDetailType["findings"];
  onFeedback: (id: number, status: FindingStatus) => Promise<void>;
  isProcessing: boolean;
}) {
  if (findings.length === 0) {
    return (
      <EmptyState
        title={isProcessing ? "Analysis in progress…" : "No findings"}
        description={
          isProcessing
            ? "Findings will appear here once analysis completes."
            : "The reviewer found nothing to flag in this diff."
        }
      />
    );
  }

  return (
    <div>
      <div className="mb-4 flex flex-wrap items-center gap-1.5">
        <FilterChip active={categoryFilter === "all"} onClick={() => setCategoryFilter("all")}>
          all
        </FilterChip>
        {categories.map((c) => (
          <FilterChip key={c} active={categoryFilter === c} onClick={() => setCategoryFilter(c)}>
            {c}
          </FilterChip>
        ))}
      </div>

      <div className="space-y-6">
        {severityOrder.map((sev) => {
          const group = findings.filter((f) => f.severity === sev);
          if (group.length === 0) return null;
          return (
            <section key={sev}>
              <div className="mb-3 flex items-center gap-2">
                <SeverityBadge severity={sev} />
                <span className="text-sm text-ink-400">
                  {group.length} {group.length === 1 ? "finding" : "findings"}
                </span>
              </div>
              <div className="space-y-3">
                {group.map((f) => (
                  <FindingCard key={f.id} finding={f} onFeedback={onFeedback} />
                ))}
              </div>
            </section>
          );
        })}
      </div>
    </div>
  );
}

function FilterChip({
  active,
  onClick,
  children,
}: {
  active: boolean;
  onClick: () => void;
  children: ReactNode;
}) {
  return (
    <button
      onClick={onClick}
      className={`pill capitalize transition ${
        active ? "bg-brand-600 text-white" : "bg-ink-800 text-ink-300 hover:bg-ink-700"
      }`}
    >
      {children}
    </button>
  );
}



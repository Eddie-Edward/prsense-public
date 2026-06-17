import { useState } from "react";

import type { Finding, FindingStatus } from "../lib/types";
import { CategoryBadge, ConfidenceBar, SeverityBadge } from "./Badges";

interface Props {
  finding: Finding;
  onFeedback: (id: number, status: FindingStatus) => Promise<void>;
}

export function FindingCard({ finding, onFeedback }: Props) {
  const [busy, setBusy] = useState(false);

  async function act(status: FindingStatus) {
    setBusy(true);
    try {
      // Toggle off if the same action is clicked again.
      await onFeedback(finding.id, finding.status === status ? "open" : status);
    } finally {
      setBusy(false);
    }
  }

  const dimmed = finding.status === "dismissed";

  return (
    <div className={`card p-4 transition ${dimmed ? "opacity-60" : ""}`}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="mb-1.5 flex flex-wrap items-center gap-2">
            <SeverityBadge severity={finding.severity} />
            <CategoryBadge category={finding.category} />
            <code className="rounded bg-ink-800 px-1.5 py-0.5 text-[11px] text-ink-400">
              {finding.rule_id}
            </code>
            {finding.status === "accepted" && (
              <span className="pill bg-emerald-500/15 text-emerald-300">accepted</span>
            )}
            {finding.status === "dismissed" && (
              <span className="pill bg-ink-700/50 text-ink-300">dismissed</span>
            )}
          </div>
          <h3 className="font-semibold text-white">{finding.title}</h3>
          {finding.file_path && (
            <p className="mt-0.5 font-mono text-xs text-brand-300">
              {finding.file_path}
              {finding.line_number ? `:${finding.line_number}` : ""}
            </p>
          )}
        </div>
        <ConfidenceBar value={finding.confidence} />
      </div>

      <p className="mt-3 text-sm leading-relaxed text-ink-200">{finding.explanation}</p>

      {finding.code_snippet && (
        <pre className="mt-3 overflow-x-auto rounded-lg border border-ink-800 bg-ink-950 p-3 font-mono text-xs text-ink-200">
          <code>{finding.code_snippet}</code>
        </pre>
      )}

      {finding.suggested_fix && (
        <div className="mt-3 rounded-lg border border-brand-500/20 bg-brand-500/5 p-3 text-sm">
          <span className="font-medium text-brand-300">Suggested fix: </span>
          <span className="text-ink-200">{finding.suggested_fix}</span>
        </div>
      )}

      <div className="mt-4 flex items-center gap-2">
        <button
          className={`btn ${
            finding.status === "accepted"
              ? "bg-emerald-600 text-white hover:bg-emerald-500"
              : "btn-ghost"
          }`}
          disabled={busy}
          onClick={() => act("accepted")}
        >
          ✓ Accept
        </button>
        <button
          className={`btn ${
            finding.status === "dismissed"
              ? "bg-ink-700 text-white hover:bg-ink-600"
              : "btn-ghost"
          }`}
          disabled={busy}
          onClick={() => act("dismissed")}
        >
          ✕ Dismiss
        </button>
      </div>
    </div>
  );
}



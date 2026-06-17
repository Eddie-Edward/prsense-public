import { categoryStyles, severityStyles, statusStyles } from "../lib/format";
import type { Category, Severity } from "../lib/types";

export function SeverityBadge({ severity }: { severity: Severity }) {
  return <span className={`pill ${severityStyles[severity]}`}>{severity}</span>;
}

export function CategoryBadge({ category }: { category: Category }) {
  return <span className={`pill ${categoryStyles[category]}`}>{category}</span>;
}

export function StatusBadge({ status }: { status: string }) {
  const cls = statusStyles[status] ?? statusStyles.pending;
  return (
    <span className={`pill ${cls}`}>
      {status === "running" || status === "pending" ? (
        <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-current" />
      ) : null}
      {status}
    </span>
  );
}

export function ConfidenceBar({ value }: { value: number }) {
  const pct = Math.round(value * 100);
  return (
    <div className="flex items-center gap-2" title={`confidence ${pct}%`}>
      <div className="h-1.5 w-16 overflow-hidden rounded-full bg-ink-800">
        <div className="h-full rounded-full bg-brand-500" style={{ width: `${pct}%` }} />
      </div>
      <span className="text-[11px] tabular-nums text-ink-400">{pct}%</span>
    </div>
  );
}



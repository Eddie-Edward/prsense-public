import type { Category, Severity } from "./types";

export function formatDate(iso: string | null): string {
  if (!iso) return "—";
  const date = new Date(iso);
  return date.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatPercent(value: number | null | undefined, digits = 0): string {
  if (value === null || value === undefined) return "—";
  return `${(value * 100).toFixed(digits)}%`;
}

export const severityStyles: Record<Severity, string> = {
  high: "bg-red-500/15 text-red-300 ring-1 ring-inset ring-red-500/30",
  medium: "bg-amber-500/15 text-amber-300 ring-1 ring-inset ring-amber-500/30",
  low: "bg-sky-500/15 text-sky-300 ring-1 ring-inset ring-sky-500/30",
};

export const categoryStyles: Record<Category, string> = {
  security: "bg-rose-500/10 text-rose-300 ring-1 ring-inset ring-rose-500/20",
  bug: "bg-orange-500/10 text-orange-300 ring-1 ring-inset ring-orange-500/20",
  performance: "bg-violet-500/10 text-violet-300 ring-1 ring-inset ring-violet-500/20",
  maintainability: "bg-teal-500/10 text-teal-300 ring-1 ring-inset ring-teal-500/20",
  test: "bg-indigo-500/10 text-indigo-300 ring-1 ring-inset ring-indigo-500/20",
};

export const statusStyles: Record<string, string> = {
  completed: "bg-emerald-500/15 text-emerald-300 ring-1 ring-inset ring-emerald-500/30",
  running: "bg-sky-500/15 text-sky-300 ring-1 ring-inset ring-sky-500/30",
  pending: "bg-ink-700/40 text-ink-300 ring-1 ring-inset ring-ink-600/40",
  failed: "bg-red-500/15 text-red-300 ring-1 ring-inset ring-red-500/30",
};

export const severityOrder: Severity[] = ["high", "medium", "low"];



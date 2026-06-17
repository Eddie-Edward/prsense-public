export type Severity = "low" | "medium" | "high";
export type Category = "bug" | "security" | "performance" | "maintainability" | "test";
export type ReviewStatus = "pending" | "running" | "completed" | "failed";
export type FindingStatus = "open" | "accepted" | "dismissed";

export interface Finding {
  id: number;
  review_id: number;
  rule_id: string;
  provider: string;
  file_path: string | null;
  line_number: number | null;
  severity: Severity;
  category: Category;
  title: string;
  explanation: string;
  suggested_fix: string;
  code_snippet: string | null;
  confidence: number;
  status: FindingStatus;
  reviewed_at: string | null;
}

export interface HunkLine {
  type: "context" | "added" | "removed";
  old_lineno: number | null;
  new_lineno: number | null;
  content: string;
}

export interface Hunk {
  id: number;
  old_start: number;
  old_lines: number;
  new_start: number;
  new_lines: number;
  section_heading: string | null;
  lines: HunkLine[];
}

export interface ChangedFile {
  id: number;
  path: string;
  old_path: string | null;
  change_type: string;
  language: string | null;
  additions: number;
  deletions: number;
  is_binary: boolean;
  hunks: Hunk[];
}

export interface ContextSnippet {
  id: number;
  file_path: string;
  start_line: number;
  end_line: number;
  symbol: string | null;
  reason: string;
  score: number;
  content: string;
}

export interface ReviewSummary {
  id: number;
  name: string;
  repo_url: string | null;
  base_branch: string | null;
  head_branch: string | null;
  status: ReviewStatus;
  provider: string;
  source: string;
  created_at: string;
  completed_at: string | null;
  files_count: number;
  findings_count: number;
  high_severity_count: number;
  accepted_count: number;
  dismissed_count: number;
  reviewed_count: number;
  precision: number | null;
}

export interface ReviewDetail extends ReviewSummary {
  error: string | null;
  files: ChangedFile[];
  findings: Finding[];
  snippets: ContextSnippet[];
}

export interface DashboardMetrics {
  total_reviews: number;
  reviews_by_status: Record<string, number>;
  total_findings: number;
  findings_by_severity: Record<string, number>;
  findings_by_category: Record<string, number>;
  accepted_count: number;
  dismissed_count: number;
  open_count: number;
  reviewed_count: number;
  estimated_precision: number | null;
}

export interface AppConfig {
  app_name: string;
  env: string;
  review_provider: string;
  execution_mode: string;
  external_provider_available: boolean;
  storage: string;
}

export interface CreateReviewPayload {
  name: string;
  repo_url?: string;
  base_branch?: string;
  head_branch?: string;
  diff_text?: string;
  use_sample?: boolean;
}



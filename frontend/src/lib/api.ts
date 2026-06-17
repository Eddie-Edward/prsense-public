import type {
  AppConfig,
  CreateReviewPayload,
  DashboardMetrics,
  Finding,
  FindingStatus,
  ReviewDetail,
  ReviewSummary,
} from "./types";

// Defaults to relative "/api" (proxied to the backend in dev, same-origin in
// production). Override with VITE_API_BASE for a separately hosted API.
const API_BASE = import.meta.env.VITE_API_BASE ?? "/api";

class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
    this.name = "ApiError";
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init,
  });
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = await response.json();
      detail = body.detail ?? detail;
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(response.status, detail);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export const api = {
  getConfig: () => request<AppConfig>("/config"),

  createReview: (payload: CreateReviewPayload) =>
    request<{ id: number; status: string }>("/reviews", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listReviews: () => request<ReviewSummary[]>("/reviews"),

  getReview: (id: number) => request<ReviewDetail>(`/reviews/${id}`),

  getReviewStatus: (id: number) =>
    request<{ id: number; status: string; findings_count: number; high_severity_count: number; error: string | null }>(
      `/reviews/${id}/status`,
    ),

  rerunReview: (id: number) =>
    request<{ id: number; status: string }>(`/reviews/${id}/rerun`, { method: "POST" }),

  deleteReview: (id: number) => request<void>(`/reviews/${id}`, { method: "DELETE" }),

  submitFeedback: (findingId: number, status: FindingStatus) =>
    request<Finding>(`/findings/${findingId}/feedback`, {
      method: "POST",
      body: JSON.stringify({ status }),
    }),

  getDashboard: () => request<DashboardMetrics>("/dashboard"),

  exportMarkdownUrl: (id: number) => `${API_BASE}/reviews/${id}/export.md`,
};

export { ApiError };



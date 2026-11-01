import api from "./api";
import type {
  AdminApplicationDetail,
  AdminApplicationSummary,
  AdminQueueFilter,
  AdminStats,
  TriageResult,
} from "../types";

// The AI review may call the language model (up to ~20s on the server), so give it more
// room than the default 30s client timeout.
const AI_TIMEOUT_MS = 60_000;

export const adminService = {
  stats: () => api.get<AdminStats>("/admin/stats").then((r) => r.data),

  list: (status: AdminQueueFilter) =>
    api
      .get<AdminApplicationSummary[]>("/admin/applications", { params: { status } })
      .then((r) => r.data),

  get: (id: string) => api.get<AdminApplicationDetail>(`/admin/applications/${id}`).then((r) => r.data),

  runAiReview: (id: string) =>
    api
      .post<AdminApplicationDetail>(`/admin/applications/${id}/ai-review`, null, {
        timeout: AI_TIMEOUT_MS,
      })
      .then((r) => r.data),

  triagePending: () => api.post<TriageResult>("/admin/ai-review/pending").then((r) => r.data),

  approve: (id: string, notes?: string) =>
    api
      .post<AdminApplicationDetail>(`/admin/applications/${id}/approve`, { notes: notes || null })
      .then((r) => r.data),

  reject: (id: string, reason: string) =>
    api.post<AdminApplicationDetail>(`/admin/applications/${id}/reject`, { reason }).then((r) => r.data),
};

/** The server's error message from an axios error, or a fallback. */
export function errorMessage(err: unknown, fallback = "Something went wrong. Please try again."): string {
  const detail = (err as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail;
  if (typeof detail === "string") return detail;
  // FastAPI validation errors arrive as a list of {msg}.
  if (Array.isArray(detail) && detail[0]?.msg) return String(detail[0].msg);
  return fallback;
}

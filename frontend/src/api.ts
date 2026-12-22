import { AUTH_EXPIRED, clearAuth, loadAuth } from "./auth";
import type { AuthUser, ChatResponse, HealthInfo, Metrics, UploadResult } from "./types";

function errorText(data: unknown, status: number): string {
  const detail = (data as { detail?: unknown }).detail;
  return typeof detail === "string" ? detail : `Request failed (${status})`;
}

// One place that adds the sign-in token and handles an expired session.
async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const auth = loadAuth();
  const headers = new Headers(init.headers);
  if (auth) headers.set("Authorization", `Bearer ${auth.token}`);
  const r = await fetch(path, { ...init, headers });
  const data = await r.json().catch(() => ({}));
  if (r.status === 401 && auth) {
    clearAuth();
    window.dispatchEvent(new Event(AUTH_EXPIRED));
    throw new Error("Your session expired. Please sign in again.");
  }
  if (!r.ok) throw new Error(errorText(data, r.status));
  return data as T;
}

const json = (body: unknown): RequestInit => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export const login = (username: string, password: string) =>
  request<AuthUser>("/api/auth/login", json({ username, password }));

export const getHealth = () => request<HealthInfo>("/api/health");

export const sendChat = (question: string) => request<ChatResponse>("/api/chat", json({ question }));

export const sendFeedback = (requestId: number, rating: 1 | -1) =>
  request<{ ok: boolean }>("/api/feedback", json({ request_id: requestId, rating }));

export function uploadDoc(file: File): Promise<UploadResult> {
  const form = new FormData();
  form.append("file", file);
  // no Content-Type header: the browser must set it, because it includes a boundary string
  return request<UploadResult>("/api/ingest", { method: "POST", body: form });
}

export const getMetrics = (days: number) => request<Metrics>(`/api/admin/metrics?days=${days}`);

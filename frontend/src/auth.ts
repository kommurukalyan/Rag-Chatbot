import type { AuthUser } from "./types";

const KEY = "copilot_auth";

// Sent by api.ts when the server says the session is no longer valid.
export const AUTH_EXPIRED = "auth:expired";

export function loadAuth(): AuthUser | null {
  try {
    const raw = sessionStorage.getItem(KEY);
    return raw ? (JSON.parse(raw) as AuthUser) : null;
  } catch {
    return null;
  }
}

export function saveAuth(auth: AuthUser): void {
  try {
    sessionStorage.setItem(KEY, JSON.stringify(auth));
  } catch {
    /* storage can be blocked by privacy settings */
  }
}

export function clearAuth(): void {
  try {
    sessionStorage.removeItem(KEY);
  } catch {
    /* ignore */
  }
}

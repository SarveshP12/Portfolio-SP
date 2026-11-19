/**
 * Direct calls from server components to the FastAPI backend.
 *
 * Server-only: reads BACKEND_URL and PROXY_SHARED_SECRET, which are never exposed to the browser.
 * When PROXY_SHARED_SECRET is set (production), the backend refuses any request without it, so every
 * server-side fetch must send it, exactly as the /api/backend proxy route does.
 */

const PROXY_SECRET_HEADER = "x-sos-proxy-secret";

/** Absolute backend URL for a path such as "/public/activity". */
export function backendUrl(path: string): string {
  const base = (process.env.BACKEND_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");
  return `${base}${path}`;
}

/** Headers proving the request comes from this site's server. Empty when no secret is configured. */
export function backendHeaders(): Record<string, string> {
  const secret = process.env.PROXY_SHARED_SECRET ?? "";
  return secret ? { [PROXY_SECRET_HEADER]: secret } : {};
}

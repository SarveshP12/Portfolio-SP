/**
 * Browser client for the private backend, reached same-origin through
 * /api/backend (see src/app/api/backend/[...path]/route.ts).
 */
import type {
  Dependency,
  Me,
  RemoteRepository,
  Repository,
  RepositoryDetail,
  Scan,
  TreeListing,
} from "@/types/admin";
import type { DocSection, DocVersionSummary } from "@/types/documentation";

export interface GraphSummary {
  analysis: {
    id: number;
    commit_sha: string;
    files_analysed: number;
    files_reused: number;
    files_failed: number;
    limits_hit: string[];
    finished_at: string | null;
  } | null;
  counts: { nodes: Record<string, number>; edges: Record<string, number> };
}

/** Markdown export URL (same-origin; the session cookie authorises it). */
export const markdownUrl = (versionId: number) => `${API_BASE}/documentation/${versionId}/markdown`;

export const API_BASE = "/api/backend";
export const GITHUB_LOGIN_URL = `${API_BASE}/auth/github/login`;

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const method = init.method ?? "GET";
  const headers = new Headers(init.headers);
  headers.set("accept", "application/json");
  if (method !== "GET") headers.set("x-sos-csrf", "1");
  if (init.body && !headers.has("content-type")) headers.set("content-type", "application/json");

  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, { ...init, method, headers, credentials: "same-origin", cache: "no-store" });
  } catch {
    throw new ApiError(0, "Network error — is the backend running?");
  }
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const detail = data && typeof data.detail === "string" ? data.detail : `Request failed (${res.status}).`;
    throw new ApiError(res.status, detail);
  }
  return data as T;
}

export const adminApi = {
  me: () => request<Me>("/auth/me"),
  logout: () => request<{ ok: true }>("/auth/logout", { method: "POST" }),
  disconnect: () => request<{ ok: true; revoked_on_github: boolean }>("/integrations/github/disconnect", { method: "POST" }),
  available: () => request<{ repositories: RemoteRepository[]; truncated: boolean }>("/github/repositories"),
  importRepositories: (ids: number[]) =>
    request<{ imported: Repository[]; failed: { github_repo_id: number; error: string }[] }>("/repositories/import", {
      method: "POST",
      body: JSON.stringify({ github_repo_ids: ids }),
    }),
  repositories: () => request<{ repositories: Repository[] }>("/repositories"),
  repository: (id: number) => request<RepositoryDetail>(`/repositories/${id}`),
  setTracking: (id: number, tracking_enabled: boolean) =>
    request<{ repository: Repository }>(`/repositories/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ tracking_enabled }),
    }),
  setPortfolio: (id: number, show_on_portfolio: boolean) =>
    request<{ repository: Repository }>(`/repositories/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ show_on_portfolio }),
    }),
  docVersions: (repoId: number) =>
    request<{ versions: DocVersionSummary[]; llm_provider: string | null }>(`/repositories/${repoId}/documentation`),
  generateDocs: (repoId: number) =>
    request<{ version: DocVersionSummary }>(`/repositories/${repoId}/documentation`, { method: "POST" }),
  docVersion: (versionId: number) =>
    request<{ version: DocVersionSummary; repository: { id: number; full_name: string }; sections: DocSection[] }>(
      `/documentation/${versionId}`,
    ),
  docAction: (versionId: number, action: "approve" | "publish" | "unpublish" | "reject") =>
    request<{ version: DocVersionSummary }>(`/documentation/${versionId}/${action}`, { method: "POST" }),
  graph: (repoId: number) => request<GraphSummary>(`/repositories/${repoId}/graph?limit=1`),
  remove: (id: number) => request<void>(`/repositories/${id}`, { method: "DELETE" }),
  sync: (id: number) => request<{ scan: Scan }>(`/repositories/${id}/sync`, { method: "POST" }),
  scans: (id: number) => request<{ scans: Scan[] }>(`/repositories/${id}/scans`),
  tree: (id: number, path = "") => request<TreeListing>(`/repositories/${id}/tree?path=${encodeURIComponent(path)}`),
  dependencies: (id: number) => request<{ dependencies: Dependency[] }>(`/repositories/${id}/dependencies`),
};

/** Human-readable messages for ?error= codes set by the OAuth callback. */
export const SIGN_IN_ERRORS: Record<string, string> = {
  github_denied: "GitHub sign-in was cancelled.",
  invalid_state: "The sign-in attempt expired or was tampered with. Please try again.",
  exchange_failed: "GitHub did not accept the sign-in. Check the OAuth app configuration.",
  not_authorised: "That GitHub account is not authorised for this console. Its access token was discarded.",
  encryption_not_configured: "The server has no TOKEN_ENCRYPTION_KEY, so credentials cannot be stored safely.",
};

export function isActive(status: string) {
  return status === "queued" || status === "running";
}

export function formatDate(iso: string | null | undefined) {
  if (!iso) return "—";
  const d = new Date(iso);
  return Number.isNaN(d.getTime())
    ? "—"
    : d.toLocaleString("en-GB", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

export function formatBytes(n: number) {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / (1024 * 1024)).toFixed(1)} MB`;
}

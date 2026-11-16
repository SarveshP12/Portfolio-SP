/**
 * Server-only fetch of the repositories selected in /admin for the public
 * portfolio (backend GET /public/repositories). The backend already filters
 * out private and hidden repositories and returns only public fields.
 *
 * Cached and revalidated every REVALIDATE_SECONDS, so changes made in /admin
 * appear on the homepage within about a minute. If the backend is down the
 * section simply doesn't render — the static portfolio is unaffected.
 *
 * Import only from server components (it reads the server-only BACKEND_URL).
 */
import type { PublishedDocumentation } from "@/types/documentation";

export interface PortfolioRepository {
  id: number;
  name: string;
  full_name: string;
  owner_login: string;
  description: string | null;
  html_url: string;
  homepage: string | null;
  primary_language: string | null;
  languages: { name: string; percentage: number }[];
  topics: string[];
  technologies: { name: string; category: string }[];
  stargazers_count: number;
  forks_count: number;
  is_fork: boolean;
  is_archived: boolean;
  pushed_at: string | null;
  /** An approved documentation version is published for this repository. */
  has_documentation: boolean;
}

const REVALIDATE_SECONDS = 60;

function isSafeHttpUrl(value: string | null): value is string {
  if (!value) return false;
  try {
    const url = new URL(value);
    return url.protocol === "https:" || url.protocol === "http:";
  } catch {
    return false;
  }
}

export async function getPortfolioRepositories(): Promise<PortfolioRepository[]> {
  const base = (process.env.BACKEND_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");
  try {
    const res = await fetch(`${base}/public/repositories`, {
      next: { revalidate: REVALIDATE_SECONDS },
      signal: AbortSignal.timeout(5000),
    });
    if (!res.ok) return [];
    const data = (await res.json()) as { repositories?: PortfolioRepository[] };
    return (data.repositories ?? [])
      .filter((r) => isSafeHttpUrl(r.html_url) && r.html_url.startsWith("https://github.com/"))
      .map((r) => ({ ...r, homepage: isSafeHttpUrl(r.homepage) ? r.homepage : null }));
  } catch {
    return [];
  }
}

/** Approved-and-published documentation for one repository, or null. */
export async function getPublishedDocumentation(repositoryId: number): Promise<PublishedDocumentation | null> {
  if (!Number.isInteger(repositoryId) || repositoryId <= 0) return null;
  const base = (process.env.BACKEND_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");
  try {
    const res = await fetch(`${base}/public/repositories/${repositoryId}/documentation`, {
      next: { revalidate: REVALIDATE_SECONDS },
      signal: AbortSignal.timeout(8000),
    });
    if (!res.ok) return null;
    const data = (await res.json()) as PublishedDocumentation;
    return data.repository?.html_url?.startsWith("https://github.com/") ? data : null;
  } catch {
    return null;
  }
}

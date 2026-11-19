/**
 * Server-only fetch of human-verified project progress
 * (backend GET /public/projects/{slug}/progress).
 *
 * The backend returns only features an admin approved and marked public, and
 * never includes internal notes, block reasons, issue references or evidence
 * from private repositories. Suggested (unreviewed) statuses never appear here.
 */
import type { PublicProgress, PublicProgressStatus } from "@/types/progress";
import { backendHeaders, backendUrl } from "@/lib/backend";

const REVALIDATE_SECONDS = 60;
const STATUSES = new Set<PublicProgressStatus>(["completed", "in_progress", "planned", "blocked", "unable_to_verify"]);
const SLUG = /^[a-z0-9][a-z0-9-]{0,99}$/;

function safeUrl(value: unknown): string | null {
  if (typeof value !== "string") return null;
  try {
    const url = new URL(value);
    return url.protocol === "https:" && url.hostname === "github.com" ? url.toString() : null;
  } catch {
    return null;
  }
}

export async function getPublicProgress(slug: string): Promise<PublicProgress | null> {
  if (!SLUG.test(slug)) return null;
  try {
    const res = await fetch(backendUrl(`/public/projects/${slug}/progress`), {
      headers: backendHeaders(),
      next: { revalidate: REVALIDATE_SECONDS },
      signal: AbortSignal.timeout(5000),
    });
    if (!res.ok) return null;
    const data = (await res.json()) as PublicProgress;
    return {
      ...data,
      features: (data.features ?? [])
        .filter((f) => STATUSES.has(f.status))
        .map((f) => ({ ...f, evidence: (f.evidence ?? []).flatMap((e) => (safeUrl(e.url) ? [{ ...e, url: safeUrl(e.url) }] : [])) })),
      milestones: data.milestones ?? [],
    };
  } catch {
    return null;
  }
}

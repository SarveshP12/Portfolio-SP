/**
 * Server-only fetch of real engineering activity (backend GET /public/activity).
 *
 * The backend aggregates activity of public, portfolio-visible repositories only
 * and never includes issue titles, private repositories or internal notes.
 * When it has nothing (or is unreachable) the caller falls back to the labelled
 * sample data in `data/activity.ts`, so the homepage never shows fabricated
 * numbers as real.
 */
import type { ActivityEvent, EngineeringActivity, EngineeringStat, RepositorySummary } from "@/types/content";

const REVALIDATE_SECONDS = 60;
const EVENT_TYPES = new Set<ActivityEvent["type"]>(["commit", "pull-request", "issue", "repository", "release", "milestone"]);
const STAT_IDS = new Set<EngineeringStat["id"]>(["contributions", "repositories", "pullRequests", "issues", "stars"]);

export interface LiveActivity extends EngineeringActivity {
  generatedAt: string | null;
  /** Anonymous per-day counts from private repositories included in the heatmap and total (0 = none). */
  privateContributions: number;
}

function githubUrl(value: unknown): string | null {
  if (typeof value !== "string") return null;
  try {
    const url = new URL(value);
    return url.protocol === "https:" && url.hostname === "github.com" ? url.toString() : null;
  } catch {
    return null;
  }
}

interface RawActivity {
  source?: string;
  calendar?: EngineeringActivity["calendar"];
  stats?: EngineeringStat[];
  events?: ActivityEvent[];
  repositories?: RepositorySummary[];
  generated_at?: string;
  private_contributions?: number;
}

export async function getLiveActivity(): Promise<LiveActivity | null> {
  const base = (process.env.BACKEND_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");
  try {
    const res = await fetch(`${base}/public/activity`, {
      next: { revalidate: REVALIDATE_SECONDS },
      signal: AbortSignal.timeout(5000),
    });
    if (!res.ok) return null;
    const data = (await res.json()) as RawActivity;
    if (data.source !== "github" || !data.calendar || !Array.isArray(data.calendar.weeks)) return null;
    return {
      source: "github",
      calendar: data.calendar,
      stats: (data.stats ?? []).filter((s) => STAT_IDS.has(s.id)),
      events: (data.events ?? [])
        .filter((e) => EVENT_TYPES.has(e.type))
        .map((e) => ({ ...e, href: githubUrl(e.href) })),
      repositories: (data.repositories ?? []).slice(0, 3).map((r) => ({ ...r, url: githubUrl(r.url) })),
      generatedAt: data.generated_at ?? null,
      privateContributions:
        Number.isInteger(data.private_contributions) && (data.private_contributions ?? 0) > 0 ? (data.private_contributions as number) : 0,
    };
  } catch {
    return null;
  }
}

/**
 * Server-only fetch of real engineering activity (backend GET /public/activity).
 *
 * The backend aggregates activity of public, portfolio-visible repositories and,
 * when enabled, anonymous per-day counts from private repositories. It never
 * includes issue titles, private repository details or internal notes.
 * When it has nothing (or is unreachable) the caller falls back to the labelled
 * sample data in `data/activity.ts`, so the homepage never shows fabricated
 * numbers as real.
 */
import type { ActivityEvent, ContributionCalendar, EngineeringActivity, EngineeringStat, RepositorySummary } from "@/types/content";
import { backendHeaders, backendUrl } from "@/lib/backend";

const REVALIDATE_SECONDS = 60;
const EVENT_TYPES = new Set<ActivityEvent["type"]>(["commit", "pull-request", "issue", "repository", "release", "milestone"]);
/** Mirrors MAX_PUBLIC_EVENTS / MAX_PUBLIC_REPOSITORIES in backend/app/api/activity.py. */
const MAX_EVENTS = 7;
const MAX_REPOSITORIES = 12;
const STAT_IDS = new Set<EngineeringStat["id"]>(["contributions", "repositories", "pullRequests", "issues", "stars"]);

export interface LiveActivity extends EngineeringActivity {
  generatedAt: string | null;
  /** Contributions from public, portfolio-visible repositories in the last 12 months. */
  publicContributions: number;
  /** Anonymous per-day counts from private repositories included in the heatmap and total (0 = none). */
  privateContributions: number;
  /** "profile": the whole GitHub contribution calendar; "repositories": only repositories imported in /admin. */
  contributionsSource: "profile" | "repositories";
  /** When the profile calendar was last refreshed from GitHub (null for the repository source). */
  profileFetchedAt: string | null;
}

const count = (value: unknown): number => (Number.isInteger(value) && (value as number) > 0 ? (value as number) : 0);

/** Keep only date, count and a private share clamped to 0…count, so a malformed response cannot render nonsense. */
function cleanCalendar(calendar: ContributionCalendar): ContributionCalendar {
  const total = count(calendar.total);
  return {
    total,
    ...(calendar.private === undefined ? {} : { private: Math.min(count(calendar.private), total) }),
    weeks: calendar.weeks.map((week) =>
      week.map((day) => {
        const total = count(day.count);
        return day.private === undefined
          ? { date: day.date, count: total }
          : { date: day.date, count: total, private: Math.min(count(day.private), total) };
      }),
    ),
  };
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
  public_contributions?: number;
  private_contributions?: number;
  contributions_source?: string;
  profile_fetched_at?: string | null;
}

export async function getLiveActivity(): Promise<LiveActivity | null> {
  try {
    const res = await fetch(backendUrl(`/public/activity`), {
      headers: backendHeaders(),
      next: { revalidate: REVALIDATE_SECONDS },
      signal: AbortSignal.timeout(5000),
    });
    if (!res.ok) return null;
    const data = (await res.json()) as RawActivity;
    if (data.source !== "github" || !data.calendar || !Array.isArray(data.calendar.weeks)) return null;
    return {
      source: "github",
      calendar: cleanCalendar(data.calendar),
      stats: (data.stats ?? []).filter((s) => STAT_IDS.has(s.id)),
      events: (data.events ?? [])
        .filter((e) => EVENT_TYPES.has(e.type))
        .slice(0, MAX_EVENTS)
        .map((e) => ({ ...e, href: githubUrl(e.href) })),
      repositories: (data.repositories ?? []).slice(0, MAX_REPOSITORIES).map((r) => ({ ...r, url: githubUrl(r.url) })),
      generatedAt: data.generated_at ?? null,
      publicContributions: count(data.public_contributions),
      privateContributions: count(data.private_contributions),
      contributionsSource: data.contributions_source === "profile" ? "profile" : "repositories",
      profileFetchedAt: typeof data.profile_fetched_at === "string" ? data.profile_fetched_at : null,
    };
  } catch {
    return null;
  }
}

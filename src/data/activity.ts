import type {
  ActivityEventType,
  ContributionCalendar,
  ContributionDay,
  EngineeringActivity,
} from "@/types/content";

/**
 * Engineering Activity — SAMPLE DATA.
 *
 * Everything here is illustrative and the UI labels it as such while
 * `source` is "sample". Nothing below is a real GitHub statistic.
 *
 * To edit: change the generator settings, or replace `calendar` with an
 * explicit `{ weeks, total }` object. When a real source is connected, set
 * `source: "github"` and fill the same shapes from the API.
 */

export const activitySection = {
  eyebrow: "Engineering in Motion",
  heading: { lead: "An Ongoing Record of", highlight: "Building." },
  supportingText: "A visual snapshot of development activity, experimentation and technical progress.",
};

/* ── Sample contribution calendar ───────────────────────────────────── */

const SAMPLE = {
  /** Last day shown (a Saturday, so the final week is complete). Fixed so server and client render identically. */
  endDate: "2026-11-14",
  weeks: 53,
  seed: 20251127,
  /** Chance a weekday / weekend day has any activity. */
  weekdayActivity: 0.72,
  weekendActivity: 0.3,
  /** Upper bound for a single day's count. */
  maxPerDay: 14,
};

/** Small deterministic PRNG so the sample is stable between renders. */
function mulberry32(seed: number) {
  return () => {
    seed |= 0;
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function sampleCalendar(): ContributionCalendar {
  const rand = mulberry32(SAMPLE.seed);
  const end = new Date(`${SAMPLE.endDate}T00:00:00Z`);
  const start = new Date(end);
  start.setUTCDate(end.getUTCDate() - (SAMPLE.weeks * 7 - 1));

  const weeks: ContributionDay[][] = [];
  let total = 0;
  for (let w = 0; w < SAMPLE.weeks; w++) {
    // Slow "project waves" so the pattern reads like real work, not noise.
    const wave = 0.55 + 0.45 * Math.sin((w / SAMPLE.weeks) * Math.PI * 3.2 + 0.8);
    const week: ContributionDay[] = [];
    for (let d = 0; d < 7; d++) {
      const date = new Date(start);
      date.setUTCDate(start.getUTCDate() + w * 7 + d);
      const weekend = d === 0 || d === 6;
      const active = rand() < (weekend ? SAMPLE.weekendActivity : SAMPLE.weekdayActivity) * (0.6 + 0.4 * wave);
      const count = active ? Math.max(1, Math.round(rand() ** 1.6 * SAMPLE.maxPerDay * wave)) : 0;
      total += count;
      week.push({ date: date.toISOString().slice(0, 10), count });
    }
    weeks.push(week);
  }
  return { weeks, total };
}

const calendar = sampleCalendar();

/* ── Everything the section renders ─────────────────────────────────── */

export const engineeringActivity: EngineeringActivity = {
  source: "sample",
  calendar,
  stats: [
    { id: "contributions", label: "Contributions", value: calendar.total, caption: "last 12 months" },
    { id: "repositories", label: "Public repos", value: 18, caption: "all time" },
    { id: "pullRequests", label: "Pull requests", value: 64, caption: "opened" },
    { id: "issues", label: "Issues", value: 37, caption: "opened" },
    { id: "stars", label: "Stars received", value: 52, caption: "all repos" },
  ],
  events: [
    { id: "e1", type: "commit", repository: "sample-repo-01", description: "Sample commit — a commit message will appear here.", date: "2026-11-13", href: null },
    { id: "e2", type: "pull-request", repository: "sample-repo-02", description: "Sample pull request — merged change summary.", date: "2026-11-10", href: null },
    { id: "e3", type: "release", repository: "sample-repo-01", description: "Sample release — version tag and notes.", date: "2026-11-04", href: null },
    { id: "e4", type: "issue", repository: "sample-repo-03", description: "Sample issue — a bug or feature request title.", date: "2026-10-29", href: null },
    { id: "e5", type: "milestone", repository: "sample-repo-02", description: "Sample milestone — a project phase completed.", date: "2026-10-21", href: null },
    { id: "e6", type: "repository", repository: "sample-repo-04", description: "Sample repository created.", date: "2026-10-12", href: null },
  ],
  repositories: [
    {
      name: "sample-repo-01",
      description: "Placeholder — a selected repository's description will appear here.",
      language: "Python",
      stars: 12,
      updatedAt: "2026-11-13",
      url: null,
    },
    {
      name: "sample-repo-02",
      description: "Placeholder — a selected repository's description will appear here.",
      language: "TypeScript",
      stars: 8,
      updatedAt: "2026-11-10",
      url: null,
    },
    {
      name: "sample-repo-03",
      description: "Placeholder — a selected repository's description will appear here.",
      language: "Jupyter Notebook",
      stars: 5,
      updatedAt: "2026-10-29",
      url: null,
    },
  ],
};

/* ── Display helpers (shared by the components) ─────────────────────── */

/** Count → intensity level 0–4. */
export function contributionLevel(count: number): 0 | 1 | 2 | 3 | 4 {
  if (count <= 0) return 0;
  if (count <= 2) return 1;
  if (count <= 5) return 2;
  if (count <= 9) return 3;
  return 4;
}

export const activityTypeLabel: Record<ActivityEventType, string> = {
  commit: "Commit",
  "pull-request": "Pull request",
  issue: "Issue",
  repository: "New repository",
  release: "Release",
  milestone: "Milestone",
};

/** GitHub-style language dots. Unknown languages fall back to a neutral grey. */
export const languageColor: Record<string, string> = {
  Python: "#3572A5",
  TypeScript: "#3178C6",
  JavaScript: "#F1E05A",
  "Jupyter Notebook": "#DA5B0B",
  Go: "#00ADD8",
  Java: "#B07219",
  "C++": "#F34B7D",
};

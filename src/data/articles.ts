import type { Article, ArticleCategory, ArticlePlatform } from "@/types/content";
import { fetchMediumArticles } from "@/lib/feeds/medium";
import { fetchSiteWriting } from "@/lib/feeds/site-writing";
import { dedupeByUrl } from "@/lib/feeds/writing-entries";

/**
 * Writing & Insights — the single source for the homepage section and /articles.
 *
 * MEDIUM — automatic, from `writingSources.mediumUsername` (or the
 *   MEDIUM_USERNAME env var). New stories are picked up from Medium's public
 *   RSS feed within an hour of publishing; nothing else to do.
 *
 * LINKEDIN — add each post in the admin at /admin/writing (LinkedIn offers no
 *   public feed, and scraping it breaks their terms). It is on the site within
 *   about a minute. Alternatively, add an entry to `articles` below:
 *     {
 *       id: "li-2026-11-agentic-rag", slug: "li-2026-11-agentic-rag",
 *       title: "…", excerpt: "First line or two of the post",
 *       platform: "linkedin", publishedAt: "2026-11-20",
 *       coverImage: null, category: "ai", tags: ["rag"], readingTime: null,
 *       externalUrl: "https://www.linkedin.com/posts/…", featured: false,
 *       status: "published",
 *     },
 *   (A Medium story can also be added by hand the same way.)
 *
 * As soon as one published entry exists, every draft placeholder is hidden.
 * Never list something as "published" unless it is live on the platform.
 */

export const writingSources = {
  /**
   * Medium handle without "@" (https://medium.com/@sarvesh.2005.1201).
   * MEDIUM_USERNAME overrides it; set that to an empty string to turn sync off.
   */
  mediumUsername: (process.env.MEDIUM_USERNAME ?? "sarvesh.2005.1201") || null,
  /** Topic used when a Medium story's tags don't match any site topic. */
  fallbackTopic: "ai" as ArticleCategory,
  /** How often (seconds) the feed is re-checked. */
  revalidateSeconds: 3600,
};

export const writingSection = {
  eyebrow: "Thoughts & Perspectives",
  heading: { lead: "Notes From the", highlight: "Engineering Journey." },
  supportingText:
    "Technical discoveries, lessons, ideas and reflections from building and exploring intelligent systems.",
};

export const platformMeta: Record<ArticlePlatform, { label: string; verb: string }> = {
  linkedin: { label: "LinkedIn", verb: "Read on LinkedIn" },
  medium: { label: "Medium", verb: "Read on Medium" },
};

/** Topic filters, in display order. `color` is a CSS colour token. */
export const categoryMeta: Record<ArticleCategory, { label: string; color: string }> = {
  ai: { label: "Artificial Intelligence", color: "var(--accent)" },
  ml: { label: "Machine Learning", color: "var(--specialisation-predictive)" },
  cv: { label: "Computer Vision", color: "var(--specialisation-vision)" },
  software: { label: "Software Engineering", color: "var(--specialisation-engineering)" },
  research: { label: "Research", color: "var(--accent-secondary)" },
  personal: { label: "Personal Insights", color: "var(--specialisation-generative)" },
};

/** Builds a clearly-labelled draft slot. Not real writing — never linked. */
function draft(id: string, platform: ArticlePlatform, category: ArticleCategory, featured = false): Article {
  const where = platformMeta[platform].label;
  return {
    id: `draft-${id}`,
    slug: `draft-${id}`,
    title: `Draft — ${where} ${platform === "medium" ? "article" : "post"} on ${categoryMeta[category].label}`,
    excerpt: `Placeholder. The opening lines of the ${where} piece will appear here once it is published.`,
    platform,
    publishedAt: null,
    coverImage: null,
    category,
    tags: [],
    readingTime: null,
    externalUrl: null,
    featured,
    status: "draft",
  };
}

export const articles: Article[] = [
  // ── Published writing goes here (newest first is not required — it's sorted). ──

  // ── Draft placeholders (shown only while nothing is published) ──
  draft("featured", "medium", "ai", true),
  draft("cv", "medium", "cv"),
  draft("ml", "linkedin", "ml"),
  draft("software", "linkedin", "software"),
  draft("research", "medium", "research"),
  draft("personal", "linkedin", "personal"),
];

/**
 * What the site should show: published articles (newest first), or — only
 * when none exist yet — the draft placeholders.
 */
export function visibleArticles(list: Article[] = articles): Article[] {
  const published = list
    .filter((a) => a.status === "published")
    .sort((a, b) => (b.publishedAt ?? "").localeCompare(a.publishedAt ?? ""));
  return published.length > 0 ? published : list.filter((a) => a.status === "draft");
}

/**
 * Everything the site shows (server only, cached): posts added in /admin/writing,
 * the hand-written entries above, and the live Medium feed. When two share a
 * link the earlier source wins, so an admin entry can override a Medium story's
 * topic, excerpt or `featured` flag.
 */
export async function getArticles(): Promise<Article[]> {
  const { mediumUsername, fallbackTopic, revalidateSeconds } = writingSources;
  const [site, feed] = await Promise.all([
    fetchSiteWriting(),
    mediumUsername ? fetchMediumArticles(mediumUsername, { fallbackTopic, revalidateSeconds }) : Promise.resolve([]),
  ]);
  return visibleArticles(dedupeByUrl([...site, ...articles, ...feed]));
}

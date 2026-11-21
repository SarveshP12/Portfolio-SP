import type { Article, ArticleCategory, ArticlePlatform } from "@/types/content";

/**
 * Pure helpers for writing entries (no runtime imports, so Node's test runner can load this file
 * directly: tests/unit/site-writing.test.mjs).
 */

const PLATFORMS = new Set<ArticlePlatform>(["linkedin", "medium"]);
const CATEGORIES = new Set<ArticleCategory>(["ai", "ml", "cv", "software", "research", "personal"]);

function httpsUrl(value: unknown, max: number): URL | null {
  if (typeof value !== "string" || value.length > max) return null;
  try {
    const url = new URL(value);
    return url.protocol === "https:" && !url.username && !url.password ? url : null;
  } catch {
    return null;
  }
}

function onPlatform(platform: ArticlePlatform, url: URL): boolean {
  const host = url.hostname.toLowerCase();
  return platform === "linkedin"
    ? host === "linkedin.com" || host === "www.linkedin.com"
    : host === "medium.com" || host.endsWith(".medium.com");
}

const text = (value: unknown, max: number) => (typeof value === "string" ? value.trim().slice(0, max) : "");

/** One backend entry → Article, or null when anything required is missing or out of bounds. */
export function toArticle(raw: unknown): Article | null {
  if (!raw || typeof raw !== "object") return null;
  const e = raw as Record<string, unknown>;
  const platform = e.platform as ArticlePlatform;
  const category = e.category as ArticleCategory;
  if (!PLATFORMS.has(platform) || !CATEGORIES.has(category)) return null;
  if (!Number.isInteger(e.id)) return null;
  const url = httpsUrl(e.url, 500);
  if (!url || !onPlatform(platform, url)) return null;
  const title = text(e.title, 200);
  const date = typeof e.published_on === "string" && /^\d{4}-\d{2}-\d{2}$/.test(e.published_on) ? e.published_on : null;
  if (!title || !date) return null;
  const cover = httpsUrl(e.cover_image_url, 1000);
  const minutes = Number.isInteger(e.reading_minutes) && (e.reading_minutes as number) > 0 ? (e.reading_minutes as number) : null;
  const tags = Array.isArray(e.tags) ? e.tags.filter((t): t is string => typeof t === "string").map((t) => t.slice(0, 40)).slice(0, 8) : [];

  return {
    id: `site-${e.id}`,
    slug: `site-${e.id}`,
    title,
    excerpt: text(e.excerpt, 600),
    platform,
    publishedAt: date,
    coverImage: cover ? { src: cover.toString(), alt: "" } : null,
    category,
    tags,
    readingTime: minutes,
    externalUrl: url.toString(),
    featured: e.featured === true,
    status: "published",
  };
}

/** Drops later entries whose link was already seen (case- and trailing-slash-insensitive). */
export function dedupeByUrl(list: Article[]): Article[] {
  const seen = new Set<string>();
  return list.filter((a) => {
    if (!a.externalUrl) return true;
    const key = a.externalUrl.toLowerCase().replace(/\/+$/, "");
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}

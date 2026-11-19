import { profile } from "@/data/profile";

/**
 * Canonical public origin, e.g. "https://example.com" (no trailing slash), or null when unknown.
 * SITE_URL wins; on Vercel the production domain is used automatically. Read at build/render time
 * on the server only. Without it, sitemap.xml is empty and no canonical metadataBase is set.
 */
function resolveSiteUrl(): string | null {
  const vercel = process.env.VERCEL_PROJECT_PRODUCTION_URL;
  const raw = process.env.SITE_URL || (vercel ? `https://${vercel}` : "");
  if (!raw) return null;
  try {
    const url = new URL(raw);
    return url.protocol === "https:" || url.protocol === "http:" ? url.origin : null;
  } catch {
    return null;
  }
}

export const siteUrl = resolveSiteUrl();

export const siteConfig = {
  name: profile.wordmark,
  title: `${profile.name} — ${profile.role}`,
  description: `${profile.name}, ${profile.role}. ${profile.tagline} ${profile.affiliation.degree}, ${profile.affiliation.institution}.`,
  locale: "en_GB",
  /** Mirrors --background in globals.css (metadata cannot read CSS variables). */
  themeColor: "#101116",
} as const;

import type { Article } from "@/types/content";
import { backendHeaders, backendUrl } from "@/lib/backend";
import { toArticle } from "@/lib/feeds/writing-entries";

/**
 * Writing entries added in /admin/writing (backend GET /public/writing) → Article[].
 *
 * - Server only; refreshed at most once a minute, so a post added in the admin
 *   is on the site within about a minute, with no deploy.
 * - Never throws: if the backend is down the site shows the Medium feed and the
 *   hand-written entries in data/articles.ts.
 * - Every field is re-checked here (platform hosts, https, known topics), so a
 *   malformed response cannot put an arbitrary link or text block on the page.
 */

const REVALIDATE_SECONDS = 60;

export async function fetchSiteWriting(): Promise<Article[]> {
  try {
    const res = await fetch(backendUrl("/public/writing"), {
      headers: { accept: "application/json", ...backendHeaders() },
      next: { revalidate: REVALIDATE_SECONDS, tags: ["site-writing"] },
      // A sleeping free-tier backend takes 30–60 s to wake; never hold the page for it.
      signal: AbortSignal.timeout(5000),
    });
    if (!res.ok) return [];
    const data = (await res.json()) as { entries?: unknown };
    return Array.isArray(data.entries) ? data.entries.flatMap((e) => toArticle(e) ?? []) : [];
  } catch {
    return [];
  }
}

import type { MetadataRoute } from "next";
import { projects } from "@/data/projects";
import { siteUrl } from "@/lib/site";

/**
 * Public, hand-written pages only. Repository-backed pages depend on the backend and are reached
 * through links. Empty when the canonical origin is unknown (a sitemap needs absolute URLs).
 */
export default function sitemap(): MetadataRoute.Sitemap {
  if (!siteUrl) return [];
  const pages = ["/", "/projects", "/articles"].map((path) => ({ url: `${siteUrl}${path === "/" ? "" : path}` }));
  return [...pages, ...projects.map((p) => ({ url: `${siteUrl}/projects/${p.slug}` }))];
}

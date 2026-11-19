import type { MetadataRoute } from "next";
import { siteUrl } from "@/lib/site";

/** The admin console and the backend proxy are never meant for crawlers. */
export default function robots(): MetadataRoute.Robots {
  return {
    rules: { userAgent: "*", allow: "/", disallow: ["/admin", "/api/"] },
    ...(siteUrl ? { sitemap: `${siteUrl}/sitemap.xml` } : {}),
  };
}

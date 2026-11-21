import type { Article, ArticleCategory } from "@/types/content";

/**
 * Medium → Article[] via Medium's public RSS feed (https://medium.com/feed/@username).
 *
 * - Runs on the server only; the page is regenerated at most once per
 *   `revalidateSeconds` (ISR), so new posts appear automatically within the hour.
 * - Never throws: any network / parse problem returns [] and the site falls
 *   back to the hand-maintained entries in data/articles.ts.
 * - Only text and the cover image URL are taken from the feed — the article
 *   HTML itself is never rendered on this site.
 * - Medium's feed contains the most recent ~10 stories.
 */

const ENTITY: Record<string, string> = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'", nbsp: " " };

function decode(s: string) {
  return s
    .replace(/&#x([0-9a-f]+);/gi, (_, h) => String.fromCodePoint(parseInt(h, 16)))
    .replace(/&#(\d+);/g, (_, d) => String.fromCodePoint(Number(d)))
    .replace(/&([a-z]+);/gi, (m, n) => ENTITY[n.toLowerCase()] ?? m);
}

/** Text of the first <tag>…</tag>, with CDATA unwrapped. */
function field(xml: string, tag: string) {
  const m = xml.match(new RegExp(`<${tag}[^>]*>([\\s\\S]*?)</${tag}>`));
  return m ? m[1].replace(/^\s*<!\[CDATA\[/, "").replace(/\]\]>\s*$/, "").trim() : "";
}

function fields(xml: string, tag: string) {
  return [...xml.matchAll(new RegExp(`<${tag}[^>]*>([\\s\\S]*?)</${tag}>`, "g"))].map((m) =>
    m[1].replace(/^\s*<!\[CDATA\[/, "").replace(/\]\]>\s*$/, "").trim(),
  );
}

function plainText(html: string) {
  return decode(
    html
      .replace(/<(script|style|figure|figcaption)[\s\S]*?<\/\1>/gi, " ")
      .replace(/<[^>]+>/g, " "),
  )
    .replace(/\s+/g, " ")
    .trim();
}

function excerptOf(text: string, max = 200) {
  if (text.length <= max) return text;
  const cut = text.slice(0, max);
  return `${cut.slice(0, cut.lastIndexOf(" ")).replace(/[,.;:–—-]+$/, "")}…`;
}

/** First real image in the post (Medium appends a 1×1 tracking pixel — skip it). */
function coverOf(html: string) {
  for (const m of html.matchAll(/<img[^>]+src="([^"]+)"/g)) {
    const src = decode(m[1]);
    if (/^https:\/\//.test(src) && !src.includes("/_/stat")) return src;
  }
  return null;
}

/** Medium tags → site topics. First match wins; otherwise `fallback`. */
const TOPIC_RULES: [ArticleCategory, RegExp][] = [
  ["cv", /computer-vision|opencv|image|yolo|object-detection|vision/],
  ["research", /research|paper|ieee|publication|cryptograph|academic/],
  ["ml", /machine-learning|^ml$|data-science|xgboost|scikit|predictive|deep-learning|neural/],
  ["ai", /artificial-intelligence|^ai$|llm|genai|generative|rag|gpt|gemini|agent/],
  ["software", /programming|software|backend|frontend|python|java|web-dev|devops|api|engineering|coding/],
  ["personal", /career|life|personal|learning|productivity|student|journey|reflection|community|volunteer|^ngos?(-|$)|nonprofit|social-impact/],
];

function topicOf(tags: string[], fallback: ArticleCategory): ArticleCategory {
  for (const [topic, re] of TOPIC_RULES) if (tags.some((t) => re.test(t))) return topic;
  return fallback;
}

export async function fetchMediumArticles(
  username: string,
  { revalidateSeconds = 3600, fallbackTopic = "ai" as ArticleCategory } = {},
): Promise<Article[]> {
  const handle = username.trim().replace(/^@/, "").trim();
  if (!handle) return [];
  try {
    const res = await fetch(`https://medium.com/feed/@${encodeURIComponent(handle)}`, {
      headers: { Accept: "application/rss+xml, application/xml;q=0.9" },
      next: { revalidate: revalidateSeconds, tags: ["medium-feed"] },
    });
    if (!res.ok) return [];
    const xml = await res.text();

    return [...xml.matchAll(/<item>([\s\S]*?)<\/item>/g)].flatMap(([, item]): Article[] => {
      const title = decode(field(item, "title"));
      const link = field(item, "link").split("?")[0];
      if (!title || !/^https:\/\//.test(link)) return [];
      const html = field(item, "content:encoded");
      const text = plainText(html);
      const tags = fields(item, "category").map((t) => decode(t).toLowerCase());
      const date = new Date(field(item, "pubDate"));
      const id = link.split("-").pop() || link;
      const cover = coverOf(html);
      return [
        {
          id: `medium-${id}`,
          slug: `medium-${id}`,
          title,
          excerpt: excerptOf(text),
          platform: "medium",
          publishedAt: Number.isNaN(date.getTime()) ? null : date.toISOString().slice(0, 10),
          coverImage: cover ? { src: cover, alt: "" } : null,
          category: topicOf(tags, fallbackTopic),
          tags: tags.slice(0, 5).map((t) => t.replace(/-/g, " ")),
          // Same basis Medium uses (~238 wpm), from the full text in the feed.
          readingTime: text ? Math.max(1, Math.round(text.split(" ").length / 238)) : null,
          externalUrl: link,
          featured: false,
          status: "published",
        },
      ];
    });
  } catch {
    return [];
  }
}

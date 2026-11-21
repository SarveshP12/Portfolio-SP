// Unit tests for the Medium RSS parser (src/lib/feeds/medium.ts).
// Runs on Node's built-in test runner (Node >= 23 strips TypeScript types natively):
//   npm run test:unit
// The feed below is synthetic but mirrors the structure of a real
// medium.com/feed/@user response (channel <link>s before the items, CDATA,
// a 1x1 tracking pixel after the cover image). No network is used.
import { afterEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import { fetchMediumArticles } from "../../src/lib/feeds/medium.ts";

const POST_URL = "https://medium.com/@someone/a-story-about-volunteering-abc123def456";

function item({ title, link, categories, html, date = "Thu, 31 Aug 2023 13:57:52 GMT" }) {
  return `<item>
    <title><![CDATA[${title}]]></title>
    <link>${link}?source=rss-xyz------2</link>
    <guid isPermaLink="false">https://medium.com/p/abc123def456</guid>
    ${categories.map((c) => `<category><![CDATA[${c}]]></category>`).join("\n    ")}
    <dc:creator><![CDATA[Someone]]></dc:creator>
    <pubDate>${date}</pubDate>
    <content:encoded><![CDATA[${html}]]></content:encoded>
  </item>`;
}

function feed(...items) {
  return `<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel>
  <title><![CDATA[Stories by Someone on Medium]]></title>
  <link>https://medium.com/@someone?source=rss-xyz------2</link>
  ${items.join("\n")}
  </channel></rss>`;
}

const realOriginalFetch = globalThis.fetch;
let calls = [];

function stubFetch(body, { status = 200, throws = false } = {}) {
  calls = [];
  globalThis.fetch = async (url, init) => {
    calls.push({ url: String(url), init });
    if (throws) throw new Error("network down");
    return new Response(body, { status });
  };
}

afterEach(() => {
  globalThis.fetch = realOriginalFetch;
});

describe("fetchMediumArticles", () => {
  it("maps a feed item to a published article with text-only fields", async () => {
    const html =
      `<h3>Heading</h3><figure><img alt="" src="https://cdn-images-1.medium.com/max/810/1*cover.png" /><figcaption>cap</figcaption></figure>` +
      `<p>Tom &amp; Jerry&#8217;s <strong>story</strong> <script>alert(1)</script>begins here.</p>` +
      `<img src="https://medium.com/_/stat?event=post.clientViewed&referrerSource=full_rss&postId=abc123def456" width="1" height="1" alt="">`;
    stubFetch(feed(item({ title: "Guiding &amp; Light", link: POST_URL, categories: ["hiv-aids", "community-service"], html })));

    const [a, ...rest] = await fetchMediumArticles("@someone");

    assert.equal(rest.length, 0);
    assert.equal(calls[0].url, "https://medium.com/feed/@someone");
    assert.equal(a.title, "Guiding & Light");
    assert.equal(a.platform, "medium");
    assert.equal(a.status, "published");
    assert.equal(a.externalUrl, POST_URL, "query string is stripped and the channel link is not used");
    assert.equal(a.id, "medium-abc123def456");
    assert.equal(a.publishedAt, "2023-08-31");
    assert.deepEqual(a.coverImage, { src: "https://cdn-images-1.medium.com/max/810/1*cover.png", alt: "" });
    assert.equal(a.category, "personal", "community-service maps to Personal Insights");
    assert.deepEqual(a.tags, ["hiv aids", "community service"]);
    assert.equal(a.excerpt, "Heading Tom & Jerry’s story begins here.");
    assert.ok(!/[<>]/.test(a.excerpt), "no HTML reaches the excerpt");
    assert.equal(a.readingTime, 1);
  });

  it("skips the tracking pixel when it is the only image", async () => {
    stubFetch(feed(item({
      title: "No cover",
      link: POST_URL,
      categories: [],
      html: `<p>Hi</p><img src="https://medium.com/_/stat?event=x" width="1" height="1">`,
    })));
    const [a] = await fetchMediumArticles("someone");
    assert.equal(a.coverImage, null);
  });

  it("maps tags to topics and falls back when nothing matches", async () => {
    stubFetch(feed(
      item({ title: "A", link: `${POST_URL}1`, categories: ["computer-vision"], html: "<p>a</p>" }),
      item({ title: "B", link: `${POST_URL}2`, categories: ["mongodb"], html: "<p>b</p>" }),
      item({ title: "C", link: `${POST_URL}3`, categories: ["llm", "python"], html: "<p>c</p>" }),
    ));
    const [a, b, c] = await fetchMediumArticles("someone", { fallbackTopic: "research" });
    assert.equal(a.category, "cv");
    assert.equal(b.category, "research", "'mongodb' must not match the ngo rule");
    assert.equal(c.category, "ai");
  });

  it("truncates long excerpts on a word boundary", async () => {
    const words = Array.from({ length: 120 }, (_, i) => `word${i}`).join(" ");
    stubFetch(feed(item({ title: "Long", link: POST_URL, categories: [], html: `<p>${words}</p>` })));
    const [a] = await fetchMediumArticles("someone");
    assert.ok(a.excerpt.length <= 201);
    assert.ok(a.excerpt.endsWith("…"));
    assert.match(a.excerpt, /word\d+…$/);
  });

  it("drops items without a title or an https link", async () => {
    stubFetch(feed(
      item({ title: "", link: POST_URL, categories: [], html: "<p>x</p>" }),
      item({ title: "Bad link", link: "javascript:alert(1)//", categories: [], html: "<p>x</p>" }),
    ));
    assert.deepEqual(await fetchMediumArticles("someone"), []);
  });

  it("returns [] on HTTP errors, network errors, and empty handles", async () => {
    stubFetch("nope", { status: 404 });
    assert.deepEqual(await fetchMediumArticles("someone"), []);
    stubFetch("", { throws: true });
    assert.deepEqual(await fetchMediumArticles("someone"), []);
    stubFetch(feed());
    assert.deepEqual(await fetchMediumArticles("  @ "), []);
    assert.equal(calls.length, 0, "no request for an empty handle");
  });
});

// Unit tests for src/lib/feeds/writing-entries.ts: mapping backend /public/writing entries onto
// Article, and de-duplicating posts that appear in more than one source.
//   npm run test:unit
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { dedupeByUrl, toArticle } from "../../src/lib/feeds/writing-entries.ts";

const LI = "https://www.linkedin.com/posts/someone_rag-activity-7260000000000000000-AbCd";

const entry = (overrides = {}) => ({
  id: 7,
  platform: "linkedin",
  url: LI,
  title: "  Shipping agentic RAG  ",
  excerpt: "What I learned.",
  category: "ai",
  tags: ["rag", "agents"],
  published_on: "2026-11-18",
  cover_image_url: null,
  reading_minutes: null,
  featured: false,
  ...overrides,
});

describe("toArticle", () => {
  it("maps a backend entry to a published Article", () => {
    assert.deepEqual(toArticle(entry()), {
      id: "site-7",
      slug: "site-7",
      title: "Shipping agentic RAG",
      excerpt: "What I learned.",
      platform: "linkedin",
      publishedAt: "2026-11-18",
      coverImage: null,
      category: "ai",
      tags: ["rag", "agents"],
      readingTime: null,
      externalUrl: LI,
      featured: false,
      status: "published",
    });
  });

  it("keeps an https cover and a positive reading time", () => {
    const a = toArticle(entry({ cover_image_url: "https://media.licdn.com/x.png?e=1", reading_minutes: 4, featured: true }));
    assert.deepEqual(a.coverImage, { src: "https://media.licdn.com/x.png?e=1", alt: "" });
    assert.equal(a.readingTime, 4);
    assert.equal(a.featured, true);
  });

  it("drops unsafe or malformed covers and reading times instead of the whole entry", () => {
    const a = toArticle(entry({ cover_image_url: "javascript:alert(1)", reading_minutes: -3, featured: "yes" }));
    assert.equal(a.coverImage, null);
    assert.equal(a.readingTime, null);
    assert.equal(a.featured, false);
  });

  for (const [why, overrides] of [
    ["link on another host", { url: "https://evil.example/posts/x" }],
    ["host suffix trick", { url: "https://www.linkedin.com.evil.example/posts/x" }],
    ["http link", { url: "http://www.linkedin.com/posts/x" }],
    ["javascript link", { url: "javascript:alert(1)" }],
    ["credentials in link", { url: "https://a:b@www.linkedin.com/posts/x" }],
    ["medium link on a linkedin entry", { url: "https://medium.com/@a/b" }],
    ["unknown platform", { platform: "twitter" }],
    ["unknown topic", { category: "crypto" }],
    ["blank title", { title: "   " }],
    ["bad date", { published_on: "18/11/2026" }],
    ["non-integer id", { id: "7" }],
  ]) {
    it(`rejects an entry with ${why}`, () => {
      assert.equal(toArticle(entry(overrides)), null);
    });
  }

  it("accepts Medium subdomains for Medium entries", () => {
    const a = toArticle(entry({ platform: "medium", url: "https://someone.medium.com/a-story-1" }));
    assert.equal(a.externalUrl, "https://someone.medium.com/a-story-1");
  });

  it("rejects non-objects and caps tags", () => {
    assert.equal(toArticle(null), null);
    assert.equal(toArticle("x"), null);
    const a = toArticle(entry({ tags: ["a", 1, "b", "c", "d", "e", "f", "g", "h", "i"] }));
    assert.deepEqual(a.tags, ["a", "b", "c", "d", "e", "f", "g", "h"]);
  });
});

describe("dedupeByUrl", () => {
  const art = (id, externalUrl) => ({ id, externalUrl });

  it("keeps the first source for a link, ignoring case and trailing slashes", () => {
    const out = dedupeByUrl([
      art("admin", "https://medium.com/@a/story-1"),
      art("code", "https://Medium.com/@a/story-1/"),
      art("feed", "https://medium.com/@a/story-2"),
    ]);
    assert.deepEqual(out.map((a) => a.id), ["admin", "feed"]);
  });

  it("never drops entries without a link (draft placeholders)", () => {
    assert.equal(dedupeByUrl([art("d1", null), art("d2", null)]).length, 2);
  });
});

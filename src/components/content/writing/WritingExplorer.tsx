"use client";

import { ArrowRight, Search, X } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import Link from "next/link";
import { useDeferredValue, useId, useMemo, useState } from "react";
import type { Article, ArticleCategory, ArticlePlatform } from "@/types/content";
import { categoryMeta, platformMeta } from "@/data/articles";
import { LinkedInIcon, MediumIcon } from "@/components/ui/BrandIcons";
import { cn } from "@/lib/utils";
import { ArticleCard } from "./ArticleCard";

const ease = [0.22, 1, 0.36, 1] as const;
const spring = { type: "spring", stiffness: 380, damping: 32 } as const;
/** Rows beside the lead card on the homepage. */
const SPOTLIGHT_ROWS = 4;

function haystack(a: Article) {
  return [a.title, a.excerpt, platformMeta[a.platform].label, categoryMeta[a.category].label, ...a.tags].join(" ").toLowerCase();
}

/**
 * Writing browser.
 *
 * - layout "spotlight" (homepage): fits one desktop screen — a lead card
 *   (the featured article while browsing, else the top result) beside a
 *   short stacked list, then a link to the archive. Fills its parent's height.
 * - layout "archive" (/articles): featured card + full grid with load-more.
 */
export function WritingExplorer({
  articles,
  layout = "archive",
  pageSize = 9,
  cardHeadingLevel = "h3",
}: {
  articles: Article[];
  layout?: "spotlight" | "archive";
  /** Archive: items per "load more" step. */
  pageSize?: number;
  /** Heading level for card titles — one below the surrounding heading. */
  cardHeadingLevel?: "h2" | "h3";
}) {
  const uid = useId();
  const spotlight = layout === "spotlight";
  const [platform, setPlatform] = useState<ArticlePlatform | "all">("all");
  const [topic, setTopic] = useState<ArticleCategory | null>(null);
  const [query, setQuery] = useState("");
  const [shown, setShown] = useState(pageSize);
  const deferred = useDeferredValue(query);

  const index = useMemo(() => new Map(articles.map((a) => [a.id, haystack(a)])), [articles]);
  const terms = deferred.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const results = articles.filter(
    (a) =>
      (platform === "all" || a.platform === platform) &&
      (!topic || a.category === topic) &&
      terms.every((t) => index.get(a.id)!.includes(t)),
  );

  const allDrafts = articles.length > 0 && articles.every((a) => a.status === "draft");
  const browsing = platform === "all" && !topic && terms.length === 0;
  const featured = browsing ? (articles.find((a) => a.featured) ?? null) : null;

  const platformCount = (p: ArticlePlatform | "all") => (p === "all" ? articles.length : articles.filter((a) => a.platform === p).length);
  const topics = (Object.keys(categoryMeta) as ArticleCategory[]).map((id) => ({
    id,
    ...categoryMeta[id],
    count: articles.filter((a) => a.category === id).length,
  }));

  const resetPaging = () => setShown(pageSize);
  const reset = () => {
    setPlatform("all");
    setTopic(null);
    setQuery("");
    resetPaging();
  };

  /* ── Controls ── */
  const controls = (
    <div className="shrink-0">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div role="group" aria-label="Filter by platform" className="inline-flex self-start rounded-full border border-foreground/15 bg-surface/40 p-1">
          {(["all", "linkedin", "medium"] as const).map((p) => {
            const active = platform === p;
            const Icon = p === "medium" ? MediumIcon : p === "linkedin" ? LinkedInIcon : null;
            return (
              <button
                key={p}
                type="button"
                aria-pressed={active}
                onClick={() => {
                  setPlatform(p);
                  resetPaging();
                }}
                className={cn(
                  "relative flex items-center gap-2 rounded-full px-4 text-sm transition-colors duration-300",
                  spotlight ? "py-1" : "py-1.5",
                  active ? "text-accent-foreground" : "text-foreground/70 hover:text-foreground",
                )}
              >
                {active && (
                  <motion.span
                    layoutId={`${uid}-platform`}
                    aria-hidden
                    className="absolute inset-0 rounded-full bg-gradient-to-r from-accent-tint to-accent-secondary"
                    transition={spring}
                  />
                )}
                {Icon && <Icon className="relative size-3.5" />}
                <span className="relative font-medium">{p === "all" ? "All" : platformMeta[p].label}</span>
                <span className={cn("relative font-mono text-xs", active ? "text-accent-foreground/60" : "text-foreground/40")}>
                  {platformCount(p)}
                </span>
              </button>
            );
          })}
        </div>

        <label className="relative flex items-center">
          <span className="sr-only">Search writing</span>
          <Search aria-hidden className="pointer-events-none absolute left-3.5 size-4 text-foreground/45" />
          <input
            type="search"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              resetPaging();
            }}
            placeholder="Search titles, topics, tags…"
            className={cn(
              "w-full rounded-full border border-foreground/15 bg-surface/40 pl-10 pr-9 text-sm text-foreground transition-colors placeholder:text-foreground/40 focus:border-accent/60 focus:outline-none lg:w-80 [&::-webkit-search-cancel-button]:hidden",
              spotlight ? "h-9" : "h-10",
            )}
          />
          {query && (
            <button
              type="button"
              onClick={() => setQuery("")}
              className="absolute right-2.5 grid size-6 place-items-center rounded-full text-foreground/55 hover:text-foreground"
            >
              <X aria-hidden className="size-3.5" />
              <span className="sr-only">Clear search</span>
            </button>
          )}
        </label>
      </div>

      <div role="group" aria-label="Filter by topic" className={cn("flex flex-wrap gap-2", spotlight ? "mt-3" : "mt-4")}>
        {topics.map((t) => {
          const active = topic === t.id;
          return (
            <button
              key={t.id}
              type="button"
              aria-pressed={active}
              onClick={() => {
                setTopic(active ? null : t.id);
                resetPaging();
              }}
              className={cn(
                "relative flex items-center gap-2 rounded-full border px-3 text-[0.8125rem] transition-colors duration-300",
                spotlight ? "py-0.5" : "py-1",
                active ? "text-foreground" : "border-foreground/10 text-foreground/65 hover:border-foreground/30 hover:text-foreground",
              )}
              style={active ? { borderColor: t.color } : undefined}
            >
              {active && (
                <motion.span
                  layoutId={`${uid}-topic`}
                  aria-hidden
                  className="absolute inset-0 rounded-full"
                  style={{ background: `color-mix(in srgb, ${t.color} 16%, transparent)` }}
                  transition={spring}
                />
              )}
              <span aria-hidden className="relative size-1.5 rounded-full" style={{ background: t.color }} />
              <span className="relative">{t.label}</span>
              <span className="relative font-mono text-[0.6875rem] text-foreground/40">{t.count}</span>
            </button>
          );
        })}
        {topic && (
          <button type="button" onClick={() => setTopic(null)} className="px-2 text-[0.8125rem] text-foreground-secondary underline-offset-4 hover:text-foreground hover:underline">
            Clear topic
          </button>
        )}
      </div>

      {allDrafts && (
        <p
          className={cn(
            "flex items-start gap-2.5 rounded-xl border border-dashed border-status-pending/40 bg-status-pending/5 text-foreground/80",
            spotlight ? "mt-3 px-3.5 py-2 text-[0.8125rem]" : "mt-6 px-4 py-3 text-sm",
          )}
        >
          <span aria-hidden className="mt-1.5 size-1.5 shrink-0 rounded-full bg-status-pending" />
          <span>
            <strong className="font-medium text-foreground">No articles published yet.</strong> The cards below are draft
            placeholders showing where LinkedIn posts and Medium articles will appear. They are not real publications.
          </span>
        </p>
      )}

      <p aria-live="polite" className="sr-only">
        {results.length} {results.length === 1 ? "entry" : "entries"} shown
      </p>
    </div>
  );

  const empty = (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      className={cn(
        "flex flex-col items-center justify-center rounded-[1.5rem] border border-dashed border-foreground/20 px-6 text-center",
        spotlight ? "mt-4 py-12 lg:min-h-0 lg:flex-1" : "mt-10 py-16",
      )}
    >
      <Search aria-hidden className="size-6 text-foreground/40" />
      <p className="mt-4 font-display text-xl text-foreground">Nothing matches that yet.</p>
      <p className="mt-2 max-w-sm text-sm text-foreground/60">Try a broader search or a different platform or topic.</p>
      <button
        type="button"
        onClick={reset}
        className="mt-6 rounded-full border border-foreground/20 px-4 py-2 text-sm text-foreground/85 transition-colors hover:border-accent/60 hover:text-foreground"
      >
        Clear search and filters
      </button>
    </motion.div>
  );

  /* ── Homepage: lead + list, one screen ── */
  if (spotlight) {
    const lead = featured ?? results[0] ?? null;
    const others = results.filter((a) => a.id !== lead?.id);
    const list = others.slice(0, SPOTLIGHT_ROWS);
    const more = others.length - list.length;

    return (
      <div className="lg:flex lg:h-full lg:min-h-0 lg:flex-col">
        {controls}
        {lead ? (
          <div
            className={cn(
              "mt-4 grid gap-4 lg:min-h-0 lg:flex-1",
              // With nothing to list beside it, the lead card takes the full width.
              list.length > 0 ? "lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]" : "lg:grid-rows-[minmax(0,1fr)_auto]",
            )}
          >
            <AnimatePresence mode="wait" initial={false}>
              <motion.div
                key={lead.id}
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -8 }}
                transition={{ duration: 0.35, ease }}
                className="lg:min-h-0"
              >
                <ArticleCard article={lead} variant="lead" headingLevel={cardHeadingLevel} />
              </motion.div>
            </AnimatePresence>

            <div className="flex flex-col gap-3 lg:min-h-0">
              <ul
                className="grid gap-3 lg:min-h-0 lg:flex-1"
                style={{ gridTemplateRows: list.length ? `repeat(${SPOTLIGHT_ROWS}, minmax(0, 1fr))` : undefined }}
              >
                <AnimatePresence mode="popLayout" initial={false}>
                  {list.map((a) => (
                    <motion.li
                      key={a.id}
                      layout
                      initial={{ opacity: 0, x: 16 }}
                      animate={{ opacity: 1, x: 0 }}
                      exit={{ opacity: 0, scale: 0.97 }}
                      transition={{ duration: 0.35, ease }}
                      className="min-h-0"
                    >
                      <ArticleCard article={a} variant="row" headingLevel={cardHeadingLevel} />
                    </motion.li>
                  ))}
                </AnimatePresence>
              </ul>
              <Link
                href="/articles"
                className="group inline-flex shrink-0 items-center justify-between rounded-2xl border border-foreground/15 px-4 py-2.5 text-sm text-foreground transition-colors hover:border-accent/60 hover:bg-surface/60"
              >
                <span>
                  {more > 0 ? `${more} more in the writing archive` : "Open the full writing archive"}
                </span>
                <ArrowRight aria-hidden className="size-4 text-accent-secondary transition-transform group-hover:translate-x-0.5" />
              </Link>
            </div>
          </div>
        ) : (
          empty
        )}
      </div>
    );
  }

  /* ── Archive: featured + grid + load more ── */
  const rest = featured ? results.filter((a) => a.id !== featured.id) : results;
  const grid = rest.slice(0, shown);
  const hidden = rest.length - grid.length;

  return (
    <div>
      {controls}

      <AnimatePresence initial={false}>
        {featured && (
          <motion.div
            key="featured"
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
            transition={{ duration: 0.45, ease }}
            className="overflow-hidden"
          >
            <div className="pt-10">
              <ArticleCard article={featured} variant="featured" headingLevel={cardHeadingLevel} />
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {results.length > 0 ? (
        <motion.ul layout className="mt-6 grid gap-5 md:grid-cols-2 lg:grid-cols-3">
          <AnimatePresence mode="popLayout" initial={false}>
            {grid.map((a) => (
              <motion.li
                key={a.id}
                layout
                initial={{ opacity: 0, y: 16, scale: 0.97 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, scale: 0.96 }}
                transition={{ duration: 0.4, ease }}
              >
                <ArticleCard article={a} headingLevel={cardHeadingLevel} />
              </motion.li>
            ))}
          </AnimatePresence>
        </motion.ul>
      ) : (
        empty
      )}

      {hidden > 0 && (
        <div className="mt-10 flex justify-center">
          <button
            type="button"
            onClick={() => setShown((n) => n + pageSize)}
            className="inline-flex items-center gap-2 rounded-full border border-foreground/20 px-5 py-2.5 text-sm text-foreground transition-colors hover:border-accent/60"
          >
            Load more <span className="font-mono text-xs text-foreground/50">{hidden} left</span>
          </button>
        </div>
      )}
    </div>
  );
}

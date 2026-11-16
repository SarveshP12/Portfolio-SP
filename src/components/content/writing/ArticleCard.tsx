import { ArrowUpRight, Clock } from "lucide-react";
import type { Article } from "@/types/content";
import { categoryMeta, platformMeta } from "@/data/articles";
import { LinkedInIcon, MediumIcon } from "@/components/ui/BrandIcons";
import { cn } from "@/lib/utils";
import { ArticleCover } from "./ArticleCover";

const dateFormat = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric" });

export type ArticleCardVariant = "featured" | "standard" | "lead" | "row";

export function PlatformBadge({ platform, small, className }: { platform: Article["platform"]; small?: boolean; className?: string }) {
  const Icon = platform === "medium" ? MediumIcon : LinkedInIcon;
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border border-foreground/15 bg-background/70 font-medium text-foreground backdrop-blur-md",
        small ? "px-2 py-0.5 text-[0.625rem]" : "px-2.5 py-1 text-[0.6875rem]",
        className,
      )}
    >
      <Icon className={small ? "size-2.5" : "size-3"} />
      {platformMeta[platform].label}
    </span>
  );
}

function DraftBadge() {
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-dashed border-status-pending/60 bg-background/70 px-2.5 py-1 font-mono text-[0.625rem] uppercase tracking-[0.12em] text-status-pending backdrop-blur-md">
      <span aria-hidden className="size-1.5 rounded-full bg-status-pending" />
      Draft placeholder
    </span>
  );
}

function Meta({ article, compact }: { article: Article; compact?: boolean }) {
  const cat = categoryMeta[article.category];
  const isDraft = article.status === "draft";
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1 font-mono text-[0.6875rem] uppercase tracking-[0.1em] text-foreground-secondary">
      <span className="inline-flex items-center gap-1.5 text-foreground/80">
        <span aria-hidden className="size-1.5 rounded-full" style={{ background: cat.color }} />
        {cat.label}
      </span>
      <span aria-hidden className="text-foreground/25">/</span>
      {article.publishedAt ? (
        <time dateTime={article.publishedAt}>{dateFormat.format(new Date(article.publishedAt))}</time>
      ) : compact && isDraft ? (
        <span className="text-status-pending">Draft</span>
      ) : (
        <span>Not yet published</span>
      )}
      {article.readingTime && (
        <span className="inline-flex items-center gap-1">
          <Clock aria-hidden className="size-3" />
          {article.readingTime} min
          {!compact && " read"}
        </span>
      )}
    </div>
  );
}

/**
 * Editorial article card. Published → the whole card is one external link
 * (new tab). Draft → dashed, muted, not a link.
 *
 * - featured: wide, cover beside the story (archive)
 * - standard: cover on top (archive grid)
 * - lead:     fills its container's height, cover flexes (homepage)
 * - row:      thumbnail + meta + title, for a stacked list (homepage)
 */
export function ArticleCard({
  article,
  variant = "standard",
  headingLevel = "h3",
}: {
  article: Article;
  variant?: ArticleCardVariant;
  headingLevel?: "h2" | "h3" | "h4";
}) {
  const Heading = headingLevel;
  const featured = variant === "featured";
  const lead = variant === "lead";
  const row = variant === "row";
  const isDraft = article.status === "draft" || !article.externalUrl;

  const title = isDraft ? (
    article.title
  ) : (
    <a
      href={article.externalUrl!}
      target="_blank"
      rel="noopener noreferrer"
      className="after:absolute after:inset-0 after:z-10 after:rounded-[inherit] focus-visible:outline-none"
    >
      {article.title}
      <span className="sr-only"> ({platformMeta[article.platform].verb}, opens in a new tab)</span>
    </a>
  );

  return (
    <article
      className={cn(
        "group relative flex h-full overflow-hidden border bg-surface/70 transition-[transform,border-color,box-shadow,background-color] duration-500 ease-[cubic-bezier(0.22,1,0.36,1)]",
        row ? "rounded-2xl" : "rounded-[1.5rem]",
        isDraft
          ? "border-dashed border-foreground/15"
          : "border-border hover:-translate-y-1 hover:border-accent/50 hover:bg-surface hover:shadow-[0_24px_60px_-30px_color-mix(in_srgb,var(--accent)_60%,transparent)] focus-within:-translate-y-1 focus-within:border-accent/60 has-[a:focus-visible]:outline-2 has-[a:focus-visible]:outline-offset-4 has-[a:focus-visible]:outline-[var(--focus-ring)]",
        featured ? "flex-col md:flex-row" : row ? "flex-row" : "flex-col",
      )}
    >
      {/* Cover */}
      <div
        className={cn(
          "relative shrink-0",
          featured && "aspect-[16/10] md:aspect-auto md:w-[55%]",
          variant === "standard" && "aspect-[16/9]",
          lead && "aspect-[16/9] lg:aspect-auto lg:min-h-0 lg:flex-1",
          row && "w-28 sm:w-36 lg:w-[32%]",
        )}
      >
        <ArticleCover
          article={article}
          sizes={
            featured || lead
              ? "(min-width: 1024px) 50vw, 100vw"
              : row
                ? "(min-width: 1024px) 15vw, 144px"
                : "(min-width: 1024px) 33vw, (min-width: 768px) 50vw, 100vw"
          }
          className={cn("absolute inset-0", isDraft && "opacity-60 saturate-50")}
        />
        <div className={cn("absolute flex flex-wrap gap-2", row ? "left-2.5 top-2.5" : "left-4 top-4")}>
          <PlatformBadge platform={article.platform} small={row} />
          {(featured || lead) && !isDraft && article.featured && (
            <span className="inline-flex items-center rounded-full bg-gradient-to-r from-accent-tint to-accent-secondary px-2.5 py-1 font-mono text-[0.625rem] font-semibold uppercase tracking-[0.12em] text-accent-foreground">
              Featured
            </span>
          )}
        </div>
        {isDraft && !row && (
          <div className="absolute bottom-4 left-4">
            <DraftBadge />
          </div>
        )}
      </div>

      {/* Body */}
      <div
        className={cn(
          "flex min-w-0 flex-1 flex-col",
          featured && "p-7 sm:p-10",
          variant === "standard" && "p-6",
          lead && "flex-none p-6 lg:p-[clamp(1rem,2.4vh,1.75rem)]",
          row && "justify-center gap-1.5 px-4 py-3 lg:py-[clamp(0.5rem,1.4vh,0.875rem)]",
        )}
      >
        {(featured || (lead && article.featured)) && (
          <p className={cn("font-mono text-eyebrow uppercase text-accent-secondary", lead ? "mb-3" : "mb-5")}>
            {isDraft ? "Featured slot · awaiting first article" : "Featured writing"}
          </p>
        )}
        <Meta article={article} compact={row} />
        <Heading
          className={cn(
            "font-display font-medium tracking-[-0.015em]",
            featured && "mt-4 text-[clamp(1.5rem,1.1rem+1.4vw,2.25rem)] leading-[1.15]",
            lead && "mt-3 text-[clamp(1.25rem,1rem+0.8vw,1.625rem)] leading-[1.2] lg:text-[clamp(1.125rem,2.8vh,1.625rem)]",
            variant === "standard" && "mt-4 text-title leading-snug",
            row && "line-clamp-2 text-[0.9375rem] leading-snug",
            isDraft ? "text-foreground/70" : "text-foreground",
          )}
        >
          {title}
        </Heading>

        {!row && (
          <p
            className={cn(
              "leading-relaxed text-foreground-secondary",
              featured && "mt-3 text-[0.975rem]",
              lead && "mt-2 line-clamp-2 text-sm",
              variant === "standard" && "mt-3 line-clamp-3 text-sm",
            )}
          >
            {article.excerpt}
          </p>
        )}

        {!row && (
          <div className={cn("flex items-end justify-between gap-4", lead ? "mt-4" : "mt-auto pt-6")}>
            {article.tags.length > 0 ? (
              <ul aria-label="Tags" className="flex flex-wrap gap-1.5">
                {article.tags.slice(0, featured || lead ? 4 : 3).map((t) => (
                  <li key={t} className="rounded-md border border-border px-2 py-0.5 text-xs text-foreground-secondary">
                    #{t}
                  </li>
                ))}
              </ul>
            ) : (
              <span />
            )}
            {isDraft ? (
              <span className="shrink-0 font-mono text-[0.6875rem] uppercase tracking-[0.1em] text-foreground-secondary/70">Link pending</span>
            ) : (
              <span className="inline-flex shrink-0 items-center gap-1 text-sm text-accent-secondary">
                <span className={cn(!(featured || lead) && "sr-only")}>{platformMeta[article.platform].verb}</span>
                <ArrowUpRight
                  aria-hidden
                  className="size-4 transition-transform duration-300 group-hover:-translate-y-0.5 group-hover:translate-x-0.5"
                />
              </span>
            )}
          </div>
        )}
      </div>

      {row && !isDraft && (
        <ArrowUpRight
          aria-hidden
          className="mr-4 size-4 shrink-0 self-center text-accent-secondary transition-transform duration-300 group-hover:-translate-y-0.5 group-hover:translate-x-0.5"
        />
      )}
    </article>
  );
}

import { ArrowUpRight, FolderGit2, Star } from "lucide-react";
import type { RepositorySummary } from "@/types/content";
import { languageColor } from "@/data/activity";
import { cn } from "@/lib/utils";

const dateFmt = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });

/** Accepts YYYY-MM-DD or a full ISO timestamp; never throws on bad input. */
function formatDay(value: string): string {
  const d = new Date(value.length === 10 ? `${value}T00:00:00Z` : value);
  return Number.isNaN(d.getTime()) ? value : dateFmt.format(d);
}

/** Selected repositories. With a URL the whole card links out (new tab). */
export function RepositoryCards({ repositories, sample }: { repositories: RepositorySummary[]; sample: boolean }) {
  return (
    <ul className="grid gap-3 sm:grid-cols-3">
      {repositories.map((r) => (
        <li key={r.name}>
          <article
            className={cn(
              "group relative flex h-full flex-col rounded-xl border bg-surface/60 p-4 transition-[border-color,transform] duration-300 lg:p-[clamp(0.75rem,1.8vh,1rem)]",
              sample ? "border-dashed border-foreground/15" : "border-border",
              r.url && "hover:-translate-y-0.5 hover:border-accent/50",
            )}
          >
            <h4 className="flex items-center gap-2 font-mono text-[0.8125rem] font-medium text-foreground">
              <FolderGit2 aria-hidden className="size-3.5 shrink-0 text-accent-secondary" />
              {r.url ? (
                <a href={r.url} target="_blank" rel="noopener noreferrer" className="truncate after:absolute after:inset-0">
                  {r.name}
                </a>
              ) : (
                <span className="truncate">{r.name}</span>
              )}
              {r.url && <ArrowUpRight aria-hidden className="ml-auto size-3.5 shrink-0 text-accent-secondary" />}
            </h4>
            <p className={cn("mt-2 line-clamp-2 text-xs leading-relaxed", sample ? "text-foreground-secondary/80" : "text-foreground-secondary")}>
              {r.description}
            </p>
            <div className="mt-auto space-y-1 pt-3 text-[0.6875rem] text-foreground-secondary">
              <p className="flex items-center gap-3">
                {r.language && (
                  <span className="inline-flex min-w-0 items-center gap-1.5">
                    <span aria-hidden className="size-2 shrink-0 rounded-full" style={{ background: languageColor[r.language] ?? "var(--foreground-secondary)" }} />
                    <span className="truncate">{r.language}</span>
                  </span>
                )}
                <span className="inline-flex shrink-0 items-center gap-1">
                  <Star aria-hidden className="size-3" />
                  <span className="sr-only">Stars: </span>
                  {r.stars ?? "—"}
                </span>
              </p>
              <p className="flex items-center justify-between gap-2">
                <span className="whitespace-nowrap">
                  {r.updatedAt ? (
                    <>
                      Updated <time dateTime={r.updatedAt}>{formatDay(r.updatedAt)}</time>
                    </>
                  ) : (
                    "Update date —"
                  )}
                </span>
                {!r.url && (
                  <span className="shrink-0 font-mono text-[0.5625rem] uppercase tracking-[0.12em] text-foreground-secondary/70">Link pending</span>
                )}
              </p>
            </div>
          </article>
        </li>
      ))}
    </ul>
  );
}

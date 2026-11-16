import { ArrowUpRight, CircleDot, Flag, FolderGit2, GitCommitHorizontal, GitPullRequest, Tag } from "lucide-react";
import type { ActivityEvent, ActivityEventType } from "@/types/content";
import { activityTypeLabel } from "@/data/activity";
import { cn } from "@/lib/utils";

const icons: Record<ActivityEventType, typeof Tag> = {
  commit: GitCommitHorizontal,
  "pull-request": GitPullRequest,
  issue: CircleDot,
  repository: FolderGit2,
  release: Tag,
  milestone: Flag,
};

/** Restrained per-type tint — small icon only. */
const tint: Record<ActivityEventType, string> = {
  commit: "text-foreground-secondary",
  "pull-request": "text-accent-secondary",
  issue: "text-spec-generative-soft",
  repository: "text-spec-engineering-soft",
  release: "text-spec-predictive-soft",
  milestone: "text-accent-secondary",
};

const dateFmt = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });

/** Vertical feed of recent events. Linked entries open the source in a new tab. */
export function ActivityTimeline({ events, sample }: { events: ActivityEvent[]; sample: boolean }) {
  return (
    <ol className="relative">
      <span aria-hidden className="absolute bottom-3 left-[0.9375rem] top-3 w-px bg-gradient-to-b from-border via-border to-transparent" />
      {events.map((e) => {
        const Icon = icons[e.type];
        const body = (
          <>
            <span
              aria-hidden
              className={cn("relative z-[1] grid size-[1.875rem] shrink-0 place-items-center rounded-full border border-border bg-background", tint[e.type])}
            >
              <Icon className="size-3.5" />
            </span>
            <div className="min-w-0 flex-1">
              <p className="flex flex-wrap items-baseline gap-x-2 font-mono text-[0.625rem] uppercase tracking-[0.1em] text-foreground-secondary">
                <span className="text-foreground/80">{activityTypeLabel[e.type]}</span>
                <span className="normal-case tracking-normal text-accent-secondary/90">{e.repository}</span>
                <time dateTime={e.date} className="ml-auto">
                  {dateFmt.format(new Date(`${e.date}T00:00:00Z`))}
                </time>
              </p>
              <p className={cn("mt-0.5 truncate text-[0.8125rem]", sample ? "text-foreground/65" : "text-foreground/90")}>{e.description}</p>
            </div>
            {e.href && <ArrowUpRight aria-hidden className="mt-1 size-3.5 shrink-0 text-accent-secondary" />}
          </>
        );
        return (
          <li key={e.id}>
            {e.href ? (
              <a
                href={e.href}
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-start gap-3 rounded-lg py-[clamp(0.375rem,1.1vh,0.625rem)] transition-colors hover:bg-surface/60"
              >
                {body}
              </a>
            ) : (
              <div className="flex items-start gap-3 py-[clamp(0.375rem,1.1vh,0.625rem)]">{body}</div>
            )}
          </li>
        );
      })}
    </ol>
  );
}

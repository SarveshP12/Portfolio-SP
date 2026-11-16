import { CircleDot, FolderGit2, GitCommitHorizontal, GitPullRequest, Star } from "lucide-react";
import type { EngineeringStat, EngineeringStatId } from "@/types/content";
import { cn } from "@/lib/utils";

const icons: Record<EngineeringStatId, typeof Star> = {
  contributions: GitCommitHorizontal,
  repositories: FolderGit2,
  pullRequests: GitPullRequest,
  issues: CircleDot,
  stars: Star,
};

/** Compact stat tiles. Sample values are muted and tagged so they never read as real. */
export function EngineeringStats({ stats, sample }: { stats: EngineeringStat[]; sample: boolean }) {
  return (
    <dl className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 lg:grid-cols-5">
      {stats.map((s) => {
        const Icon = icons[s.id];
        return (
          <div
            key={s.id}
            className={cn(
              "flex items-center gap-3 rounded-xl border bg-surface/60 px-3.5 py-2.5 lg:py-[clamp(0.5rem,1.3vh,0.75rem)]",
              sample ? "border-dashed border-foreground/15" : "border-border",
            )}
          >
            <span aria-hidden className="grid size-8 shrink-0 place-items-center rounded-lg border border-border bg-background/60 text-accent-secondary">
              <Icon className="size-4" />
            </span>
            <div className="min-w-0">
              <dt className="truncate text-[0.6875rem] text-foreground-secondary">
                {s.label} <span className="text-foreground-secondary/60">· {s.caption}</span>
              </dt>
              <dd className="mt-0.5 flex items-baseline gap-1.5">
                <span className={cn("font-mono text-lg font-medium leading-none", sample ? "text-foreground/70" : "text-foreground")}>
                  {s.value === null ? "—" : s.value.toLocaleString("en-GB")}
                </span>
                {sample && <span className="font-mono text-[0.5625rem] uppercase tracking-[0.12em] text-status-pending">sample</span>}
              </dd>
            </div>
          </div>
        );
      })}
    </dl>
  );
}

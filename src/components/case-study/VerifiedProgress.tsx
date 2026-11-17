import { ArrowUpRight, ShieldCheck } from "lucide-react";
import type { FeatureStatus } from "@/types/case-study";
import type { ProgressStatus, PublicProgress } from "@/types/progress";
import { featureStatusMeta } from "@/components/case-study/DetailSections";
import { cn } from "@/lib/utils";

const toMeta: Record<ProgressStatus, FeatureStatus> = {
  completed: "completed",
  in_progress: "in-progress",
  planned: "planned",
  blocked: "blocked",
  unable_to_verify: "unverified",
};

const GROUPS: { status: ProgressStatus; title: string }[] = [
  { status: "completed", title: "Completed capabilities" },
  { status: "in_progress", title: "Currently in development" },
  { status: "blocked", title: "Blocked" },
  { status: "planned", title: "Planned" },
  { status: "unable_to_verify", title: "Not verifiable from code" },
];

const dateFmt = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
const fmt = (iso: string | null) => {
  if (!iso) return null;
  const d = new Date(iso.length === 10 ? `${iso}T00:00:00Z` : iso);
  return Number.isNaN(d.getTime()) ? null : dateFmt.format(d);
};

function StatusPill({ status }: { status: ProgressStatus }) {
  const m = featureStatusMeta[toMeta[status]];
  return (
    <span className={cn("inline-flex shrink-0 items-center gap-1.5 rounded-full border px-2.5 py-1 font-mono text-[0.625rem] uppercase tracking-[0.1em]", m.ring, m.text)}>
      <span aria-hidden className={cn("size-1.5 rounded-full", m.dot)} />
      {m.label}
    </span>
  );
}

/**
 * Human-verified progress. Statuses are suggested from repository evidence and
 * shown here only after an admin reviewed and approved them.
 */
export function VerifiedProgress({ progress }: { progress: PublicProgress }) {
  const { summary, features, milestones } = progress;
  const lastVerified = fmt(summary.last_verified);
  const done = summary.by_status.completed ?? 0;
  const verifiable = summary.total - (summary.by_status.unable_to_verify ?? 0);
  const recentMilestones = [...milestones]
    .sort((a, b) => (b.completed_on ?? b.target_date ?? "").localeCompare(a.completed_on ?? a.target_date ?? ""))
    .slice(0, 6);

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
        {verifiable > 0 && (
          <p className="text-sm text-foreground-secondary">
            <span className="font-mono text-foreground">{done}</span> of <span className="font-mono text-foreground">{verifiable}</span>{" "}
            verifiable features completed
          </p>
        )}
        <p className="inline-flex items-center gap-1.5 text-xs text-foreground-secondary">
          <ShieldCheck aria-hidden className="size-3.5 text-status-active" />
          Reviewed by the author{lastVerified ? ` · last verified ${lastVerified}` : ""}
        </p>
      </div>

      {GROUPS.map(({ status, title }) => {
        const items = features.filter((f) => f.status === status);
        if (!items.length) return null;
        return (
          <section key={status} aria-label={title}>
            <h3 className="font-mono text-eyebrow uppercase text-foreground-secondary">
              {title} <span className="text-foreground">{items.length}</span>
            </h3>
            <ul className="mt-3 divide-y divide-border rounded-2xl border border-border">
              {items.map((f) => (
                <li key={f.title} className="grid gap-2 p-4 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-start sm:gap-6">
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-foreground">{f.title}</p>
                    {(f.description || f.expected_outcome) && (
                      <p className="mt-0.5 text-xs leading-relaxed text-foreground-secondary">{f.description ?? f.expected_outcome}</p>
                    )}
                    {(f.evidence.length > 0 || f.completed_on) && (
                      <p className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[0.6875rem] text-foreground-secondary">
                        {f.completed_on && <span>Completed {fmt(f.completed_on)}</span>}
                        {f.evidence.slice(0, 3).map((e) => (
                          <a
                            key={e.url}
                            href={e.url ?? undefined}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex max-w-[16rem] items-center gap-1 truncate text-accent-secondary hover:underline"
                          >
                            <span className="truncate">{e.title ?? e.kind}</span> <ArrowUpRight aria-hidden className="size-3 shrink-0" />
                          </a>
                        ))}
                      </p>
                    )}
                  </div>
                  <StatusPill status={f.status} />
                </li>
              ))}
            </ul>
          </section>
        );
      })}

      {recentMilestones.length > 0 && (
        <section aria-label="Milestones">
          <h3 className="font-mono text-eyebrow uppercase text-foreground-secondary">Milestones</h3>
          <ol className="mt-3 space-y-2">
            {recentMilestones.map((m) => (
              <li key={m.id} className="flex flex-wrap items-baseline justify-between gap-2 rounded-xl border border-border px-4 py-3">
                <span className="text-sm text-foreground">{m.title}</span>
                <span className="font-mono text-[0.6875rem] text-foreground-secondary">
                  {m.status === "completed" ? `Reached ${fmt(m.completed_on) ?? ""}` : `Target ${fmt(m.target_date) ?? "—"}`} · {m.status.replace("_", " ")}
                </span>
              </li>
            ))}
          </ol>
        </section>
      )}
    </div>
  );
}

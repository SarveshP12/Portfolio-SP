import { ArrowUpRight, ChevronDown } from "lucide-react";
import type { EngineeringDecision, FeatureProgress, FeatureStatus, ImplementationBlock, ImplementationDetails, ImplementationLayer } from "@/types/case-study";
import { cn } from "@/lib/utils";
import { Chip, SubHeading } from "./primitives";

/* ── Technical implementation ── */

const layerLabel: Record<ImplementationLayer, string> = {
  architecture: "System architecture",
  stack: "Technology stack",
  frontend: "Frontend",
  backend: "Backend",
  database: "Database",
  ml: "AI / ML methodology",
  apis: "APIs",
  deployment: "Deployment",
};
const layerOrder = Object.keys(layerLabel) as ImplementationLayer[];

export function ImplementationGrid({ blocks }: { blocks: ImplementationBlock[] }) {
  const sorted = [...blocks].sort((a, b) => layerOrder.indexOf(a.layer) - layerOrder.indexOf(b.layer));
  return (
    <dl className="grid gap-px overflow-hidden rounded-2xl border border-border bg-border md:grid-cols-2">
      {sorted.map((b) => (
        <div key={b.layer} className="bg-background/80 p-5">
          <dt className="font-mono text-[0.625rem] uppercase tracking-[0.14em] text-accent-secondary">{layerLabel[b.layer]}</dt>
          <dd className="mt-2">
            <p className="text-sm leading-relaxed text-foreground/85">{b.summary}</p>
            {b.points && (
              <ul className="mt-2 space-y-1">
                {b.points.map((p) => (
                  <li key={p} className="flex gap-2 text-xs text-foreground-secondary">
                    <span aria-hidden className="mt-1.5 size-1 shrink-0 rounded-full bg-foreground-secondary" />
                    {p}
                  </li>
                ))}
              </ul>
            )}
            {b.tools && (
              <p className="mt-3 flex flex-wrap gap-1.5">
                {b.tools.map((t) => (
                  <Chip key={t}>{t}</Chip>
                ))}
              </p>
            )}
          </dd>
        </div>
      ))}
    </dl>
  );
}

/* ── Implementation explorer ── */

const methodTone: Record<string, string> = {
  GET: "text-spec-predictive-soft",
  POST: "text-accent-secondary",
  PUT: "text-spec-engineering-soft",
  PATCH: "text-spec-engineering-soft",
  DELETE: "text-danger",
};

export function ImplementationExplorer({ details }: { details: ImplementationDetails }) {
  return (
    <div className="grid grid-cols-1 gap-8 lg:grid-cols-2">
      {details.modules && (
        <div className="lg:col-span-2">
          <SubHeading>Modules & files</SubHeading>
          <ul className="mt-4 grid gap-3 md:grid-cols-2">
            {details.modules.map((m) => (
              <li key={m.name} className="rounded-xl border border-border bg-surface/40 p-4">
                <p className="font-mono text-sm text-foreground">{m.name}</p>
                <p className="mt-1 text-xs leading-relaxed text-foreground-secondary">{m.responsibility}</p>
                {m.files && (
                  <ul className="mt-3 space-y-0.5 border-l border-border pl-3">
                    {m.files.map((f) => (
                      <li key={f} className="font-mono text-[0.6875rem] text-foreground/70">
                        {f}
                      </li>
                    ))}
                  </ul>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}
      {details.endpoints && (
        <div className="lg:col-span-2">
          <SubHeading>API endpoints</SubHeading>
          <div className="mt-4 overflow-x-auto rounded-xl border border-border">
            <table className="w-full min-w-[32rem] text-left text-sm">
              <caption className="sr-only">API endpoints</caption>
              <thead className="bg-surface/40 font-mono text-[0.625rem] uppercase tracking-[0.12em] text-foreground-secondary">
                <tr>
                  <th scope="col" className="px-4 py-2.5 font-normal">Method</th>
                  <th scope="col" className="px-4 py-2.5 font-normal">Path</th>
                  <th scope="col" className="px-4 py-2.5 font-normal">Purpose</th>
                </tr>
              </thead>
              <tbody>
                {details.endpoints.map((e) => (
                  <tr key={`${e.method} ${e.path}`} className="border-t border-border/70">
                    <td className={cn("px-4 py-2.5 font-mono text-xs font-medium", methodTone[e.method])}>{e.method}</td>
                    <td className="px-4 py-2.5 font-mono text-xs text-foreground">{e.path}</td>
                    <td className="px-4 py-2.5 text-xs text-foreground-secondary">{e.description}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
      {details.dependencies && (
        <div>
          <SubHeading>Dependencies</SubHeading>
          <dl className="mt-4 space-y-2">
            {details.dependencies.map((d) => (
              <div key={d.name} className="flex gap-3 text-xs">
                <dt className="w-28 shrink-0 font-mono text-foreground">{d.name}</dt>
                <dd className="text-foreground-secondary">{d.purpose}</dd>
              </div>
            ))}
          </dl>
        </div>
      )}
      {details.tests && (
        <div>
          <SubHeading>Tests</SubHeading>
          <dl className="mt-4 space-y-2">
            {details.tests.map((t) => (
              <div key={t.name} className="flex gap-3 text-xs">
                <dt className="shrink-0 font-mono text-foreground">{t.name}</dt>
                <dd className="text-foreground-secondary">{t.scope}</dd>
              </div>
            ))}
          </dl>
        </div>
      )}
    </div>
  );
}

/* ── Progress ── */

export const featureStatusMeta: Record<FeatureStatus, { label: string; dot: string; text: string; ring: string }> = {
  completed: { label: "Completed", dot: "bg-status-active", text: "text-spec-predictive-soft", ring: "border-status-active/40" },
  "in-progress": { label: "In progress", dot: "bg-accent-secondary", text: "text-accent-secondary", ring: "border-accent/40" },
  planned: { label: "Planned", dot: "bg-spec-engineering", text: "text-spec-engineering-soft", ring: "border-spec-engineering/40" },
  blocked: { label: "Blocked", dot: "bg-danger", text: "text-danger", ring: "border-danger/40" },
  unverified: { label: "Unable to verify", dot: "bg-status-idle", text: "text-foreground-secondary", ring: "border-dashed border-foreground/20" },
};

const dateFmt = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });

export function ProgressList({ features }: { features: FeatureProgress[] }) {
  const counts = features.reduce<Partial<Record<FeatureStatus, number>>>((acc, f) => ({ ...acc, [f.status]: (acc[f.status] ?? 0) + 1 }), {});
  return (
    <div>
      <p className="flex flex-wrap gap-x-5 gap-y-1 text-xs text-foreground-secondary">
        {(Object.keys(featureStatusMeta) as FeatureStatus[])
          .filter((s) => counts[s])
          .map((s) => (
            <span key={s} className="inline-flex items-center gap-1.5">
              <span aria-hidden className={cn("size-1.5 rounded-full", featureStatusMeta[s].dot)} />
              {featureStatusMeta[s].label} <span className="font-mono text-foreground">{counts[s]}</span>
            </span>
          ))}
      </p>
      <ul className="mt-5 divide-y divide-border rounded-2xl border border-border">
        {features.map((f) => {
          const m = featureStatusMeta[f.status];
          return (
            <li key={f.name} className="grid gap-2 p-4 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-start sm:gap-6">
              <div>
                <p className="text-sm font-medium text-foreground">{f.name}</p>
                <p className="mt-0.5 text-xs leading-relaxed text-foreground-secondary">{f.description}</p>
                {(f.evidence || f.updatedAt) && (
                  <p className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[0.6875rem] text-foreground-secondary">
                    {f.evidence &&
                      (f.evidence.href ? (
                        <a href={f.evidence.href} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-accent-secondary hover:underline">
                          Evidence: {f.evidence.label} <ArrowUpRight aria-hidden className="size-3" />
                        </a>
                      ) : (
                        <span>Evidence: {f.evidence.label}</span>
                      ))}
                    {f.updatedAt && <span>Updated {dateFmt.format(new Date(`${f.updatedAt}T00:00:00Z`))}</span>}
                  </p>
                )}
              </div>
              <span className={cn("inline-flex items-center gap-1.5 justify-self-start rounded-full border px-2.5 py-1 font-mono text-[0.625rem] uppercase tracking-[0.1em]", m.ring, m.text)}>
                <span aria-hidden className={cn("size-1.5 rounded-full", m.dot)} />
                {m.label}
              </span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

/* ── Decisions ── */

export function DecisionList({ decisions }: { decisions: EngineeringDecision[] }) {
  return (
    <div className="space-y-3">
      {decisions.map((d, i) => (
        <details key={d.title} open={i === 0} className="group rounded-2xl border border-border bg-surface/40 open:border-accent/40">
          <summary className="flex cursor-pointer list-none items-center gap-3 p-5 [&::-webkit-details-marker]:hidden">
            <span aria-hidden className="font-mono text-xs text-accent-secondary">ADR-{String(i + 1).padStart(2, "0")}</span>
            <span className="flex-1 font-display text-base font-medium text-foreground">{d.title}</span>
            <ChevronDown aria-hidden className="size-4 text-foreground-secondary transition-transform group-open:rotate-180" />
          </summary>
          <div className="grid gap-5 border-t border-border p-5 md:grid-cols-2">
            <div>
              <SubHeading>Context</SubHeading>
              <p className="mt-2 text-sm leading-relaxed text-foreground/85">{d.context}</p>
            </div>
            <div>
              <SubHeading>Alternatives considered</SubHeading>
              <ul className="mt-2 space-y-1">
                {d.alternatives.map((a) => (
                  <li key={a} className="text-sm text-foreground-secondary line-through decoration-foreground-secondary/30">
                    {a}
                  </li>
                ))}
              </ul>
            </div>
            <div>
              <SubHeading>Selected approach</SubHeading>
              <p className="mt-2 text-sm font-medium text-foreground">{d.choice}</p>
              <p className="mt-1 text-sm leading-relaxed text-foreground/80">{d.reasoning}</p>
            </div>
            <div>
              <SubHeading>Trade-offs</SubHeading>
              <ul className="mt-2 space-y-1">
                {d.tradeoffs.map((t) => (
                  <li key={t} className="flex gap-2 text-sm text-foreground/80">
                    <span aria-hidden className="text-spec-generative-soft">±</span>
                    {t}
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </details>
      ))}
    </div>
  );
}

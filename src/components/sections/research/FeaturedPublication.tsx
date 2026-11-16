"use client";

import { useId, useState, type ReactNode } from "react";
import { ArrowRight, ArrowUpRight, ChevronDown, FileText } from "lucide-react";
import type { Publication } from "@/types/content";
import { Badge } from "@/components/ui/Badge";
import { ButtonLink, DisabledAction } from "@/components/ui/Button";
import { cn } from "@/lib/utils";

const statusLabel: Record<Publication["status"], string> = {
  published: "Published",
  accepted: "Accepted",
  preprint: "Preprint",
  "in-progress": "In progress",
};

const label = "font-mono text-[0.6875rem] uppercase tracking-[0.14em] text-foreground-secondary";

function Pending() {
  return <span className="text-foreground-secondary/70">To be added</span>;
}

/**
 * Featured, authored publication. On desktop the whole paper — title, authors,
 * full abstract, results, contributions and citation details — fits in one
 * screen: paper text on the left, evidence and citation on the right.
 * On small screens it stacks and the abstract collapses.
 */
export function FeaturedPublication({ pub }: { pub: Publication }) {
  const [expanded, setExpanded] = useState(false);
  const abstractId = useId();
  const headingId = `${pub.id}-title`;

  const publisherLine = [pub.publisher, pub.pages && `pp. ${pub.pages}`].filter(Boolean).join(" · ");

  const meta: { label: string; value: ReactNode; wide?: boolean }[] = [
    { label: "Conference", value: pub.venueFull ?? pub.venue ?? <Pending />, wide: true },
    { label: "Published", value: pub.publishedOn ?? pub.year ?? <Pending /> },
    { label: "Publisher", value: publisherLine || <Pending /> },
    {
      label: "DOI",
      wide: true,
      value: pub.doi ? (
        <a
          href={`https://doi.org/${pub.doi}`}
          target="_blank"
          rel="noopener noreferrer"
          className="break-all font-mono text-[0.8125rem] text-accent-secondary underline-offset-4 hover:underline"
        >
          {pub.doi}
        </a>
      ) : (
        <Pending />
      ),
    },
  ];

  return (
    <article
      aria-labelledby={headingId}
      className="relative overflow-hidden rounded-3xl border border-accent/30 bg-surface/80 shadow-[0_30px_80px_-40px_color-mix(in_srgb,var(--accent)_55%,transparent)]"
    >
      {/* Accent rule marks this as authored work. */}
      <span aria-hidden className="absolute inset-x-0 top-0 h-[3px] bg-gradient-to-r from-accent via-accent-secondary to-transparent" />
      <span aria-hidden className="pointer-events-none absolute -right-32 -top-32 size-80 rounded-full bg-accent/10 blur-3xl" />

      <div className="relative grid lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
        {/* Paper */}
        <div className="flex flex-col p-6 sm:p-8 lg:p-[clamp(1.125rem,2.6vh,2rem)]">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="accent" dotClassName="bg-accent-secondary">Authored · Peer-reviewed</Badge>
            <Badge dotClassName="bg-status-active">{statusLabel[pub.status]}</Badge>
            {pub.venue && <Badge>{pub.venue}</Badge>}
          </div>

          <h3
            id={headingId}
            className="mt-5 font-display text-[clamp(1.375rem,1.1rem+1vw,1.875rem)] font-medium leading-[1.18] tracking-[-0.02em] text-foreground lg:mt-[clamp(0.75rem,2vh,1.25rem)]"
          >
            {pub.title}
          </h3>

          <p className="mt-3 text-sm leading-relaxed text-foreground-secondary">
            <span className="sr-only">Authors: </span>
            {pub.authors.map((name, i) => (
              <span key={name}>
                {name === pub.self ? (
                  <span className="font-medium text-foreground underline decoration-accent decoration-2 underline-offset-4">{name}</span>
                ) : (
                  name
                )}
                {i < pub.authors.length - 1 && ", "}
              </span>
            ))}
          </p>

          {pub.abstract && (
            <div className="mt-5 border-l-2 border-accent/50 pl-4 lg:mt-[clamp(0.75rem,2.2vh,1.5rem)]">
              <p className={cn(label, "text-accent-secondary")}>Abstract</p>
              <p
                id={abstractId}
                className={cn(
                  "mt-2 text-[0.875rem] leading-relaxed text-foreground/85 lg:line-clamp-none lg:text-[clamp(0.78rem,1.6vh,0.875rem)] lg:leading-[1.55]",
                  !expanded && "line-clamp-5",
                )}
              >
                {pub.abstract}
              </p>
              <button
                type="button"
                aria-expanded={expanded}
                aria-controls={abstractId}
                onClick={() => setExpanded((v) => !v)}
                className="mt-2 inline-flex items-center gap-1.5 rounded-md text-sm font-medium text-accent-secondary hover:text-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--focus-ring)] lg:hidden"
              >
                {expanded ? "Show less" : "Read full abstract"}
                <ChevronDown aria-hidden className={cn("size-4 transition-transform", expanded && "rotate-180")} />
              </button>
            </div>
          )}

          {pub.keywords.length > 0 && (
            <ul aria-label="Keywords" className="mt-5 flex flex-wrap gap-1.5 lg:mt-[clamp(0.75rem,2vh,1.25rem)]">
              {pub.keywords.map((k) => (
                <li key={k} className="rounded-md border border-border px-2 py-0.5 text-xs text-foreground-secondary">
                  {k}
                </li>
              ))}
            </ul>
          )}

          <div className="mt-6 flex flex-wrap gap-2 lg:mt-auto lg:pt-[clamp(0.75rem,2vh,1.25rem)]">
            {pub.href ? (
              <ButtonLink href={pub.href} size="sm">
                View on IEEE Xplore <ArrowUpRight aria-hidden className="size-4" />
              </ButtonLink>
            ) : (
              <DisabledAction size="sm" note="Soon">
                Publication link
              </DisabledAction>
            )}
            {pub.pdfUrl ? (
              <ButtonLink href={pub.pdfUrl} variant="secondary" size="sm">
                <FileText aria-hidden className="size-4" /> PDF
              </ButtonLink>
            ) : (
              <DisabledAction size="sm" note="Via IEEE">
                <FileText aria-hidden className="size-4" /> PDF
              </DisabledAction>
            )}
          </div>
        </div>

        {/* Evidence + citation */}
        <div className="flex flex-col gap-6 border-t border-border bg-background/40 p-6 sm:p-8 lg:gap-[clamp(0.75rem,2.2vh,1.5rem)] lg:border-l lg:border-t-0 lg:p-[clamp(1.125rem,2.6vh,2rem)]">
          {pub.results.length > 0 && (
            <div>
              <p className={label}>Reported results · fixed → ML-optimised</p>
              <dl className="mt-2.5 grid grid-cols-2 gap-px overflow-hidden rounded-xl border border-border bg-border">
                {pub.results.map((r) => (
                  <div key={r.metric} className="bg-background/80 px-3.5 py-2.5">
                    <dt className="text-[0.75rem] leading-tight text-foreground-secondary">
                      {r.metric}
                      {r.note && <span className="text-foreground-secondary/60"> · {r.note}</span>}
                    </dt>
                    <dd className="mt-1 flex flex-wrap items-center gap-x-1.5 font-mono">
                      {r.baseline && (
                        <>
                          <span className="text-xs text-foreground-secondary line-through decoration-foreground-secondary/40">{r.baseline}</span>
                          <ArrowRight aria-hidden className="size-3 text-accent-secondary" />
                          <span className="sr-only">to</span>
                        </>
                      )}
                      <span className="text-base font-medium text-foreground">{r.proposed}</span>
                    </dd>
                  </div>
                ))}
              </dl>
            </div>
          )}

          {pub.contributions.length > 0 && (
            <div>
              <p className={label}>Research contribution</p>
              <ol className="mt-2.5 space-y-1.5">
                {pub.contributions.map((c, i) => (
                  <li key={c} className="flex gap-2.5 text-[0.8125rem] leading-snug text-foreground/85">
                    <span aria-hidden className="mt-px font-mono text-[0.6875rem] text-accent-secondary">
                      {String(i + 1).padStart(2, "0")}
                    </span>
                    {c}
                  </li>
                ))}
              </ol>
            </div>
          )}

          <div className="mt-auto border-t border-border pt-4 lg:pt-[clamp(0.75rem,2vh,1.25rem)]">
            <dl className="grid grid-cols-2 gap-x-4 gap-y-2.5">
              {meta.map((m) => (
                <div key={m.label} className={cn(m.wide && "col-span-2")}>
                  <dt className={label}>{m.label}</dt>
                  <dd className="mt-0.5 text-[0.8125rem] leading-snug text-foreground">{m.value}</dd>
                </div>
              ))}
            </dl>
          </div>
        </div>
      </div>
    </article>
  );
}

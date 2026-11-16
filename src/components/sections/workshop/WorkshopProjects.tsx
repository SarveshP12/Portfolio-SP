"use client";

import { ArrowUpRight, ChevronDown } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import Link from "next/link";
import { useId, useState } from "react";
import type { WorkshopProject, WorkshopStatus } from "@/types/content";
import { workshopStatusMeta } from "@/data/workshop";
import { specialisationStyles } from "@/lib/specialisation-styles";
import { cn } from "@/lib/utils";

const ease = [0.22, 1, 0.36, 1] as const;

export function WorkshopStatusChip({ status }: { status: WorkshopStatus | null }) {
  if (!status) {
    return (
      <span className="inline-flex shrink-0 items-center gap-1.5 rounded-full border border-dashed border-foreground/20 px-2 py-0.5 font-mono text-[0.5625rem] uppercase tracking-[0.12em] text-foreground-secondary">
        <span aria-hidden className="size-1.5 rounded-full border border-foreground-secondary/60" />
        Status to confirm
      </span>
    );
  }
  const m = workshopStatusMeta[status];
  return (
    <span className={cn("inline-flex shrink-0 items-center gap-1.5 rounded-full border border-border bg-background/50 px-2 py-0.5 font-mono text-[0.5625rem] uppercase tracking-[0.12em]", m.text)}>
      <span aria-hidden className={cn("size-1.5 rounded-full", m.dot, status === "in-progress" && "animate-pulse")} />
      {m.label}
    </span>
  );
}

/**
 * Expandable project cards — one open at a time, so the column keeps a
 * steady height. The open card shows focus areas, a confirmed next step
 * (if any) and a link to the case study when one exists.
 */
export function WorkshopProjects({ projects }: { projects: WorkshopProject[] }) {
  const uid = useId();
  const [open, setOpen] = useState<string | null>(projects[0]?.id ?? null);

  return (
    <ul className="flex flex-col gap-2.5">
      {projects.map((p, i) => {
        const isOpen = open === p.id;
        const spec = specialisationStyles[p.specialisation];
        const panelId = `${uid}-${p.id}`;
        return (
          <li
            key={p.id}
            className={cn(
              "group relative overflow-hidden rounded-2xl border transition-[border-color,background-color] duration-300",
              isOpen ? "border-accent/40 bg-surface/80" : "border-border bg-surface/40 hover:border-foreground/25 hover:bg-surface/60",
            )}
          >
            {isOpen && (
              <motion.span
                layoutId={`${uid}-rail`}
                aria-hidden
                className="absolute inset-y-0 left-0 w-[3px] bg-gradient-to-b from-accent to-accent-secondary"
                transition={{ type: "spring", stiffness: 380, damping: 34 }}
              />
            )}
            <h3>
              <button
                type="button"
                aria-expanded={isOpen}
                aria-controls={panelId}
                onClick={() => setOpen(isOpen ? null : p.id)}
                className="flex w-full items-start gap-3 px-4 py-3 text-left focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-[var(--focus-ring)] lg:py-[clamp(0.5rem,1.4vh,0.75rem)]"
              >
                <span aria-hidden className="mt-1 font-mono text-[0.6875rem] text-foreground-secondary/60">
                  {String(i + 1).padStart(2, "0")}
                </span>
                <span aria-hidden className={cn("mt-2 size-1.5 shrink-0 rounded-full", spec.dot)} />
                <span className="min-w-0 flex-1">
                  <span className={cn("block font-display text-[0.975rem] font-medium leading-snug", isOpen ? "text-foreground" : "text-foreground/85")}>
                    {p.title}
                  </span>
                  <span className="mt-1 block">
                    <WorkshopStatusChip status={p.status} />
                  </span>
                </span>
                <ChevronDown
                  aria-hidden
                  className={cn("mt-1 size-4 shrink-0 text-foreground-secondary transition-transform duration-300", isOpen && "rotate-180 text-accent-secondary")}
                />
              </button>
            </h3>

            <AnimatePresence initial={false}>
              {isOpen && (
                <motion.div
                  id={panelId}
                  key="panel"
                  initial={{ height: 0, opacity: 0 }}
                  animate={{ height: "auto", opacity: 1 }}
                  exit={{ height: 0, opacity: 0 }}
                  transition={{ duration: 0.4, ease }}
                  className="overflow-hidden"
                >
                  <div className="px-4 pb-3.5 pl-[3.25rem]">
                    <p className="text-sm leading-relaxed text-foreground-secondary">{p.summary}</p>
                    {(p.focus.length > 0 || p.projectSlug) && (
                      <p className="mt-3 flex items-center justify-between gap-3 font-mono text-[0.625rem] uppercase tracking-[0.14em] text-foreground-secondary/80">
                        <span>{p.focus.length > 0 ? "Looking at" : ""}</span>
                        {p.projectSlug && (
                          <Link
                            href={`/projects/${p.projectSlug}`}
                            className="inline-flex items-center gap-1 font-sans text-xs font-medium normal-case tracking-normal text-accent-secondary underline-offset-4 hover:underline"
                          >
                            Project page <ArrowUpRight aria-hidden className="size-3.5" />
                          </Link>
                        )}
                      </p>
                    )}
                    {p.focus.length > 0 && (
                      <ul className="mt-1.5 flex flex-wrap gap-1.5">
                        {p.focus.map((f) => (
                          <li key={f} className="rounded-md border border-border bg-background/40 px-2 py-0.5 text-xs text-foreground/80">
                            {f}
                          </li>
                        ))}
                      </ul>
                    )}
                    {p.nextStep && (
                      <p className="mt-3 text-xs text-foreground/80">
                        <span className="font-mono uppercase tracking-[0.12em] text-accent-secondary">Next · </span>
                        {p.nextStep}
                      </p>
                    )}
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </li>
        );
      })}
    </ul>
  );
}

"use client";

import { AnimatePresence, motion } from "motion/react";
import { useState } from "react";
import type { WorkshopMilestone } from "@/types/content";
import { cn } from "@/lib/utils";

const ease = [0.22, 1, 0.36, 1] as const;
const statusLabel: Record<WorkshopMilestone["status"], string> = { reached: "Reached", next: "Up next", planned: "Planned" };

/**
 * Vertical milestone timeline. Hovering, focusing or clicking a step opens
 * its description; the rail fills up to the last reached milestone.
 */
export function MilestoneTimeline({ milestones }: { milestones: WorkshopMilestone[] }) {
  const firstOpen = Math.max(0, milestones.findIndex((m) => m.status === "next"));
  const [active, setActive] = useState(firstOpen);
  const reachedUpTo = milestones.reduce((acc, m, i) => (m.status === "reached" ? i : acc), -1);

  return (
    <ol className="relative">
      {/* Rail + filled portion */}
      <span aria-hidden className="absolute bottom-4 left-[0.6875rem] top-4 w-px bg-border" />
      {reachedUpTo >= 0 && (
        <motion.span
          aria-hidden
          className="absolute left-[0.6875rem] top-4 w-px origin-top bg-gradient-to-b from-accent to-accent-secondary"
          style={{ height: `calc(${((reachedUpTo + 0.5) / milestones.length) * 100}% - 1rem)` }}
          initial={{ scaleY: 0 }}
          whileInView={{ scaleY: 1 }}
          viewport={{ once: true }}
          transition={{ duration: 1, ease, delay: 0.3 }}
        />
      )}

      {milestones.map((m, i) => {
        const isActive = active === i;
        return (
          <li key={m.id} className="relative">
            <button
              type="button"
              aria-expanded={isActive}
              onMouseEnter={() => setActive(i)}
              onFocus={() => setActive(i)}
              onClick={() => setActive(i)}
              className="flex w-full items-start gap-3.5 rounded-lg py-2 pr-2 text-left focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--focus-ring)] lg:py-[clamp(0.25rem,0.85vh,0.625rem)]"
            >
              <span aria-hidden className="relative z-[1] mt-0.5 grid size-[1.375rem] shrink-0 place-items-center rounded-full bg-background">
                {m.status === "reached" && <span className="size-2.5 rounded-full bg-accent-secondary" />}
                {m.status === "next" && (
                  <>
                    <span className="absolute inset-0 animate-ping rounded-full border border-accent/50 [animation-duration:2.4s]" />
                    <span className="size-2.5 rounded-full border-2 border-accent-secondary" />
                  </>
                )}
                {m.status === "planned" && <span className="size-2.5 rounded-full border border-dashed border-foreground-secondary/70" />}
              </span>
              <span className="min-w-0 flex-1">
                <span className="flex items-center gap-2 font-mono text-[0.625rem] uppercase tracking-[0.12em] text-foreground-secondary">
                  <span className={cn(m.status !== "planned" && "text-accent-secondary")}>{statusLabel[m.status]}</span>
                  <span aria-hidden className="text-foreground/25">·</span>
                  <span>{m.when ?? "Undated"}</span>
                  {!m.verified && <span className="ml-auto text-status-pending">Illustrative</span>}
                </span>
                <span
                  className={cn(
                    "mt-1 block text-sm font-medium leading-snug transition-colors",
                    isActive ? "text-foreground" : "text-foreground/70",
                    !m.verified && "italic",
                  )}
                >
                  {m.title}
                </span>
                <span className="mt-0.5 block truncate text-xs text-foreground-secondary">{m.project}</span>
                <AnimatePresence initial={false}>
                  {isActive && (
                    <motion.span
                      key="d"
                      initial={{ height: 0, opacity: 0 }}
                      animate={{ height: "auto", opacity: 1 }}
                      exit={{ height: 0, opacity: 0 }}
                      transition={{ duration: 0.3, ease }}
                      className="block overflow-hidden"
                    >
                      <span className="mt-2 block border-l border-accent/40 pl-2.5 text-xs leading-relaxed text-foreground/75">{m.description}</span>
                    </motion.span>
                  )}
                </AnimatePresence>
              </span>
            </button>
          </li>
        );
      })}
    </ol>
  );
}

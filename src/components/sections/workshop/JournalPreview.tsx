"use client";

import { ChevronLeft, ChevronRight } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useState } from "react";
import type { JournalEntry } from "@/types/content";
import { cn } from "@/lib/utils";

const ease = [0.22, 1, 0.36, 1] as const;
const dateFmt = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });

/** One journal entry at a time, paged with prev / next. */
export function JournalPreview({ entries }: { entries: JournalEntry[] }) {
  const [[index, dir], setState] = useState<[number, number]>([0, 0]);
  const entry = entries[index];
  if (!entry) return null;

  const go = (step: number) => setState(([i]) => [(i + step + entries.length) % entries.length, step]);
  const navBtn =
    "grid size-7 place-items-center rounded-full border border-border text-foreground-secondary transition-colors hover:border-accent/50 hover:text-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--focus-ring)]";

  return (
    <div>
      <div className="relative min-h-[11.5rem] overflow-hidden">
        <AnimatePresence mode="popLayout" initial={false} custom={dir}>
          <motion.article
            key={entry.id}
            custom={dir}
            initial={{ opacity: 0, x: dir * 24 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: dir * -24 }}
            transition={{ duration: 0.35, ease }}
            aria-live="polite"
          >
            <p className="flex items-center gap-2 font-mono text-[0.625rem] uppercase tracking-[0.12em] text-foreground-secondary">
              {entry.date ? <time dateTime={entry.date}>{dateFmt.format(new Date(`${entry.date}T00:00:00Z`))}</time> : <span>Undated</span>}
              {entry.illustrative && <span className="ml-auto text-status-pending">Illustrative</span>}
            </p>
            <h4 className={cn("mt-2 font-display text-[0.975rem] font-medium leading-snug text-foreground", entry.illustrative && "italic text-foreground/80")}>
              {entry.title}
            </h4>
            <dl className="mt-2.5 space-y-2 text-xs leading-relaxed">
              <div>
                <dt className="font-mono text-[0.5625rem] uppercase tracking-[0.14em] text-accent-secondary">Explored</dt>
                <dd className="mt-0.5 text-foreground/75">{entry.explored}</dd>
              </div>
              <div>
                <dt className="font-mono text-[0.5625rem] uppercase tracking-[0.14em] text-accent-secondary">Learned</dt>
                <dd className="mt-0.5 text-foreground/75">{entry.learned}</dd>
              </div>
            </dl>
            <p className="mt-3 flex flex-wrap gap-1.5 text-[0.6875rem]">
              {entry.project && <span className="rounded-md border border-border px-1.5 py-0.5 text-foreground-secondary">{entry.project}</span>}
              {entry.technology && (
                <span className="rounded-md border border-border px-1.5 py-0.5 font-mono text-foreground-secondary">{entry.technology}</span>
              )}
            </p>
          </motion.article>
        </AnimatePresence>
      </div>

      {entries.length > 1 && (
        <div className="mt-3 flex items-center justify-between">
          <span className="font-mono text-[0.625rem] text-foreground-secondary">
            {String(index + 1).padStart(2, "0")} / {String(entries.length).padStart(2, "0")}
          </span>
          <div className="flex gap-1.5">
            <button type="button" onClick={() => go(-1)} className={navBtn}>
              <ChevronLeft aria-hidden className="size-3.5" />
              <span className="sr-only">Previous entry</span>
            </button>
            <button type="button" onClick={() => go(1)} className={navBtn}>
              <ChevronRight aria-hidden className="size-3.5" />
              <span className="sr-only">Next entry</span>
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

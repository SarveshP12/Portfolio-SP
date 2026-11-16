"use client";

import { Layers, Network, Rows3, type LucideIcon } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useRef, type KeyboardEvent, type ReactNode } from "react";
import { cn } from "@/lib/utils";
import { useGraphSelection, type ExpertiseView } from "./GraphSelection";

const ease = [0.22, 1, 0.36, 1] as const;

const TABS: { id: ExpertiseView; label: string; icon: LucideIcon }[] = [
  { id: "specialisations", label: "Specialisations", icon: Layers },
  { id: "graph", label: "Knowledge graph", icon: Network },
  { id: "index", label: "Full index", icon: Rows3 },
];

/**
 * View switcher for the Expertise section. Rendered in the heading row.
 * Accessible tablist: arrow keys / Home / End move between tabs.
 */
export function ExpertiseTabs({ panelId }: { panelId: string }) {
  const { view, setView } = useGraphSelection();
  const refs = useRef<(HTMLButtonElement | null)[]>([]);

  const onKeyDown = (e: KeyboardEvent, i: number) => {
    const map: Record<string, number> = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: TABS.length - 1 };
    if (!(e.key in map)) return;
    e.preventDefault();
    const next = (map[e.key] + TABS.length) % TABS.length;
    setView(TABS[next].id);
    refs.current[next]?.focus();
  };

  return (
    <div role="tablist" aria-label="Expertise views" className="flex max-w-full gap-1 rounded-full border border-foreground/12 bg-surface/40 p-1 sm:inline-flex">
      {TABS.map((tab, i) => {
        const active = view === tab.id;
        const Icon = tab.icon;
        return (
          <button
            key={tab.id}
            ref={(el) => {
              refs.current[i] = el;
            }}
            role="tab"
            type="button"
            id={`${panelId}-tab-${tab.id}`}
            aria-selected={active}
            aria-controls={panelId}
            tabIndex={active ? 0 : -1}
            onClick={() => setView(tab.id)}
            onKeyDown={(e) => onKeyDown(e, i)}
            className={cn(
              "relative flex flex-1 items-center justify-center gap-2 whitespace-nowrap rounded-full px-2.5 py-1.5 text-[0.8125rem] transition-colors duration-300 sm:flex-none sm:px-4",
              active ? "text-accent-foreground" : "text-foreground/70 hover:text-foreground",
            )}
          >
            {active && (
              <motion.span
                layoutId="expertise-tab"
                aria-hidden
                className="absolute inset-0 rounded-full bg-gradient-to-r from-accent-tint to-accent-secondary"
                transition={{ type: "spring", stiffness: 380, damping: 32 }}
              />
            )}
            <Icon aria-hidden className="relative hidden size-3.5 min-[400px]:block" strokeWidth={1.8} />
            <span className="relative">{tab.label}</span>
          </button>
        );
      })}
    </div>
  );
}

/** The active view's panel. Views swap with a short slide in the direction of travel. */
export function ExpertisePanels({ panelId, views }: { panelId: string; views: Record<ExpertiseView, ReactNode> }) {
  const { view, direction: dir } = useGraphSelection();

  return (
    <div id={panelId} role="tabpanel" aria-labelledby={`${panelId}-tab-${view}`} className="relative lg:min-h-0 lg:flex-1">
      <AnimatePresence mode="wait" initial={false} custom={dir}>
        <motion.div
          key={view}
          custom={dir}
          variants={{
            enter: (d: number) => ({ opacity: 0, x: d * 40 }),
            center: { opacity: 1, x: 0 },
            exit: (d: number) => ({ opacity: 0, x: d * -40 }),
          }}
          initial="enter"
          animate="center"
          exit="exit"
          transition={{ duration: 0.35, ease }}
          className="lg:h-full"
        >
          {views[view]}
        </motion.div>
      </AnimatePresence>
    </div>
  );
}

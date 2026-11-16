"use client";

import {
  CalendarDays,
  Check,
  Clock3,
  FileText,
  GraduationCap,
  ImagePlus,
  Landmark,
  MapPin,
  Trophy,
  type LucideIcon,
} from "lucide-react";
import { AnimatePresence, motion, type Variants } from "motion/react";
import { useId, useRef, useState, type KeyboardEvent } from "react";
import type { EducationEntry, EducationHighlightIcon } from "@/types/content";
import { ParallaxImage } from "@/components/effects/ParallaxImage";
import { cn } from "@/lib/utils";

const highlightIcons: Record<EducationHighlightIcon, LucideIcon> = {
  grade: GraduationCap,
  focus: FileText,
  work: Trophy,
  status: Clock3,
};

const ease = [0.22, 1, 0.36, 1] as const;

/**
 * Vertical card flip (rotateX). `dir` is +1 when moving to a later entry and
 * -1 when moving back, so the card always tips the way you're travelling.
 * Reduced motion → MotionConfig drops the rotation and keeps the fade.
 */
const flip: Variants = {
  enter: (dir: number) => ({ rotateX: dir * -90, opacity: 0 }),
  center: {
    rotateX: 0,
    opacity: 1,
    transition: { rotateX: { duration: 0.55, ease }, opacity: { duration: 0.25 } },
  },
  exit: (dir: number) => ({
    rotateX: dir * 90,
    opacity: 0,
    transition: { rotateX: { duration: 0.3, ease: [0.55, 0, 1, 0.45] }, opacity: { duration: 0.3, delay: 0.05 } },
  }),
};

const flipStyle = { transformPerspective: 1400, backfaceVisibility: "hidden" } as const;

/**
 * University switcher: an accessible tablist (arrow keys / Home / End) over a
 * split panel. Campus photos crossfade; the academic details transition.
 */
export function EducationExplorer({ entries }: { entries: EducationEntry[] }) {
  const [[selected, dir], setState] = useState<[number, number]>([0, 1]);
  const setSelected = (next: number) => {
    if (next !== selected) setState([next, next > selected ? 1 : -1]);
  };
  const tabRefs = useRef<(HTMLButtonElement | null)[]>([]);
  const baseId = useId();
  const entry = entries[selected];

  const focusTab = (i: number) => {
    const next = (i + entries.length) % entries.length;
    setSelected(next);
    tabRefs.current[next]?.focus();
  };

  const onKeyDown = (e: KeyboardEvent<HTMLButtonElement>, i: number) => {
    const keys: Record<string, () => void> = {
      ArrowRight: () => focusTab(i + 1),
      ArrowDown: () => focusTab(i + 1),
      ArrowLeft: () => focusTab(i - 1),
      ArrowUp: () => focusTab(i - 1),
      Home: () => focusTab(0),
      End: () => focusTab(entries.length - 1),
    };
    const action = keys[e.key];
    if (action) {
      e.preventDefault();
      action();
    }
  };

  if (!entry) return null;

  return (
    <div>
      {/* ── University selector ── */}
      <div className="relative mx-auto max-w-3xl">
        <span aria-hidden className="absolute inset-x-0 top-1/2 hidden h-px -translate-y-1/2 bg-gradient-to-r from-transparent via-accent/40 to-transparent sm:block" />
        <div role="tablist" aria-label="Choose a university" className="relative grid gap-3 sm:grid-cols-2 sm:gap-6">
          {entries.map((item, i) => {
            const isSelected = i === selected;
            return (
              <button
                key={item.id}
                ref={(el) => {
                  tabRefs.current[i] = el;
                }}
                role="tab"
                type="button"
                id={`${baseId}-tab-${i}`}
                aria-selected={isSelected}
                aria-controls={`${baseId}-panel`}
                tabIndex={isSelected ? 0 : -1}
                onClick={() => setSelected(i)}
                onKeyDown={(e) => onKeyDown(e, i)}
                className={cn(
                  "group relative flex items-center gap-4 overflow-hidden rounded-2xl border px-5 py-3 text-left lg:py-[clamp(0.375rem,1.2vh,0.875rem)] transition-colors duration-300",
                  isSelected
                    ? "border-accent-secondary/50"
                    : "border-foreground/15 bg-background hover:border-foreground/35",
                )}
              >
                {isSelected && (
                  <motion.span
                    layoutId={`${baseId}-active`}
                    aria-hidden
                    className="absolute inset-0 bg-gradient-to-br from-accent to-[color-mix(in_srgb,var(--accent)_55%,var(--background))] shadow-[0_0_40px_-8px_var(--accent)]"
                    transition={{ duration: 0.5, ease }}
                  />
                )}
                <Landmark
                  aria-hidden
                  strokeWidth={1.5}
                  className={cn(
                    "relative size-7 shrink-0 transition-colors",
                    isSelected ? "text-foreground" : "text-foreground-secondary group-hover:text-foreground",
                  )}
                />
                <span className="relative min-w-0">
                  <span className="block truncate font-display text-base font-semibold text-foreground sm:text-lg">
                    {item.shortName}
                  </span>
                  <span className={cn("block truncate text-sm", isSelected ? "text-foreground/85" : "text-foreground-secondary")}>
                    {item.award} ({item.field})
                  </span>
                </span>
              </button>
            );
          })}
        </div>
      </div>

      {/* ── Split panel ── */}
      <div
        role="tabpanel"
        id={`${baseId}-panel`}
        aria-labelledby={`${baseId}-tab-${selected}`}
        className="mt-6 grid overflow-hidden rounded-[1.75rem] border border-accent/20 bg-surface/30 shadow-[0_0_80px_-40px_var(--accent)] lg:mt-[clamp(0.75rem,2.6vh,2rem)] lg:grid-cols-[minmax(0,0.92fr)_minmax(0,1.08fr)]"
      >
        {/* Campus image — every photo stays mounted so switching is a true crossfade */}
        <figure className="relative flex flex-col lg:min-h-[clamp(16rem,50vh,32rem)]">
          <div className="relative h-56 sm:h-72 lg:absolute lg:inset-0 lg:h-auto">
            {entries.map((item, i) => (
              <motion.div
                key={item.id}
                aria-hidden={i !== selected}
                className="absolute inset-0"
                initial={false}
                animate={{ opacity: i === selected ? 1 : 0, scale: i === selected ? 1 : 1.04 }}
                transition={{ duration: 0.8, ease }}
              >
                {item.image ? (
                  <ParallaxImage
                    image={item.image}
                    sizes="(min-width: 1024px) 45vw, 100vw"
                    className="size-full"
                    strength={8}
                    imagePosition={item.image.focus}
                  />
                ) : (
                  <div className="absolute inset-0 grid place-items-center bg-[radial-gradient(60%_60%_at_50%_40%,color-mix(in_srgb,var(--accent)_22%,transparent),transparent_75%)]">
                    <div aria-hidden className="bg-grid absolute inset-0 opacity-70 [mask-image:radial-gradient(70%_70%_at_50%_40%,#000,transparent)]" />
                    <div className="relative max-w-[16rem] px-6 pb-16 text-center lg:pb-40">
                      <ImagePlus aria-hidden strokeWidth={1.4} className="mx-auto size-8 text-accent-secondary" />
                      <p className="mt-3 text-sm text-foreground">Campus photograph to be added</p>
                      <p className="mt-1 font-mono text-[0.7rem] leading-relaxed text-foreground-secondary">
                        Authentic imagery only
                      </p>
                    </div>
                  </div>
                )}
              </motion.div>
            ))}
            {/* Tint + fade so the photo sits in the palette and the glass card reads */}
            <div aria-hidden className="pointer-events-none absolute inset-0 bg-gradient-to-t from-background via-background/10 to-accent/15" />
          </div>

          {entry.image?.credit && (
            <figcaption className="absolute left-4 top-4 z-10 rounded-full bg-background/60 px-2.5 py-1 font-mono text-[0.65rem] text-foreground/70 backdrop-blur-sm">
              Photo:{" "}
              <a href={entry.image.credit.sourceUrl} target="_blank" rel="noopener noreferrer" className="underline-offset-2 hover:text-foreground hover:underline">
                {entry.image.credit.author}, {entry.image.credit.license}
              </a>
            </figcaption>
          )}

          {/* Glass card over the photo (stacked below it on mobile) */}
          <div className="relative z-10 p-4 lg:absolute lg:inset-x-0 lg:bottom-0 lg:p-5">
            <AnimatePresence mode="wait" initial={false} custom={dir}>
              <motion.div
                key={entry.id}
                custom={dir}
                variants={flip}
                initial="enter"
                animate="center"
                exit="exit"
                style={{ ...flipStyle, transformOrigin: "50% 100%" }}
                className="rounded-2xl border border-foreground/12 bg-background/65 p-4 backdrop-blur-md sm:p-5"
              >
                <p className="font-mono text-[0.7rem] uppercase tracking-[0.18em] text-accent-secondary">{entry.feature.title}</p>
                <ul className="mt-3 grid gap-x-5 gap-y-2 text-sm text-foreground sm:grid-cols-2">
                  {entry.feature.items.map((item) => (
                    <li key={item} className="flex gap-2.5 leading-snug">
                      <span aria-hidden className="mt-[0.45em] size-1.5 shrink-0 rounded-full bg-accent" />
                      {item}
                    </li>
                  ))}
                </ul>
              </motion.div>
            </AnimatePresence>
          </div>
        </figure>

        {/* Academic details */}
        <div className="p-6 sm:p-8 lg:p-[clamp(1rem,2.8vh,2.25rem)] xl:px-10">
          <AnimatePresence mode="wait" initial={false} custom={dir}>
            <motion.div
              key={entry.id}
              custom={dir}
              variants={flip}
              initial="enter"
              animate="center"
              exit="exit"
              style={{ ...flipStyle, transformOrigin: "50% 50%" }}
            >
              <div className="flex flex-wrap items-start justify-between gap-4 sm:flex-nowrap">
                <div className="flex items-start gap-3.5">
                  <span className="grid size-12 shrink-0 place-items-center rounded-xl border border-accent/30 bg-accent/10">
                    <Landmark aria-hidden strokeWidth={1.5} className="size-6 text-accent-secondary" />
                  </span>
                  <div>
                    <p className="font-display text-xl font-semibold leading-tight text-foreground">{entry.institution}</p>
                    {entry.institutionFull && <p className="mt-0.5 text-sm text-foreground/75">{entry.institutionFull}</p>}
                    <p className="mt-1 flex items-center gap-1.5 text-sm text-foreground-secondary">
                      <MapPin aria-hidden className="size-3.5 text-accent-secondary" />
                      {entry.location}
                    </p>
                  </div>
                </div>

                <div className="flex flex-wrap gap-2 sm:shrink-0 sm:flex-col sm:items-end">
                  {entry.period && (
                    <span className="flex items-center gap-1.5 rounded-full border border-foreground/15 px-3 py-1 text-sm text-foreground">
                      <CalendarDays aria-hidden className="size-3.5 text-accent-secondary" />
                      {entry.period}
                    </span>
                  )}
                  {entry.status === "completed" ? (
                    <span className="flex items-center gap-1.5 rounded-full border border-status-active/30 bg-status-active/10 px-3 py-1 text-sm text-status-active">
                      Completed <Check aria-hidden className="size-3.5" />
                    </span>
                  ) : (
                    <span className="flex items-center gap-1.5 rounded-full border border-accent/35 bg-accent/10 px-3 py-1 text-sm text-accent-secondary">
                      <span aria-hidden className="size-1.5 animate-pulse rounded-full bg-accent-secondary" />
                      In progress
                    </span>
                  )}
                </div>
              </div>

              <h3 className="mt-[clamp(0.625rem,2.2vh,1.5rem)] font-display text-[clamp(1.375rem,3.2vh,2.125rem)] font-bold leading-tight tracking-[-0.02em] text-foreground">
                <span className="text-gradient-accent">{entry.award}</span> in {entry.field}
              </h3>
              <p className="mt-2 max-w-2xl text-[0.9375rem] leading-relaxed text-foreground/75 lg:text-[clamp(0.8125rem,1.8vh,0.9375rem)] lg:leading-[1.55]">{entry.summary}</p>

              <dl className="mt-[clamp(0.625rem,2.2vh,1.5rem)] grid grid-cols-1 gap-4 border-y border-foreground/10 py-3 sm:grid-cols-3 lg:py-[clamp(0.375rem,1.3vh,0.75rem)] sm:gap-0 sm:divide-x sm:divide-foreground/10">
                {entry.highlights.map((item) => {
                  const Icon = highlightIcons[item.icon];
                  return (
                    <div key={item.label} className="flex items-center gap-3 sm:px-4 sm:first:pl-0 sm:last:pr-0">
                      <Icon aria-hidden strokeWidth={1.5} className="size-6 shrink-0 text-accent-secondary" />
                      <div className="min-w-0">
                        <dt className="text-xs text-foreground-secondary">{item.label}</dt>
                        <dd className={cn("text-sm font-semibold leading-snug", item.value ? "text-foreground" : "font-normal italic text-foreground-secondary")}>
                          {item.value ?? item.pendingText ?? "To be confirmed"}
                        </dd>
                      </div>
                    </div>
                  );
                })}
              </dl>

              <h4 className="mt-[clamp(0.625rem,2.2vh,1.5rem)] font-semibold text-foreground">{entry.subjects.title}</h4>
              <ul className="mt-2.5 flex flex-wrap gap-2 lg:mt-2">
                {entry.subjects.items.map((item) => (
                  <li
                    key={item}
                    className="rounded-full border border-foreground/15 bg-background/40 px-3.5 py-1.5 text-sm text-foreground/90 lg:py-1 lg:text-[0.8125rem] transition-colors duration-300 hover:border-accent/50 hover:bg-accent/10"
                  >
                    {item}
                  </li>
                ))}
              </ul>
            </motion.div>
          </AnimatePresence>
        </div>
      </div>
    </div>
  );
}

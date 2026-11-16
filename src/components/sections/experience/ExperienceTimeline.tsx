"use client";

import { Briefcase, ChevronDown, MapPin, Users, type LucideIcon } from "lucide-react";
import { AnimatePresence, motion, useInView } from "motion/react";
import Link from "next/link";
import { useCallback, useEffect, useId, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { technologies } from "@/data/technologies";
import type { ExperienceEntry, Technology, TechnologyId } from "@/types/content";
import { cn } from "@/lib/utils";

const registry: Record<TechnologyId, Technology> = technologies;
const ease = [0.22, 1, 0.36, 1] as const;

/**
 * One vertical timeline (e.g. "Professional"). Entries are compact rows that
 * expand accordion-style; one is open at a time. The progress line fills from
 * the top down to the open entry's marker, and re-flows as entries expand.
 */
export function ExperienceTimeline({
  title,
  icon: Icon,
  entries,
  color,
  className,
}: {
  title: string;
  icon: "work" | "leadership";
  entries: ExperienceEntry[];
  /** CSS colour for the line, markers and accents. */
  color: string;
  className?: string;
}) {
  const [open, setOpen] = useState<string | null>(entries[0]?.id ?? null);
  const baseId = useId();
  const listRef = useRef<HTMLOListElement>(null);
  const markerRefs = useRef<Map<string, HTMLSpanElement>>(new Map());
  const inView = useInView(listRef, { once: true, margin: "0px 0px -10% 0px" });
  const [fill, setFill] = useState(0);
  const HeaderIcon: LucideIcon = Icon === "work" ? Briefcase : Users;

  const openIndex = entries.findIndex((e) => e.id === open);

  /** Line fills to the open entry's marker (or the last one when all are closed). */
  const measure = useCallback(() => {
    const list = listRef.current;
    const targetId = open ?? entries.at(-1)?.id;
    const marker = targetId ? markerRefs.current.get(targetId) : null;
    if (!list || !marker) return;
    const l = list.getBoundingClientRect();
    const m = marker.getBoundingClientRect();
    setFill(m.top + m.height / 2 - l.top);
  }, [open, entries]);

  useLayoutEffect(measure, [measure]);
  useEffect(() => {
    const list = listRef.current;
    if (!list) return;
    const ro = new ResizeObserver(measure);
    ro.observe(list);
    return () => ro.disconnect();
  }, [measure]);

  return (
    <section aria-label={title} className={cn("flex min-h-0 flex-col", className)}>
      <header className="flex items-center justify-between border-b border-foreground/12 pb-3">
        <h3 className="flex items-center gap-2.5 font-mono text-[0.72rem] uppercase tracking-[0.18em] text-foreground/70">
          <HeaderIcon aria-hidden className="size-4" style={{ color }} strokeWidth={1.7} />
          {title}
        </h3>
        <span className="font-mono text-xs text-foreground/40">{String(entries.length).padStart(2, "0")}</span>
      </header>

      <div data-native-scroll className="min-h-0 flex-1 overflow-y-auto overscroll-contain pr-1 [scrollbar-width:thin]">
        <ol ref={listRef} className="relative mt-4 pl-8">
          {/* Track + animated progress */}
          <span aria-hidden className="absolute bottom-3 left-[0.6875rem] top-3 w-px bg-foreground/12" />
          <motion.span
            aria-hidden
            className="absolute left-[0.6875rem] top-3 w-px origin-top"
            style={{ background: `linear-gradient(to bottom, color-mix(in srgb, ${color} 30%, transparent), ${color})` }}
            initial={{ height: 0 }}
            animate={{ height: inView ? Math.max(0, fill - 12) : 0 }}
            transition={{ duration: inView ? 0.9 : 0, ease }}
          />

          {entries.map((entry, i) => {
            const isOpen = entry.id === open;
            const passed = openIndex >= 0 && i < openIndex;
            const panelId = `${baseId}-${entry.id}`;
            const title = entry.role ?? entry.area ?? "Role to be confirmed";
            return (
              <motion.li
                key={entry.id}
                initial={{ opacity: 0, x: -14 }}
                animate={inView ? { opacity: 1, x: 0 } : undefined}
                transition={{ duration: 0.5, delay: 0.15 + i * 0.1, ease }}
                className="relative pb-[clamp(0.25rem,1vh,0.625rem)]"
              >
                {/* Marker */}
                <span
                  ref={(el) => {
                    if (el) markerRefs.current.set(entry.id, el);
                    else markerRefs.current.delete(entry.id);
                  }}
                  aria-hidden
                  className="absolute -left-8 top-[1.0625rem] grid size-[1.375rem] place-items-center"
                >
                  {isOpen && (
                    <motion.span
                      className="absolute inset-0 rounded-full"
                      style={{ background: color }}
                      initial={{ scale: 0.6, opacity: 0.5 }}
                      animate={{ scale: 1.9, opacity: 0 }}
                      transition={{ duration: 1.8, repeat: Infinity, ease: "easeOut" }}
                    />
                  )}
                  <span
                    className="relative size-2.5 rounded-full border-2 transition-colors duration-500"
                    style={{
                      borderColor: isOpen || passed ? color : "color-mix(in srgb, var(--foreground) 30%, transparent)",
                      background: isOpen ? color : "var(--background)",
                    }}
                  />
                </span>

                <div
                  className={cn(
                    "rounded-2xl border transition-colors duration-300",
                    isOpen ? "border-foreground/12 bg-surface/55" : "border-transparent hover:bg-foreground/[0.03]",
                  )}
                >
                  <button
                    type="button"
                    aria-expanded={isOpen}
                    aria-controls={panelId}
                    onClick={() => setOpen(isOpen ? null : entry.id)}
                    className="group flex w-full items-start gap-4 px-4 py-[clamp(0.5rem,1.5vh,0.875rem)] text-left"
                  >
                    <span className="min-w-0 flex-1">
                      <span
                        className={cn(
                          "block font-display font-semibold leading-snug tracking-[-0.01em] transition-colors text-[clamp(0.98rem,2.2vh,1.15rem)]",
                          isOpen ? "text-foreground" : "text-foreground/80 group-hover:text-foreground",
                        )}
                      >
                        {title}
                      </span>
                      <span className="mt-0.5 block text-sm leading-snug text-foreground/60">
                        {entry.organisation}
                        {entry.organisationDetail && <span className="text-foreground/40"> · {entry.organisationDetail}</span>}
                      </span>
                    </span>
                    <span className="flex shrink-0 items-center gap-3 pt-0.5">
                      <span className={cn("hidden font-mono text-xs sm:block", entry.period ? "text-foreground/55" : "italic text-foreground/35")}>
                        {entry.period ?? "Dates TBC"}
                      </span>
                      <motion.span animate={{ rotate: isOpen ? 180 : 0 }} transition={{ duration: 0.3, ease }} className="text-foreground/50">
                        <ChevronDown aria-hidden className="size-4" />
                      </motion.span>
                    </span>
                  </button>

                  <AnimatePresence initial={false}>
                    {isOpen && (
                      <motion.div
                        id={panelId}
                        key="panel"
                        initial={{ height: 0, opacity: 0 }}
                        animate={{ height: "auto", opacity: 1 }}
                        exit={{ height: 0, opacity: 0 }}
                        transition={{ duration: 0.4, ease }}
                        onAnimationComplete={measure}
                        className="overflow-hidden"
                      >
                        <EntryDetails entry={entry} color={color} />
                      </motion.div>
                    )}
                  </AnimatePresence>
                </div>
              </motion.li>
            );
          })}
        </ol>
      </div>
    </section>
  );
}

function EntryDetails({ entry, color }: { entry: ExperienceEntry; color: string }) {
  const chip = "rounded-md border px-2 py-0.5 font-mono text-[0.7rem]";
  return (
    <div className="space-y-[clamp(0.5rem,1.4vh,0.875rem)] px-4 pb-[clamp(0.625rem,1.8vh,1rem)] text-sm">
      {/* Meta */}
      <p className="flex flex-wrap items-center gap-x-4 gap-y-1 text-foreground/55">
        <span className="sm:hidden">{entry.period ?? <em>Dates to be confirmed</em>}</span>
        <span className="inline-flex items-center gap-1.5">
          <MapPin aria-hidden className="size-3.5" style={{ color }} />
          {entry.location ?? <em className="text-foreground/40">Location to be confirmed</em>}
        </span>
        {entry.client && (
          <span>
            Client: <span className="text-foreground/85">{entry.client}</span>
          </span>
        )}
        {!entry.role && <em className="text-foreground/40">Exact role title to be confirmed</em>}
      </p>

      {entry.summary && <p className="leading-relaxed text-foreground/75">{entry.summary}</p>}

      {entry.projects.length > 0 && (
        <Row label="Projects">
          {entry.projects.map((p) =>
            p.slug ? (
              <Link key={p.label} href={`/projects/${p.slug}`} className={cn(chip, "text-foreground/90 transition-colors hover:text-foreground")} style={{ borderColor: `color-mix(in srgb, ${color} 45%, transparent)` }}>
                {p.label} ↗
              </Link>
            ) : (
              <span key={p.label} className={cn(chip, "border-foreground/15 text-foreground/80")}>
                {p.label}
              </span>
            ),
          )}
        </Row>
      )}

      <Row label="Responsibilities">
        {entry.responsibilities.length > 0 ? (
          <ul className="w-full space-y-1.5">
            {entry.responsibilities.map((r) => (
              <li key={r} className="flex gap-2.5 leading-snug text-foreground/80">
                <span aria-hidden className="mt-[0.45em] size-1 shrink-0 rounded-full" style={{ background: color }} />
                {r}
              </li>
            ))}
          </ul>
        ) : (
          <span className="rounded-full border border-dashed border-foreground/20 px-2.5 py-0.5 text-xs italic text-foreground/45">To be added</span>
        )}
      </Row>

      {entry.focus.length > 0 && (
        <Row label="Focus">
          {entry.focus.map((f) => (
            <span key={f} className={cn(chip, "border-dashed border-foreground/18 text-foreground/70")}>
              {f}
            </span>
          ))}
        </Row>
      )}

      {entry.technologies.length > 0 && (
        <Row label="Stack">
          {entry.technologies.map((t) => (
            <span key={t} className={cn(chip, "text-foreground/90")} style={{ borderColor: `color-mix(in srgb, ${color} 40%, transparent)` }}>
              {registry[t].label}
            </span>
          ))}
        </Row>
      )}

      {entry.skills.length > 0 && (
        <Row label="Skills">
          {entry.skills.map((s) => (
            <span key={s} className={cn(chip, "border-foreground/15 text-foreground/80")}>
              {s}
            </span>
          ))}
        </Row>
      )}
    </div>
  );
}

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-1.5 sm:flex-row sm:items-start sm:gap-4">
      <span className="w-[8.5rem] shrink-0 pt-0.5 font-mono text-[0.65rem] uppercase tracking-[0.12em] text-foreground/40">{label}</span>
      <div className="flex min-w-0 flex-1 flex-wrap gap-1.5">{children}</div>
    </div>
  );
}

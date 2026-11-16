"use client";

import { Plus } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useId, useState } from "react";
import { specialisations } from "@/data/specialisations";
import { technologies, technologyKindLabel } from "@/data/technologies";
import { formatIndex } from "@/lib/utils";
import type { SpecialisationId, TechCategory, Technology, TechnologyId } from "@/types/content";

const registry: Record<TechnologyId, Technology> = technologies;
const ease = [0.22, 1, 0.36, 1] as const;

/** Which specialisations reference each technology — shown as colour dots. */
const usedBy = new Map<TechnologyId, SpecialisationId[]>();
for (const spec of specialisations) {
  for (const t of spec.technologies) usedBy.set(t, [...(usedBy.get(t) ?? []), spec.id]);
}

/**
 * Category index: numbered rows in two columns that expand to show their
 * technologies. One category is open at a time so the index fits one screen;
 * the collapsed rows preview their contents.
 */
export function TechCategories({ categories }: { categories: TechCategory[] }) {
  const [open, setOpen] = useState<string | null>(categories[0]?.id ?? null);
  const baseId = useId();
  const toggle = (id: string) => setOpen((prev) => (prev === id ? null : id));

  const half = Math.ceil(categories.length / 2);
  const columns = [categories.slice(0, half), categories.slice(half)];

  return (
    <div className="grid lg:grid-cols-2 lg:gap-x-10">
      {columns.map((col, c) => (
        <ul key={c} className={c === 0 ? "border-t border-foreground/12" : "border-foreground/12 lg:border-t"}>
          {col.map((cat, k) => {
        const i = c * half + k;
        const isOpen = open === cat.id;
        const panelId = `${baseId}-${cat.id}`;
        const preview = cat.technologies.map((t) => registry[t].label).join(" · ");

        return (
          <motion.li
            key={cat.id}
            initial={{ opacity: 0, y: 12 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, margin: "0px 0px -8% 0px" }}
            transition={{ duration: 0.5, delay: i * 0.05, ease }}
            className="border-b border-foreground/12"
          >
            <h4>
              <button
                type="button"
                aria-expanded={isOpen}
                aria-controls={panelId}
                onClick={() => toggle(cat.id)}
                className="group grid w-full grid-cols-[2.25rem_1fr_auto] items-center gap-x-4 py-[clamp(0.75rem,1.9vh,1.125rem)] text-left sm:grid-cols-[2.5rem_auto_1fr_auto] sm:gap-x-5"
              >
                <span className="font-mono text-xs text-accent-secondary">{formatIndex(i + 1)}</span>
                <span className="font-display text-lg font-medium text-foreground transition-colors group-hover:text-accent-secondary">
                  {cat.title}
                </span>
                <span className="hidden truncate font-mono text-xs text-foreground/45 sm:block">
                  {preview || cat.pendingNote}
                </span>
                <span className="flex items-center gap-3">
                  <span className="font-mono text-xs tabular-nums text-foreground/50">
                    {String(cat.technologies.length).padStart(2, "0")}
                  </span>
                  <motion.span
                    aria-hidden
                    animate={{ rotate: isOpen ? 45 : 0 }}
                    transition={{ duration: 0.3, ease }}
                    className="grid size-7 place-items-center rounded-full border border-foreground/15 text-foreground/70 transition-colors group-hover:border-accent/60 group-hover:text-foreground"
                  >
                    <Plus className="size-4" />
                  </motion.span>
                </span>
              </button>
            </h4>

            <AnimatePresence initial={false}>
              {isOpen && (
                <motion.div
                  id={panelId}
                  key="panel"
                  initial={{ height: 0, opacity: 0 }}
                  animate={{ height: "auto", opacity: 1 }}
                  exit={{ height: 0, opacity: 0 }}
                  transition={{ duration: 0.45, ease }}
                  className="overflow-hidden"
                >
                  <div className="pb-5 pl-[3.25rem] sm:pl-[3.75rem]">
                    <p className="max-w-xl text-sm text-foreground/65">{cat.description}</p>
                    {cat.technologies.length > 0 && (
                      <ul className="mt-3 grid gap-2 sm:grid-cols-2">
                        {cat.technologies.map((id, j) => {
                          const tech = registry[id];
                          const specs = usedBy.get(id) ?? [];
                          return (
                            <motion.li
                              key={id}
                              initial={{ opacity: 0, x: -10 }}
                              animate={{ opacity: 1, x: 0 }}
                              transition={{ delay: 0.08 + j * 0.05, duration: 0.35 }}
                              className="flex items-center justify-between gap-3 rounded-xl border border-foreground/10 bg-surface/40 px-3.5 py-2"
                            >
                              <span className="text-sm text-foreground">{tech.label}</span>
                              <span className="flex items-center gap-2">
                                <span className="font-mono text-[0.65rem] uppercase tracking-[0.14em] text-foreground/45">
                                  {technologyKindLabel[tech.kind]}
                                </span>
                                {specs.map((s) => (
                                  <span
                                    key={s}
                                    title={specialisations.find((x) => x.id === s)?.shortTitle}
                                    className="size-1.5 rounded-full"
                                    style={{ background: `var(--specialisation-${s})` }}
                                  />
                                ))}
                              </span>
                            </motion.li>
                          );
                        })}
                      </ul>
                    )}
                    {cat.pendingNote && (
                      <p className="mt-3 inline-flex rounded-full border border-dashed border-foreground/20 px-3 py-1 font-mono text-[0.7rem] text-foreground/55">
                        {cat.pendingNote}
                      </p>
                    )}
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </motion.li>
        );
          })}
        </ul>
      ))}
    </div>
  );
}

"use client";

import { Search, X } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useDeferredValue, useMemo, useState } from "react";
import { specialisationById } from "@/data/specialisations";
import { technologies } from "@/data/technologies";
import type { Project, SpecialisationId, Technology, TechnologyId } from "@/types/content";
import { cn } from "@/lib/utils";
import { ProjectCard } from "./ProjectCard";
import { showcaseSlots } from "@/lib/project-layout";

const registry: Record<TechnologyId, Technology> = technologies;
const ease = [0.22, 1, 0.36, 1] as const;

/** Everything a search can match: title, category, description, concepts, technologies. */
function haystack(p: Project) {
  return [p.title, p.category, p.description, ...p.concepts, ...p.technologies.map((t) => registry[t].label)]
    .join(" ")
    .toLowerCase();
}

/**
 * /projects browser: search + category filters over the full list, with the
 * featured projects shown as an editorial strip while nothing is filtered.
 */
export function ProjectExplorer({ projects }: { projects: Project[] }) {
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<SpecialisationId | "all">("all");
  const deferredQuery = useDeferredValue(query);

  // Filters come from the data: only specialisations that have projects.
  const filters = useMemo(() => {
    const counts = new Map<SpecialisationId, number>();
    for (const p of projects) counts.set(p.specialisation, (counts.get(p.specialisation) ?? 0) + 1);
    return [...counts].map(([id, count]) => ({ id, label: specialisationById[id].shortTitle, count }));
  }, [projects]);

  const index = useMemo(() => new Map(projects.map((p) => [p.slug, haystack(p)])), [projects]);
  const terms = deferredQuery.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const results = projects.filter(
    (p) => (filter === "all" || p.specialisation === filter) && terms.every((t) => index.get(p.slug)!.includes(t)),
  );

  const browsing = filter === "all" && terms.length === 0;
  const featured = projects.filter((p) => p.featured);
  const featuredSlots = showcaseSlots(featured.length);
  const reset = () => {
    setQuery("");
    setFilter("all");
  };

  return (
    <div>
      {/* ── Featured strip (only while browsing everything) ── */}
      <AnimatePresence initial={false}>
        {browsing && featured.length > 0 && (
          <motion.section
            key="featured"
            aria-labelledby="featured-heading"
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
            transition={{ duration: 0.45, ease }}
            className="overflow-hidden"
          >
            <h2 id="featured-heading" className="font-mono text-eyebrow uppercase text-foreground-secondary">
              Featured
            </h2>
            <ul className="mt-6 grid gap-4 md:grid-cols-2 lg:grid-cols-12 lg:gap-5">
              {featured.map((p, i) => (
                <motion.li
                  key={p.slug}
                  initial={{ opacity: 0, y: 20 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: i * 0.08, duration: 0.5, ease }}
                  className={cn(featuredSlots[i].variant === "spotlight" && "md:col-span-2", featuredSlots[i].span)}
                >
                  <ProjectCard project={p} index={projects.indexOf(p) + 1} variant={featuredSlots[i].variant} />
                </motion.li>
              ))}
            </ul>
          </motion.section>
        )}
      </AnimatePresence>

      {/* ── Browser ── */}
      <section aria-labelledby="all-heading" className={cn(browsing && featured.length > 0 && "mt-20")}>
        <div className="flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
          <h2 id="all-heading" className="font-mono text-eyebrow uppercase text-foreground-secondary">
            All projects <span className="text-foreground/40">· {results.length}</span>
          </h2>

          <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
            <div role="group" aria-label="Filter by category" className="flex flex-wrap gap-2">
              {[{ id: "all" as const, label: "All", count: projects.length }, ...filters].map((f) => {
                const active = filter === f.id;
                const color = f.id === "all" ? "var(--accent)" : `var(--specialisation-${f.id})`;
                return (
                  <button
                    key={f.id}
                    type="button"
                    aria-pressed={active}
                    onClick={() => setFilter(f.id)}
                    className={cn(
                      "relative flex items-center gap-2 rounded-full border px-3.5 py-1.5 text-sm transition-colors duration-300",
                      active ? "text-foreground" : "border-foreground/15 text-foreground/70 hover:border-foreground/35 hover:text-foreground",
                    )}
                    style={active ? { borderColor: color } : undefined}
                  >
                    {active && (
                      <motion.span
                        layoutId="project-filter"
                        aria-hidden
                        className="absolute inset-0 rounded-full"
                        style={{ background: `color-mix(in srgb, ${color} 14%, transparent)` }}
                        transition={{ type: "spring", stiffness: 380, damping: 32 }}
                      />
                    )}
                    <span aria-hidden className="relative size-1.5 rounded-full" style={{ background: color }} />
                    <span className="relative">{f.label}</span>
                    <span className="relative font-mono text-xs text-foreground/45">{f.count}</span>
                  </button>
                );
              })}
            </div>

            <label className="relative flex items-center">
              <span className="sr-only">Search projects</span>
              <Search aria-hidden className="pointer-events-none absolute left-3.5 size-4 text-foreground/45" />
              <input
                type="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search projects, tools, ideas…"
                className="h-10 w-full rounded-full border border-foreground/15 bg-surface/40 pl-10 pr-9 text-sm text-foreground placeholder:text-foreground/40 transition-colors focus:border-accent/60 focus:outline-none sm:w-72 [&::-webkit-search-cancel-button]:hidden"
              />
              {query && (
                <button type="button" onClick={() => setQuery("")} className="absolute right-2.5 grid size-6 place-items-center rounded-full text-foreground/55 hover:text-foreground">
                  <X aria-hidden className="size-3.5" />
                  <span className="sr-only">Clear search</span>
                </button>
              )}
            </label>
          </div>
        </div>

        <p aria-live="polite" className="sr-only">
          {results.length} {results.length === 1 ? "project" : "projects"} shown
        </p>

        {results.length > 0 ? (
          <motion.ul layout className="mt-8 grid gap-4 md:grid-cols-2 lg:grid-cols-3 lg:gap-5">
            <AnimatePresence mode="popLayout" initial={false}>
              {results.map((p) => (
                <motion.li
                  key={p.slug}
                  layout
                  initial={{ opacity: 0, scale: 0.96 }}
                  animate={{ opacity: 1, scale: 1 }}
                  exit={{ opacity: 0, scale: 0.96 }}
                  transition={{ duration: 0.35, ease }}
                >
                  <ProjectCard project={p} index={projects.indexOf(p) + 1} variant="standard" headingLevel="h3" />
                </motion.li>
              ))}
            </AnimatePresence>
          </motion.ul>
        ) : (
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            className="mt-8 flex flex-col items-center rounded-[1.5rem] border border-dashed border-foreground/20 px-6 py-16 text-center"
          >
            <Search aria-hidden className="size-6 text-foreground/40" />
            <p className="mt-4 font-display text-xl text-foreground">No projects match that.</p>
            <p className="mt-2 max-w-sm text-sm text-foreground/60">
              {terms.length > 0 ? (
                <>
                  Nothing found for “{deferredQuery.trim()}”
                  {filter !== "all" && <> in {specialisationById[filter].shortTitle}</>}. Try a broader term, or a tool like “Qdrant”.
                </>
              ) : (
                <>There are no projects in this category yet.</>
              )}
            </p>
            <button
              type="button"
              onClick={reset}
              className="mt-6 rounded-full border border-foreground/20 px-4 py-2 text-sm text-foreground/85 transition-colors hover:border-accent/60 hover:text-foreground"
            >
              Clear search and filters
            </button>
          </motion.div>
        )}
      </section>
    </div>
  );
}

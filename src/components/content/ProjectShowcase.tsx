"use client";

import { ArrowRight, ArrowUpRight, Award } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useState } from "react";
import { projectStatusLabel } from "@/data/projects";
import { usePrefersReducedMotion } from "@/hooks/useMediaQuery";
import type { Project } from "@/types/content";
import { projectTags } from "@/lib/project-tags";
import { cn, formatIndex } from "@/lib/utils";
import { GitHubIcon } from "@/components/ui/BrandIcons";
import { ProjectLink, projectDestination } from "./ProjectLink";
import { ProjectVisual } from "./ProjectVisual";

const ease = [0.22, 1, 0.36, 1] as const;
const CYCLE_MS = 7000;

/**
 * Desktop project showcase that fits one screen: an index of every project
 * beside a large "stage" for the active one.
 *
 * - Hover or focus a row to bring it on stage; click it to open the case study.
 * - While idle the stage cycles through projects (a progress line shows the
 *   timing). Any interaction pauses it; reduced motion disables it.
 */
export function ProjectShowcase({ projects }: { projects: Project[] }) {
  const [active, setActive] = useState(0);
  const [paused, setPaused] = useState(false);
  const reduce = usePrefersReducedMotion();
  const cycling = !paused && !reduce && projects.length > 1;

  useEffect(() => {
    if (!cycling) return;
    const id = window.setTimeout(() => setActive((i) => (i + 1) % projects.length), CYCLE_MS);
    return () => window.clearTimeout(id);
  }, [cycling, active, projects.length]);

  const project = projects[active];
  if (!project) return null;

  return (
    <div
      className="grid h-full min-h-0 grid-cols-[minmax(0,5fr)_minmax(0,7fr)] gap-[clamp(1rem,2vw,2rem)]"
      onPointerEnter={() => setPaused(true)}
      onPointerLeave={() => setPaused(false)}
      onFocusCapture={() => setPaused(true)}
      onBlurCapture={() => setPaused(false)}
    >
      {/* ── Index ── */}
      <ol className="flex min-h-0 flex-col border-t border-foreground/12">
        {projects.map((p, i) => {
          const isActive = i === active;
          const color = `var(--specialisation-${p.specialisation})`;
          return (
            <li key={p.slug} className="relative min-h-0 flex-1 border-b border-foreground/12">
              <ProjectLink
                project={p}
                onPointerEnter={() => setActive(i)}
                onFocus={() => setActive(i)}
                aria-current={isActive ? "true" : undefined}
                className="group flex h-full items-center gap-[clamp(0.75rem,1.4vw,1.25rem)] py-1 pr-2 outline-none focus-visible:bg-foreground/[0.03]"
              >
                <span className="w-7 shrink-0 font-mono text-xs transition-colors" style={{ color: isActive ? color : undefined }}>
                  <span className={cn(!isActive && "text-foreground/35")}>{formatIndex(i + 1)}</span>
                </span>
                <span className="min-w-0 flex-1">
                  <span
                    className={cn(
                      "block truncate font-display font-semibold tracking-[-0.01em] transition-colors duration-300 text-[clamp(1rem,2.5vh,1.375rem)]",
                      isActive ? "text-foreground" : "text-foreground/55 group-hover:text-foreground/85",
                    )}
                  >
                    {p.title}
                  </span>
                  <span
                    className={cn(
                      "mt-0.5 block truncate font-mono uppercase tracking-[0.14em] transition-colors duration-300 text-[clamp(0.6rem,1.35vh,0.68rem)]",
                      isActive ? "text-foreground/60" : "text-foreground/30",
                    )}
                  >
                    {p.category}
                  </span>
                </span>
                <ArrowUpRight
                  aria-hidden
                  className={cn(
                    "size-4 shrink-0 transition-all duration-300",
                    isActive ? "translate-x-0 opacity-100" : "-translate-x-2 opacity-0 group-hover:translate-x-0 group-hover:opacity-60",
                  )}
                  style={{ color }}
                />
              </ProjectLink>

              {/* Active marker + cycle progress */}
              {isActive && (
                <>
                  <motion.span
                    layoutId="showcase-active"
                    aria-hidden
                    className="pointer-events-none absolute inset-y-0 -left-4 w-[3px] rounded-full"
                    style={{ background: color }}
                    transition={{ type: "spring", stiffness: 420, damping: 36 }}
                  />
                  <motion.span
                    key={`${p.slug}-${cycling}`}
                    aria-hidden
                    className="pointer-events-none absolute -bottom-px left-0 h-px origin-left"
                    style={{ background: color, width: "100%" }}
                    initial={{ scaleX: 0 }}
                    animate={{ scaleX: cycling ? 1 : 0 }}
                    transition={{ duration: cycling ? CYCLE_MS / 1000 : 0.2, ease: "linear" }}
                  />
                </>
              )}
            </li>
          );
        })}
      </ol>

      {/* ── Stage ── */}
      <div
        className="relative min-h-0 overflow-hidden rounded-[1.5rem] border bg-surface/55 backdrop-blur-[2px] transition-[border-color,box-shadow] duration-500"
        style={{
          borderColor: `color-mix(in srgb, var(--specialisation-${project.specialisation}) 35%, var(--border))`,
          boxShadow: `0 0 70px -36px var(--specialisation-${project.specialisation})`,
        }}
      >
        <AnimatePresence mode="popLayout" initial={false}>
          <motion.article
            key={project.slug}
            initial={{ opacity: 0, y: 24 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -16 }}
            transition={{ duration: 0.45, ease }}
            className="group absolute inset-0 flex flex-col"
          >
            <ProjectLink project={project} tabIndex={-1} aria-hidden className="relative block min-h-0 flex-1">
              <ProjectVisual project={project} sizes="(min-width: 1024px) 55vw, 100vw" className="absolute inset-0 border-b border-border" />
            </ProjectLink>

            <div className="shrink-0 p-[clamp(1rem,2.6vh,1.75rem)]">
              <p className="flex items-center gap-2 font-mono text-[0.68rem] uppercase tracking-[0.16em] text-foreground/60">
                <span aria-hidden className="size-1.5 rounded-full" style={{ background: `var(--specialisation-${project.specialisation})` }} />
                {project.category}
              </p>
              <h3 className="mt-[clamp(0.25rem,1vh,0.5rem)] font-display font-semibold leading-tight tracking-[-0.02em] text-foreground text-[clamp(1.375rem,3.6vh,2.125rem)]">
                {project.title}
              </h3>
              <p className="mt-[clamp(0.25rem,1vh,0.5rem)] line-clamp-3 max-w-[60ch] leading-relaxed text-foreground/75 text-[clamp(0.8125rem,1.85vh,1rem)]">
                {project.description}
              </p>

              <StageTags project={project} />

              <div className="mt-[clamp(0.625rem,2vh,1.25rem)] flex items-center justify-between gap-4">
                <ProjectLink
                  project={project}
                  className="group/cta inline-flex items-center gap-2 rounded-full bg-foreground/[0.06] px-4 py-2 text-sm font-medium text-foreground transition-colors hover:bg-foreground/10"
                >
                  {projectDestination(project).label}
                  <ArrowRight aria-hidden className="size-4 transition-transform duration-300 group-hover/cta:translate-x-1" />
                </ProjectLink>
                {project.githubUrl && project.externalUrl !== project.githubUrl && (
                  <a
                    href={project.githubUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="grid size-9 place-items-center rounded-full border border-foreground/15 text-foreground/70 transition-colors hover:border-foreground/40 hover:text-foreground"
                  >
                    <GitHubIcon aria-hidden className="size-4" />
                    <span className="sr-only">{project.title} on GitHub</span>
                  </a>
                )}
              </div>
            </div>
          </motion.article>
        </AnimatePresence>
      </div>
    </div>
  );
}

/** Verified badges, then technologies (solid) and key concepts (dashed). */
function StageTags({ project }: { project: Project }) {
  const color = `var(--specialisation-${project.specialisation})`;
  const tags = projectTags(project, 6);

  return (
    <ul className="mt-[clamp(0.5rem,1.6vh,1rem)] flex max-h-[3.75rem] flex-wrap gap-1.5 overflow-hidden">
      {project.recognition && (
        <li className="inline-flex items-center gap-1.5 rounded-full border border-accent/40 bg-accent/10 px-2.5 py-1 text-xs text-accent-secondary">
          <Award aria-hidden className="size-3.5" />
          {project.recognition.label}
        </li>
      )}
      {project.status && (
        <li className="rounded-full border border-foreground/15 px-2.5 py-1 font-mono text-[0.68rem] uppercase tracking-[0.12em] text-foreground/70">
          {projectStatusLabel[project.status]}
        </li>
      )}
      {tags.map((t) => (
        <li
          key={t.label}
          className={cn(
            "rounded-md border px-2 py-1 font-mono text-[0.7rem]",
            t.tech ? "text-foreground/90" : "border-dashed border-foreground/15 text-foreground/55",
          )}
          style={t.tech ? { borderColor: `color-mix(in srgb, ${color} 40%, transparent)` } : undefined}
        >
          {t.label}
        </li>
      ))}
    </ul>
  );
}

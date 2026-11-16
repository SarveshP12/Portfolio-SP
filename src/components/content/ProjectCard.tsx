import { ArrowUpRight, Award } from "lucide-react";
import { projectStatusLabel } from "@/data/projects";
import type { Project } from "@/types/content";
import { projectTags } from "@/lib/project-tags";
import { cn, formatIndex } from "@/lib/utils";
import { GitHubIcon } from "@/components/ui/BrandIcons";
import { ProjectLink, projectDestination } from "./ProjectLink";
import { ProjectVisual } from "./ProjectVisual";

export type ProjectCardVariant = "spotlight" | "standard" | "compact";

/**
 * Editorial project card. The whole card links to the case study; the
 * GitHub link (when set) sits above that link layer.
 *
 * - spotlight: wide, artwork beside the story, all key concepts
 * - standard:  artwork on top, a few tags
 * - compact:   short artwork band, minimal copy
 */
export function ProjectCard({
  project,
  index,
  variant = "standard",
  headingLevel = "h3",
  className,
}: {
  project: Project;
  index: number;
  variant?: ProjectCardVariant;
  headingLevel?: "h2" | "h3";
  className?: string;
}) {
  const Heading = headingLevel;
  const color = `var(--specialisation-${project.specialisation})`;
  const spotlight = variant === "spotlight";
  const compact = variant === "compact";

  const tags = projectTags(project, spotlight ? 8 : compact ? 3 : 4);

  return (
    <article
      style={{ ["--spec" as string]: color }}
      className={cn(
        "group relative flex h-full overflow-hidden rounded-[1.5rem] border border-border bg-surface/55 backdrop-blur-[2px] transition-[border-color,box-shadow] duration-500",
        "hover:border-[color-mix(in_srgb,var(--spec)_50%,transparent)] hover:shadow-[0_0_60px_-24px_var(--spec)]",
        "focus-within:border-[color-mix(in_srgb,var(--spec)_60%,transparent)]",
        spotlight ? "flex-col lg:flex-row" : "flex-col",
        className,
      )}
    >
      <ProjectVisual
        project={project}
        sizes={spotlight ? "(min-width: 1024px) 55vw, 100vw" : "(min-width: 1024px) 40vw, 100vw"}
        className={cn(
          "shrink-0 border-border",
          spotlight ? "h-56 border-b sm:h-72 lg:h-auto lg:w-[56%] lg:border-r lg:border-b-0" : compact ? "h-32 border-b" : "h-48 border-b sm:h-56",
        )}
      />

      <div className={cn("relative flex flex-1 flex-col", spotlight ? "p-7 sm:p-9 lg:p-10" : compact ? "p-6" : "p-7")}>
        {/* Meta row */}
        <div className="flex items-start justify-between gap-4">
          <p className="flex items-center gap-2 font-mono text-[0.68rem] uppercase leading-relaxed tracking-[0.16em] text-foreground/60">
            <span aria-hidden className="size-1.5 shrink-0 rounded-full" style={{ background: color }} />
            {project.category}
          </p>
          <span aria-hidden className="font-mono text-xs text-foreground/30">
            {formatIndex(index)}
          </span>
        </div>

        <Heading
          className={cn(
            "mt-4 font-display font-semibold leading-tight tracking-[-0.02em] text-foreground",
            spotlight ? "text-[clamp(1.75rem,1.2rem+1.6vw,2.5rem)]" : compact ? "text-xl" : "text-2xl",
          )}
        >
          <ProjectLink
            project={project}
            className="outline-none after:absolute after:inset-0 after:z-0 after:rounded-[1.5rem] focus-visible:after:outline-2 focus-visible:after:outline-offset-2 focus-visible:after:outline-accent-secondary"
          >
            {project.title}
          </ProjectLink>
        </Heading>

        <p
          className={cn(
            "mt-3 leading-relaxed text-foreground/65 transition-colors duration-500 group-hover:text-foreground/90",
            spotlight ? "text-lead" : "text-[0.95rem]",
            compact && "line-clamp-3",
          )}
        >
          {project.description}
        </p>

        {/* Badges: only verified facts */}
        {(project.recognition || project.status || project.year) && (
          <div className="mt-5 flex flex-wrap gap-2">
            {project.recognition && (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-accent/40 bg-accent/10 px-2.5 py-1 text-xs text-accent-secondary">
                <Award aria-hidden className="size-3.5" />
                {project.recognition.label}
              </span>
            )}
            {project.status && (
              <span className="rounded-full border border-foreground/15 px-2.5 py-1 font-mono text-[0.68rem] uppercase tracking-[0.12em] text-foreground/70">
                {projectStatusLabel[project.status]}
              </span>
            )}
            {project.year && (
              <span className="rounded-full border border-foreground/15 px-2.5 py-1 font-mono text-[0.68rem] text-foreground/70">{project.year}</span>
            )}
          </div>
        )}

        {tags.length > 0 && (
          <ul aria-label="Technologies and key concepts" className={cn("flex flex-wrap gap-1.5", spotlight ? "mt-7" : "mt-5")}>
            {tags.map((tag) => (
              <li
                key={tag.label}
                className={cn(
                  "rounded-md border px-2 py-1 font-mono text-[0.72rem]",
                  tag.tech
                    ? "border-[color-mix(in_srgb,var(--spec)_35%,transparent)] text-foreground/90"
                    : "border-dashed border-foreground/15 text-foreground/60",
                )}
              >
                {tag.label}
              </li>
            ))}
          </ul>
        )}

        {/* Footer */}
        <div className={cn("mt-auto flex items-center justify-between gap-4", spotlight ? "pt-9" : "pt-7")}>
          <span className="flex items-center gap-1.5 text-sm font-medium text-foreground/85 transition-colors group-hover:text-foreground">
            {projectDestination(project).label}
            <ArrowUpRight
              aria-hidden
              className="size-4 transition-transform duration-300 ease-out group-hover:-translate-y-1 group-hover:translate-x-1"
              style={{ color }}
            />
          </span>
          {project.githubUrl && project.externalUrl !== project.githubUrl && (
            <a
              href={project.githubUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="relative z-10 grid size-9 place-items-center rounded-full border border-foreground/15 text-foreground/70 transition-colors hover:border-foreground/40 hover:text-foreground"
            >
              <GitHubIcon aria-hidden className="size-4" />
              <span className="sr-only">{project.title} on GitHub</span>
            </a>
          )}
        </div>
      </div>
    </article>
  );
}

import { ArrowRight } from "lucide-react";
import { getShowcaseProjects } from "@/lib/portfolio-projects";
import { Stagger, StaggerItem } from "@/components/effects/Stagger";
import { ButtonLink } from "@/components/ui/Button";
import { Eyebrow, SectionWrapper } from "@/components/ui/Section";
import { ProjectGrid } from "@/components/content/ProjectGrid";
import { ProjectShowcase } from "@/components/content/ProjectShowcase";

/**
 * Featured Projects. On desktop the whole section is exactly one screen: a
 * compact heading row, then an index of projects beside a large stage for the
 * active one. Smaller screens get the editorial card grid in natural flow.
 *
 * Lists the repositories selected in /admin (see lib/portfolio-projects.ts),
 * falling back to the hand-written projects when none are available.
 */
export async function ProjectsSection() {
  const { projects: ordered } = await getShowcaseProjects();
  return (
    <SectionWrapper
      id="projects"
      className="lg:flex lg:h-[calc(100svh-var(--nav-height))] lg:min-h-[36rem] lg:flex-col lg:py-[clamp(1rem,3.2vh,2.25rem)]"
      transitionClassName="lg:flex lg:min-h-0 lg:flex-1 lg:flex-col"
      containerClassName="lg:flex lg:min-h-0 lg:flex-1 lg:flex-col"
    >
      {/* ── Heading row ── */}
      <Stagger stagger={0.08} className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_auto] lg:items-end lg:gap-x-10">
        <div>
          <StaggerItem variant="left">
            <Eyebrow>Selected Engineering Work</Eyebrow>
          </StaggerItem>
          <StaggerItem>
            <h2
              id="projects-heading"
              className="mt-4 font-medium leading-[1.08] tracking-[-0.03em] text-foreground text-[clamp(2rem,1.2rem+2.6vw,3rem)] lg:mt-[clamp(0.5rem,1.6vh,1rem)] lg:text-[clamp(1.75rem,4.4vh,2.75rem)]"
            >
              Ideas, Experiments and <span className="text-gradient-accent">Systems Built.</span>
            </h2>
          </StaggerItem>
        </div>
        <StaggerItem className="flex flex-col gap-4 lg:items-end">
          <p className="max-w-md text-foreground/65 lg:text-right lg:text-[clamp(0.8125rem,1.8vh,0.9375rem)]">
            A collection of projects exploring the intersection of artificial intelligence, data, software engineering
            and real-world applications.
          </p>
          <ButtonLink href="/projects" variant="secondary" size="sm" className="group self-start lg:self-auto">
            Browse all projects
            <ArrowRight aria-hidden className="size-4 transition-transform duration-300 group-hover:translate-x-1" />
          </ButtonLink>
        </StaggerItem>
      </Stagger>

      {/* ── Desktop: one-screen showcase ── */}
      <div className="mt-[clamp(1rem,2.8vh,1.75rem)] hidden min-h-0 flex-1 pl-4 lg:block">
        <ProjectShowcase projects={ordered} />
      </div>

      {/* ── Mobile / tablet: editorial grid ── */}
      <div className="mt-12 lg:hidden">
        <ProjectGrid projects={ordered} />
      </div>
    </SectionWrapper>
  );
}

import { journalEntries, learningTopics, workshopMilestones, workshopProjects, workshopSection } from "@/data/workshop";
import { Reveal } from "@/components/effects/Reveal";
import { Stagger, StaggerItem } from "@/components/effects/Stagger";
import { Eyebrow, SectionWrapper } from "@/components/ui/Section";
import { JournalPreview } from "./workshop/JournalPreview";
import { MilestoneTimeline } from "./workshop/MilestoneTimeline";
import { WorkshopProjects } from "./workshop/WorkshopProjects";

const label = "font-mono text-eyebrow uppercase text-foreground-secondary";
const panel = "rounded-2xl border border-border bg-surface/40 p-5 lg:p-[clamp(0.875rem,2.2vh,1.375rem)]";

/**
 * Currently Building — the workshop. On desktop: projects (expandable) |
 * milestone timeline | learning + journal, all on one screen.
 * Content lives in `data/workshop.ts`; unconfirmed statuses and sample
 * milestones / journal entries are labelled in the UI.
 */
export function BuildingSection() {
  const { eyebrow, heading, supportingText } = workshopSection;
  const hasExamples = workshopMilestones.some((m) => !m.verified) || journalEntries.some((j) => j.illustrative);

  return (
    <SectionWrapper
      id="building"
      className="lg:flex lg:min-h-[calc(100svh-var(--nav-height))] lg:flex-col lg:justify-center lg:py-[clamp(0.75rem,2.6vh,2rem)]"
      transitionClassName="lg:w-full"
      containerClassName="lg:w-full"
    >
      <Stagger as="header" stagger={0.1} className="lg:grid lg:grid-cols-[minmax(0,1fr)_auto] lg:items-end lg:gap-10">
        <div>
          <StaggerItem variant="left">
            <Eyebrow>{eyebrow}</Eyebrow>
          </StaggerItem>
          <StaggerItem>
            <h2
              id="building-heading"
              className="mt-5 text-display-lg font-medium text-foreground lg:mt-[clamp(0.5rem,1.4vh,1rem)] lg:whitespace-nowrap lg:text-[clamp(1.625rem,4.2vh,2.75rem)]"
            >
              {heading.lead} <span className="text-gradient-accent">{heading.highlight}</span>
            </h2>
          </StaggerItem>
          <StaggerItem as="p" className="mt-4 max-w-2xl text-lead text-foreground-secondary lg:mt-[clamp(0.25rem,1vh,0.75rem)] lg:text-[clamp(0.85rem,1.7vh,1rem)]">
            {supportingText}
          </StaggerItem>
        </div>
        {hasExamples && (
          <StaggerItem as="p" className="mt-5 max-w-[16rem] text-xs leading-relaxed text-foreground-secondary lg:mt-0">
            <span className="mb-1 flex items-center gap-2 font-mono text-[0.625rem] uppercase tracking-[0.14em] text-status-pending">
              <span aria-hidden className="size-1.5 rounded-full bg-status-pending" />
              Work in progress
            </span>
            Statuses are shown only once confirmed. Journal entries marked illustrative are examples until real ones are written.
          </StaggerItem>
        )}
      </Stagger>

      <div className="mt-10 grid gap-4 lg:mt-[clamp(1rem,3vh,2.25rem)] lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)_minmax(0,1fr)] lg:gap-5">
        {/* Projects */}
        <Reveal className="min-w-0">
          <section aria-labelledby="building-projects">
            <h3 id="building-projects" className={`${label} mb-3`}>
              On the bench
            </h3>
            <WorkshopProjects projects={workshopProjects} />
          </section>
        </Reveal>

        {/* Milestones */}
        <Reveal delay={0.08} className="min-w-0">
          <section aria-labelledby="building-milestones" className={`${panel} h-full`}>
            <h3 id="building-milestones" className={`${label} mb-2`}>
              Milestones
            </h3>
            <MilestoneTimeline milestones={workshopMilestones} />
          </section>
        </Reveal>

        {/* Learning + journal */}
        <div className="flex min-w-0 flex-col gap-4 lg:gap-5">
          <Reveal delay={0.12}>
            <section aria-labelledby="building-exploring" className={panel}>
              <h3 id="building-exploring" className={`${label} mb-3`}>
                Currently exploring
              </h3>
              <Stagger as="ul" stagger={0.05} className="grid grid-cols-2 gap-x-4 gap-y-2">
                {learningTopics.map((t) => (
                  <StaggerItem as="li" key={t.id} className="flex items-start gap-2 text-[0.8125rem] leading-snug text-foreground/85">
                    <span aria-hidden className="mt-[0.4rem] size-1 shrink-0 rounded-full bg-accent-secondary" />
                    <span>
                      {t.label}
                      {t.context && (
                        <span className="ml-1.5 whitespace-nowrap font-mono text-[0.5625rem] uppercase tracking-[0.1em] text-accent-secondary/80">
                          {t.context}
                        </span>
                      )}
                    </span>
                  </StaggerItem>
                ))}
              </Stagger>
            </section>
          </Reveal>
          <Reveal delay={0.16} className="flex-1">
            <section aria-labelledby="building-journal" className={`${panel} h-full`}>
              <h3 id="building-journal" className={`${label} mb-3`}>
                Engineering journal
              </h3>
              <JournalPreview entries={journalEntries} />
            </section>
          </Reveal>
        </div>
      </div>
    </SectionWrapper>
  );
}

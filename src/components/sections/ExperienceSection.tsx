import { experience, experienceSection } from "@/data/experience";
import { Stagger, StaggerItem } from "@/components/effects/Stagger";
import { Eyebrow, SectionWrapper } from "@/components/ui/Section";
import { ExperienceTimeline } from "./experience/ExperienceTimeline";

const work = experience.filter((e) => e.kind === "work");
const leadership = experience.filter((e) => e.kind === "leadership");

/**
 * Experience & Leadership. On desktop the whole section is one screen:
 * a compact heading row above two side-by-side timelines (professional and
 * leadership). Phones stack them in natural flow.
 */
export function ExperienceSection() {
  const { eyebrow, heading, supportingText } = experienceSection;

  return (
    <SectionWrapper
      id="experience"
      className="lg:flex lg:h-[calc(100svh-var(--nav-height))] lg:min-h-[36rem] lg:flex-col lg:py-[clamp(1rem,3.2vh,2.25rem)]"
      transitionClassName="lg:flex lg:min-h-0 lg:flex-1 lg:flex-col"
      // Content is centred in the screen; the timelines shrink (and scroll) only if they ever outgrow it.
      containerClassName="lg:flex lg:min-h-0 lg:flex-1 lg:flex-col lg:justify-center"
    >
      <Stagger stagger={0.08} className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_auto] lg:items-end lg:gap-x-10">
        <div>
          <StaggerItem variant="left">
            <Eyebrow>{eyebrow}</Eyebrow>
          </StaggerItem>
          <StaggerItem>
            <h2
              id="experience-heading"
              className="mt-4 font-medium leading-[1.08] tracking-[-0.03em] text-foreground text-[clamp(2rem,1.2rem+2.6vw,3rem)] lg:mt-[clamp(0.5rem,1.6vh,1rem)] lg:text-[clamp(1.75rem,4.4vh,2.75rem)]"
            >
              {heading.lead} <span className="text-gradient-accent">{heading.highlight}</span>
            </h2>
          </StaggerItem>
        </div>
        <StaggerItem>
          <p className="max-w-sm text-foreground/65 lg:text-right lg:text-[clamp(0.8125rem,1.8vh,0.9375rem)]">{supportingText}</p>
        </StaggerItem>
      </Stagger>

      <div className="mt-10 grid gap-12 lg:mt-[clamp(1.25rem,4vh,3rem)] lg:min-h-0 lg:shrink lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)] lg:gap-[clamp(1.5rem,3vw,3.5rem)]">
        <ExperienceTimeline title="Professional" icon="work" entries={work} color="var(--accent)" />
        <ExperienceTimeline title="Leadership" icon="leadership" entries={leadership} color="var(--accent-secondary)" />
      </div>
    </SectionWrapper>
  );
}

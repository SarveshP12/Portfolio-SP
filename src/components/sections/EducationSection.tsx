import { education, educationSection } from "@/data/education";
import { Reveal } from "@/components/effects/Reveal";
import { Stagger, StaggerItem } from "@/components/effects/Stagger";
import { Eyebrow, SectionWrapper } from "@/components/ui/Section";
import { EducationExplorer } from "./EducationExplorer";

export function EducationSection() {
  const { eyebrow, heading, supportingText } = educationSection;

  return (
    <SectionWrapper
      id="education"
      // Desktop: one screen under the nav, vertical rhythm scales with height.
      className="lg:flex lg:min-h-[calc(100svh-var(--nav-height))] lg:flex-col lg:justify-center lg:py-[clamp(0.75rem,2.6vh,2.5rem)]"
      containerClassName="lg:w-full"
    >
      <Stagger stagger={0.1} className="text-center">
        <StaggerItem variant="left">
          <Eyebrow className="justify-center">{eyebrow}</Eyebrow>
        </StaggerItem>
        <StaggerItem>
        <h2
          id="education-heading"
          className="mt-4 text-[clamp(2rem,1.2rem+2.6vw,3rem)] font-medium leading-[1.08] tracking-[-0.03em] text-foreground lg:mt-[clamp(0.25rem,1.4vh,1rem)] lg:text-[clamp(1.625rem,4.6vh,3rem)]"
        >
          {heading.lead} <span className="text-gradient-accent">{heading.highlight}</span>
        </h2>
        </StaggerItem>
        <StaggerItem as="p" className="mx-auto mt-3 max-w-3xl text-foreground/75 lg:mt-[clamp(0.25rem,1.2vh,0.75rem)] lg:text-[clamp(0.875rem,1.8vh,1.0625rem)]">{supportingText}</StaggerItem>
      </Stagger>

      <Reveal delay={0.08} className="mt-8 lg:mt-[clamp(0.75rem,2.6vh,2rem)]">
        <EducationExplorer entries={education} />
      </Reveal>
    </SectionWrapper>
  );
}

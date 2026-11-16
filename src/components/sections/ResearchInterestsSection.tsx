import { researchInterests } from "@/data/research";
import { Stagger, StaggerItem } from "@/components/effects/Stagger";
import { Eyebrow, SectionWrapper } from "@/components/ui/Section";
import { ResearchInterests } from "./research/ResearchInterests";

/**
 * Research interests — its own screen after the featured paper, so the
 * section scroller lands on each one separately. Not in the nav: it inherits
 * the "Research" item from the section before it.
 */
export function ResearchInterestsSection() {
  return (
    <SectionWrapper
      id="research-interests"
      className="lg:flex lg:min-h-[calc(100svh-var(--nav-height))] lg:flex-col lg:justify-center lg:py-[clamp(1rem,3vh,2.5rem)]"
      transitionClassName="lg:w-full"
      containerClassName="lg:w-full"
    >
      <Stagger as="header" stagger={0.1} className="lg:grid lg:grid-cols-[minmax(0,1fr)_minmax(0,22rem)] lg:items-end lg:gap-10">
        <div>
          <StaggerItem variant="left">
            <Eyebrow>Research Interests</Eyebrow>
          </StaggerItem>
          <StaggerItem>
            <h2
              id="research-interests-heading"
              className="mt-5 text-display-md font-medium text-foreground lg:mt-[clamp(0.5rem,1.6vh,1rem)] lg:text-[clamp(1.625rem,4.2vh,2.75rem)]"
            >
              Questions I keep <span className="text-gradient-accent">returning to.</span>
            </h2>
          </StaggerItem>
        </div>
        <StaggerItem as="p" className="mt-4 text-foreground-secondary lg:mt-0 lg:text-[clamp(0.85rem,1.7vh,1rem)] lg:leading-snug">
          The fields I read about, experiment in and want to keep building on.
        </StaggerItem>
      </Stagger>

      <div className="mt-10 lg:mt-[clamp(1rem,3.5vh,2.5rem)]">
        <ResearchInterests interests={researchInterests} />
      </div>
    </SectionWrapper>
  );
}

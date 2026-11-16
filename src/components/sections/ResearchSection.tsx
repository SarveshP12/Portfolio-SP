import { publications, researchSection } from "@/data/research";
import { Reveal } from "@/components/effects/Reveal";
import { Stagger, StaggerItem } from "@/components/effects/Stagger";
import { Eyebrow, SectionWrapper } from "@/components/ui/Section";
import { PlaceholderNote } from "@/components/ui/PlaceholderNote";
import { FeaturedPublication } from "./research/FeaturedPublication";

export function ResearchSection() {
  const { eyebrow, heading, supportingText } = researchSection;
  const [featured, ...otherPublications] = publications;

  return (
    <SectionWrapper id="research" className="lg:py-0">
      {/* Desktop: heading + featured paper fill exactly one screen under the nav. */}
      <div className="lg:flex lg:min-h-[calc(100svh-var(--nav-height))] lg:flex-col lg:justify-center lg:py-[clamp(0.5rem,2vh,1.75rem)]">
        <Stagger
          as="header"
          stagger={0.1}
          className="lg:grid lg:grid-cols-[minmax(0,1fr)_minmax(0,19rem)] lg:items-end lg:gap-10"
        >
          <div>
            <StaggerItem variant="left">
              <Eyebrow>{eyebrow}</Eyebrow>
            </StaggerItem>
            <StaggerItem>
              <h2
                id="research-heading"
                className="mt-5 text-display-lg font-medium text-foreground lg:mt-[clamp(0.5rem,1.6vh,1rem)] lg:text-[clamp(1.625rem,4.2vh,2.75rem)] lg:whitespace-nowrap"
              >
                {heading.lead} <span className="text-gradient-accent">{heading.highlight}</span>
              </h2>
            </StaggerItem>
          </div>
          <StaggerItem as="p" className="mt-5 text-lead text-foreground-secondary lg:mt-0 lg:text-[clamp(0.85rem,1.7vh,1rem)] lg:leading-snug">
            {supportingText}
          </StaggerItem>
        </Stagger>

        <div className="mt-12 lg:mt-[clamp(0.875rem,2.6vh,2rem)]">
          {featured ? (
            <Reveal variant="scale">
              <FeaturedPublication pub={featured} />
            </Reveal>
          ) : (
            <PlaceholderNote>Publications will be listed here as they are released.</PlaceholderNote>
          )}
        </div>
      </div>

      {otherPublications.length > 0 && (
        <div className="mt-6 space-y-6">
          {otherPublications.map((pub) => (
            <Reveal key={pub.id}>
              <FeaturedPublication pub={pub} />
            </Reveal>
          ))}
        </div>
      )}

    </SectionWrapper>
  );
}

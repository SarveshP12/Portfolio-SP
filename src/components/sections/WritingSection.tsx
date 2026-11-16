import { ArrowRight } from "lucide-react";
import { getArticles, writingSection } from "@/data/articles";
import { Reveal } from "@/components/effects/Reveal";
import { Stagger, StaggerItem } from "@/components/effects/Stagger";
import { ButtonLink } from "@/components/ui/Button";
import { Eyebrow, SectionWrapper } from "@/components/ui/Section";
import { WritingExplorer } from "@/components/content/writing/WritingExplorer";

/**
 * Writing & Insights. On desktop the whole section — heading, filters, lead
 * article and list — is exactly one screen under the nav; the article area
 * takes whatever height is left. Smaller screens stack naturally.
 */
export async function WritingSection() {
  const { eyebrow, heading, supportingText } = writingSection;
  const articles = await getArticles();

  return (
    <SectionWrapper
      id="writing"
      className="lg:h-[calc(100svh-var(--nav-height))] lg:min-h-[34rem] lg:py-[clamp(0.75rem,2.6vh,2rem)]"
      transitionClassName="lg:h-full"
      containerClassName="lg:flex lg:h-full lg:flex-col"
    >
      <Stagger
        as="header"
        stagger={0.1}
        className="shrink-0 lg:grid lg:grid-cols-[minmax(0,1fr)_auto] lg:items-end lg:gap-10"
      >
        <div>
          <StaggerItem variant="left">
            <Eyebrow>{eyebrow}</Eyebrow>
          </StaggerItem>
          <StaggerItem>
            <h2
              id="writing-heading"
              className="mt-5 text-display-lg font-medium text-foreground lg:mt-[clamp(0.5rem,1.4vh,1rem)] lg:whitespace-nowrap lg:text-[clamp(1.625rem,4.2vh,2.75rem)]"
            >
              {heading.lead} <span className="text-gradient-accent">{heading.highlight}</span>
            </h2>
          </StaggerItem>
          <StaggerItem as="p" className="mt-4 max-w-2xl text-lead text-foreground-secondary lg:mt-[clamp(0.25rem,1vh,0.75rem)] lg:text-[clamp(0.85rem,1.7vh,1rem)]">
            {supportingText}
          </StaggerItem>
        </div>
        <StaggerItem className="mt-6 lg:mt-0">
          <ButtonLink href="/articles" variant="secondary" size="sm">
            Writing archive
            <ArrowRight aria-hidden className="size-4" />
          </ButtonLink>
        </StaggerItem>
      </Stagger>

      <Reveal className="mt-10 lg:mt-[clamp(0.75rem,2.4vh,1.75rem)] lg:min-h-0 lg:flex-1">
        <WritingExplorer articles={articles} layout="spotlight" />
      </Reveal>
    </SectionWrapper>
  );
}

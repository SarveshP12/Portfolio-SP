import dynamic from "next/dynamic";
import { expertiseSection, techCategories } from "@/data/expertise";
import { specialisations } from "@/data/specialisations";
import type { TechnologyId } from "@/types/content";
import { Stagger, StaggerItem } from "@/components/effects/Stagger";
import { Eyebrow, SectionWrapper } from "@/components/ui/Section";
import { ExpertisePanels, ExpertiseTabs } from "./expertise/ExpertiseWorkspace";
import { GraphSelectionProvider } from "./expertise/GraphSelection";
import { SpecialisationCard } from "./expertise/SpecialisationCard";
import { TechCategories } from "./expertise/TechCategories";

const PANEL_ID = "expertise-panel";

/* d3-force graph is the second tab, not the default — load it on demand. */
const KnowledgeGraph = dynamic(() => import("./expertise/KnowledgeGraph").then((m) => m.KnowledgeGraph), {
  loading: () => <div className="h-[28rem] animate-pulse rounded-2xl border border-border bg-surface/30 lg:h-full" />,
});

/** Technologies referenced by more than one specialisation. */
function sharedTechnologies(): TechnologyId[] {
  const counts = new Map<TechnologyId, number>();
  for (const s of specialisations) for (const t of s.technologies) counts.set(t, (counts.get(t) ?? 0) + 1);
  return [...counts].filter(([, n]) => n > 1).map(([t]) => t);
}

/**
 * Technical Expertise. On desktop the whole section is exactly one screen:
 * a compact heading row with a view switcher, and one panel that fills the
 * rest — specialisation cards, the knowledge graph, or the category index.
 * On smaller screens it flows naturally.
 */
export function ExpertiseSection() {
  const { eyebrow, heading, supportingText } = expertiseSection;
  const shared = sharedTechnologies();

  const views = {
    specialisations: (
      <Stagger as="ul" stagger={0.1} className="grid gap-4 md:grid-cols-2 lg:h-full lg:grid-cols-4 lg:gap-[clamp(0.75rem,1.6vh,1.25rem)]">
        {specialisations.map((spec, i) => (
          <StaggerItem as="li" variant="scale" key={spec.id} className="lg:min-h-0">
            <SpecialisationCard spec={spec} index={i + 1} sharedTechnologies={shared} />
          </StaggerItem>
        ))}
      </Stagger>
    ),
    graph: (
      <div className="flex flex-col gap-2 lg:h-full">
        <div className="lg:min-h-0 lg:flex-1">
          <KnowledgeGraph />
        </div>
        <p className="font-mono text-[0.68rem] text-foreground/45">{expertiseSection.graphDisclaimer}</p>
      </div>
    ),
    index: (
      <div data-native-scroll className="lg:h-full lg:overflow-y-auto lg:overscroll-contain [scrollbar-width:thin]">
        <p className="mb-4 max-w-xl text-sm text-foreground/60">{expertiseSection.categoriesIntro}</p>
        <TechCategories categories={techCategories} />
      </div>
    ),
  };

  return (
    <SectionWrapper
      id="expertise"
      className="lg:flex lg:h-[calc(100svh-var(--nav-height))] lg:min-h-[36rem] lg:flex-col lg:py-[clamp(1rem,3.2vh,2.25rem)]"
      transitionClassName="lg:flex lg:min-h-0 lg:flex-1 lg:flex-col"
      containerClassName="lg:flex lg:min-h-0 lg:flex-1 lg:flex-col"
    >
      <GraphSelectionProvider>
        {/* ── Heading row ── */}
        <Stagger
          stagger={0.08}
          className="grid grid-cols-1 gap-5 lg:grid-cols-[minmax(0,1fr)_auto] lg:items-end lg:gap-x-10 lg:gap-y-0"
        >
          <div>
            <StaggerItem variant="left">
              <Eyebrow>{eyebrow}</Eyebrow>
            </StaggerItem>
            <StaggerItem>
              <h2
                id="expertise-heading"
                className="mt-4 font-medium leading-[1.08] tracking-[-0.03em] text-foreground text-[clamp(2rem,1.2rem+2.6vw,3rem)] lg:mt-[clamp(0.5rem,1.6vh,1rem)] lg:text-[clamp(1.75rem,4.4vh,2.75rem)]"
              >
                {heading.lead}
                <br />
                <span className="text-gradient-accent">{heading.highlight}</span>
              </h2>
            </StaggerItem>
          </div>
          <StaggerItem className="flex flex-col gap-4 lg:items-end">
            <p className="max-w-md text-foreground/65 lg:text-right lg:text-[clamp(0.8125rem,1.8vh,0.9375rem)]">{supportingText}</p>
            <ExpertiseTabs panelId={PANEL_ID} />
          </StaggerItem>
        </Stagger>

        {/* ── Active view ── */}
        <div className="mt-8 lg:mt-[clamp(1rem,2.8vh,1.75rem)] lg:flex lg:min-h-0 lg:flex-1 lg:flex-col">
          <ExpertisePanels panelId={PANEL_ID} views={views} />
        </div>
      </GraphSelectionProvider>
    </SectionWrapper>
  );
}

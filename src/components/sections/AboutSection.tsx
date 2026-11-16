import {
  Brain,
  CalendarDays,
  ChartNoAxesColumnIncreasing,
  Image as ImageIcon,
  Laptop,
  Layers,
  MapPin,
  Navigation,
  Settings,
  Trophy,
  type LucideIcon,
} from "lucide-react";
import Image from "next/image";
import { about } from "@/data/about";
import { profile } from "@/data/profile";
import type { AboutFactIcon, AboutTagIcon } from "@/types/content";
import { Reveal } from "@/components/effects/Reveal";
import { Stagger, StaggerItem } from "@/components/effects/Stagger";
import { SectionWrapper } from "@/components/ui/Section";
import { InterestItem } from "./InterestItem";

const tagIcons: Record<AboutTagIcon, LucideIcon> = {
  applied: Brain,
  vision: ImageIcon,
  distributed: Layers,
  predictive: ChartNoAxesColumnIncreasing,
  systems: Settings,
};

const factIcons: Record<AboutFactIcon, LucideIcon> = {
  education: CalendarDays,
  background: Laptop,
  from: MapPin,
  based: Navigation,
};

/** Shared card surface for the lower row. */
const cardClass =
  "rounded-[1.75rem] border border-accent/20 bg-surface/25 shadow-[0_0_60px_-30px_color-mix(in_srgb,var(--accent)_60%,transparent)] backdrop-blur-[2px]";

export function AboutSection() {
  const portrait = profile.portrait;

  return (
    <SectionWrapper
      id="about"
      // Desktop: exactly one screen under the nav, content centred; vertical
      // rhythm scales with viewport height so the whole section stays visible.
      className="pt-16 pb-24 sm:pt-20 lg:flex lg:min-h-[calc(100svh-var(--nav-height))] lg:flex-col lg:justify-center lg:py-[clamp(1rem,3.5vh,2.5rem)]"
      containerClassName="lg:w-full"
    >
      {/* ── Top row: portrait · introduction · achievements ── */}
      <div className="grid gap-12 lg:grid-cols-[minmax(0,12rem)_minmax(0,1fr)_minmax(0,19rem)] lg:gap-10 xl:grid-cols-[minmax(0,min(14rem,32vh))_minmax(0,1fr)_minmax(0,21rem)] xl:gap-12">
        {/* Portrait */}
        <Reveal variant="scale">
          {portrait && (
            <div className="relative mx-auto aspect-[4/5] w-full max-w-[18rem] overflow-hidden rounded-[1.75rem] border border-accent/45 bg-surface shadow-[0_0_40px_-6px_color-mix(in_srgb,var(--accent)_55%,transparent)] lg:max-w-none">
              <div aria-hidden className="bg-grid absolute inset-0 opacity-60" />
              <Image
                src={portrait.src}
                alt={portrait.alt}
                fill
                sizes="(min-width: 1024px) 22vw, 18rem"
                className="object-cover object-[50%_20%]"
              />
              <div
                aria-hidden
                className="pointer-events-none absolute inset-0 rounded-[1.75rem] shadow-[inset_0_0_40px_color-mix(in_srgb,var(--accent)_35%,transparent)]"
              />
            </div>
          )}
        </Reveal>

        {/* Introduction */}
        <Stagger stagger={0.09} delay={0.05}>
          <StaggerItem variant="left" as="p" className="flex items-center gap-4 text-sm font-medium uppercase tracking-[0.3em] text-foreground/80">
            <span aria-hidden className="h-[3px] w-10 rounded-full bg-accent" />
            {about.eyebrow}
          </StaggerItem>
          <StaggerItem>
          <h2
            id="about-heading"
            className="mt-4 text-[clamp(2.25rem,0.75rem+2.5vw,3.25rem)] font-bold leading-[1.05] tracking-[-0.03em] text-foreground lg:text-[clamp(2.25rem,5.2vh,3rem)]"
          >
            {about.greeting} <span className="text-gradient-accent">{profile.name}</span>
          </h2>
          </StaggerItem>
          <StaggerItem as="p" className="mt-4 max-w-[40rem] text-lead text-foreground/80 lg:text-[clamp(0.95rem,1.9vh,1.0625rem)] lg:leading-relaxed">
            {about.intro}
          </StaggerItem>
          {about.outro && (
            <StaggerItem
              as="p"
              className="mt-3 max-w-[40rem] border-l-2 border-accent/50 pl-4 text-[0.95rem] italic leading-relaxed text-foreground/65 lg:text-[clamp(0.875rem,1.75vh,1rem)]"
            >
              {about.outro}
            </StaggerItem>
          )}

          <Stagger as="ul" stagger={0.06} delay={0.35} aria-label="Focus" className="mt-6 flex flex-wrap gap-3 lg:mt-[clamp(1rem,2.6vh,1.5rem)] lg:gap-2.5">
            {about.focusTags.map((tag) => {
              const Icon = tagIcons[tag.icon];
              return (
                <StaggerItem
                  as="li"
                  variant="scale"
                  hover
                  key={tag.label}
                  className="flex items-center gap-2.5 rounded-full border border-foreground/20 px-4 py-2 text-sm lg:py-1.5 text-foreground transition-colors duration-300 hover:border-accent/60 hover:bg-accent/10"
                >
                  <Icon aria-hidden className="size-[1.1rem] text-accent-secondary" strokeWidth={1.6} />
                  {tag.label}
                </StaggerItem>
              );
            })}
          </Stagger>
        </Stagger>

        {/* Achievements */}
        <Reveal delay={0.12} variant="right" className="lg:border-l lg:border-foreground/15 lg:pl-10 xl:pl-12">
          <h3 className="flex items-center gap-3 font-display sm:whitespace-nowrap text-xl font-semibold text-foreground xl:text-[1.375rem]">
            <Trophy aria-hidden className="size-6 shrink-0 text-accent" strokeWidth={1.6} />
            {about.achievementsTitle}
          </h3>
          <Stagger as="ul" stagger={0.12} delay={0.3} className="mt-6 space-y-5 lg:mt-[clamp(1rem,2.6vh,1.5rem)] lg:space-y-[clamp(0.75rem,2vh,1.25rem)]">
            {about.achievements.map((item) => (
              <StaggerItem as="li" variant="right" key={item.title} className="flex gap-4 text-[0.95rem] leading-snug text-foreground/85">
                <span aria-hidden className="mt-[0.2rem] size-3.5 shrink-0 rounded-full border-[2.5px] border-accent" />
                <span>
                  <strong className="font-semibold text-foreground">{item.title}</strong> {item.detail}
                </span>
              </StaggerItem>
            ))}
          </Stagger>
        </Reveal>
      </div>

      {/* ── Bottom row: facts · core focus areas ── */}
      <div className="mt-12 grid gap-6 lg:mt-[clamp(1.25rem,4vh,2.5rem)] lg:grid-cols-2 lg:gap-8">
        <Reveal className={`${cardClass} flex flex-col justify-center px-6 py-4 sm:px-10 lg:py-[clamp(0.5rem,1.5vh,1rem)]`}>
          <Stagger as="dl" stagger={0.08} delay={0.15} className="divide-y divide-foreground/12">
            {about.facts.map((fact) => {
              const Icon = factIcons[fact.icon];
              return (
                <StaggerItem variant="left" key={fact.label} className="grid grid-cols-[2.25rem_1fr] items-center gap-x-3 py-3.5 text-[0.95rem] sm:grid-cols-[2.5rem_9rem_1fr] lg:py-[clamp(0.5rem,1.6vh,0.875rem)] lg:leading-snug">
                  <Icon aria-hidden className="size-[1.375rem] text-accent" strokeWidth={1.6} />
                  <dt className="font-medium text-foreground/85">{fact.label}</dt>
                  <dd className="col-start-2 mt-1 text-foreground sm:col-start-3 sm:mt-0">
                    {fact.lines.map((line) => (
                      <span key={line} className="block">
                        {line}
                      </span>
                    ))}
                  </dd>
                </StaggerItem>
              );
            })}
          </Stagger>
        </Reveal>

        <Reveal
          delay={0.08}
          className={`${cardClass} flex flex-col justify-center px-6 py-7 sm:px-10 lg:py-[clamp(1rem,2.8vh,1.75rem)]`}
        >
          <h3 className="flex items-center gap-3 font-display text-xl font-semibold text-foreground xl:text-[1.375rem]">
            <Layers aria-hidden className="size-6 text-accent" strokeWidth={1.6} />
            {about.focusAreasTitle}
          </h3>
          <ul className="mt-6 space-y-5 lg:mt-[clamp(0.875rem,2.4vh,1.5rem)] lg:space-y-[clamp(0.625rem,1.9vh,1.125rem)]">
            {about.focusAreas.map((label, i) => (
              <InterestItem key={label} label={label} index={i} />
            ))}
          </ul>
        </Reveal>
      </div>
    </SectionWrapper>
  );
}

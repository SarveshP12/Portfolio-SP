import type { ResearchInterest } from "@/types/content";
import { Stagger, StaggerItem } from "@/components/effects/Stagger";
import { specialisationStyles } from "@/lib/specialisation-styles";
import { cn } from "@/lib/utils";

/** Compact cards for standing research interests — fields of focus, not claims. */
export function ResearchInterests({ interests }: { interests: ResearchInterest[] }) {
  return (
    <Stagger as="ul" stagger={0.06} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      {interests.map((interest, i) => {
        const style = specialisationStyles[interest.specialisation];
        return (
          <StaggerItem as="li" variant="rise" key={interest.id}>
            <div className="group h-full rounded-2xl border border-border bg-surface/60 p-6 lg:p-[clamp(1rem,2.6vh,1.5rem)] transition-colors duration-300 hover:border-accent/40 hover:bg-surface">
              <div className="flex items-center justify-between">
                <span aria-hidden className={cn("size-2 rounded-full", style.dot)} />
                <span aria-hidden className="font-mono text-[0.6875rem] text-foreground-secondary/60">
                  {String(i + 1).padStart(2, "0")}
                </span>
              </div>
              <h3 className="mt-5 lg:mt-[clamp(0.75rem,2vh,1.25rem)] font-display text-lg font-medium leading-snug text-foreground">{interest.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-foreground-secondary">{interest.description}</p>
              <ul aria-label={`${interest.title} topics`} className="mt-5 lg:mt-[clamp(0.75rem,2vh,1.25rem)] flex flex-wrap gap-x-3 gap-y-1">
                {interest.topics.map((t) => (
                  <li key={t} className={cn("font-mono text-[0.6875rem] uppercase tracking-[0.08em]", style.text)}>
                    {t}
                  </li>
                ))}
              </ul>
            </div>
          </StaggerItem>
        );
      })}
    </Stagger>
  );
}

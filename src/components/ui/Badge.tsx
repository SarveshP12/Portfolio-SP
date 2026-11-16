import type { ReactNode } from "react";
import { specialisationStyles } from "@/lib/specialisation-styles";
import { specialisationById } from "@/data/specialisations";
import type { SpecialisationId } from "@/types/content";
import { cn } from "@/lib/utils";

type Tone = "neutral" | "accent" | "placeholder";

const tones: Record<Tone, string> = {
  neutral: "border-border bg-background/40 text-foreground-secondary",
  accent: "border-accent/40 bg-accent/10 text-accent-secondary",
  placeholder: "border-dashed border-border text-foreground-secondary",
};

const badgeBase =
  "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 font-mono text-[0.6875rem] uppercase leading-none tracking-[0.1em]";

export function Badge({
  tone = "neutral",
  dotClassName,
  className,
  children,
}: {
  tone?: Tone;
  dotClassName?: string;
  className?: string;
  children: ReactNode;
}) {
  return (
    <span className={cn(badgeBase, tones[tone], className)}>
      {dotClassName && <span aria-hidden className={cn("size-1.5 rounded-full", dotClassName)} />}
      {children}
    </span>
  );
}

export function SpecialisationBadge({ id, full = false }: { id: SpecialisationId; full?: boolean }) {
  const spec = specialisationById[id];
  const style = specialisationStyles[id];
  return (
    <span className={cn(badgeBase, "border-border bg-background/40 normal-case tracking-[0.02em]", style.text)}>
      <span aria-hidden className={cn("size-1.5 rounded-full", style.dot)} />
      {full ? spec.title : spec.shortTitle}
    </span>
  );
}

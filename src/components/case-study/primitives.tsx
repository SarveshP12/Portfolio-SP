import type { ReactNode } from "react";
import type { Basis } from "@/types/case-study";
import { cn } from "@/lib/utils";

const basisMeta: Record<Basis, { label: string; note: string; className: string }> = {
  verified: { label: "Verified", note: "From the implementation", className: "border-status-active/40 text-spec-predictive-soft" },
  conceptual: {
    label: "Conceptual",
    note: "Derived from confirmed project facts — not a verified implementation",
    className: "border-dashed border-status-pending/50 text-status-pending",
  },
  fixture: { label: "Fixture", note: "Development-only test data", className: "border-dashed border-danger/60 text-danger" },
};

/** Says how far a block can be trusted. */
export function BasisBadge({ basis, withNote = false }: { basis: Basis; withNote?: boolean }) {
  const m = basisMeta[basis];
  return (
    <span className="inline-flex flex-wrap items-center gap-2">
      <span className={cn("inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 font-mono text-[0.5625rem] uppercase tracking-[0.12em]", m.className)}>
        <span aria-hidden className="size-1.5 rounded-full bg-current" />
        {m.label}
      </span>
      {withNote && <span className="text-xs text-foreground-secondary">{m.note}</span>}
    </span>
  );
}

/** One numbered case-study section. `id` is the scroll target used by the table of contents. */
export function CsSection({
  id,
  index,
  title,
  intro,
  aside,
  children,
}: {
  id: string;
  index: number;
  title: string;
  intro?: ReactNode;
  aside?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section id={id} aria-labelledby={`${id}-title`} className="scroll-mt-[calc(var(--nav-height)+1.5rem)] border-t border-border pt-10">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="font-mono text-eyebrow uppercase text-accent-secondary">{String(index).padStart(2, "0")}</p>
          <h2 id={`${id}-title`} className="mt-3 font-display text-[clamp(1.5rem,1.2rem+1vw,2rem)] font-medium tracking-[-0.02em] text-foreground">
            {title}
          </h2>
          {intro && <p className="mt-3 max-w-2xl text-[0.9375rem] leading-relaxed text-foreground-secondary">{intro}</p>}
        </div>
        {aside}
      </div>
      <div className="mt-8">{children}</div>
    </section>
  );
}

export function SubHeading({ children }: { children: ReactNode }) {
  return <h3 className="font-mono text-eyebrow uppercase text-foreground-secondary">{children}</h3>;
}

export function Chip({ children, mono }: { children: ReactNode; mono?: boolean }) {
  return (
    <span className={cn("rounded-md border border-border bg-background/40 px-2 py-0.5 text-xs text-foreground/80", mono && "font-mono")}>{children}</span>
  );
}

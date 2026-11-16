import type { ReactNode } from "react";
import { cn } from "@/lib/utils";
import { SectionTransition } from "@/components/effects/SectionTransition";
import { Stagger, StaggerItem } from "@/components/effects/Stagger";
import { Container } from "./Container";

/**
 * Homepage section shell. Sets the vertical rhythm, the anchor offset for the
 * sticky nav and the aria-labelledby relationship. Sections are transparent:
 * the site-wide PageBackdrop shows through, so the gradient runs unbroken.
 */
export function SectionWrapper({
  id,
  className,
  containerClassName,
  transitionClassName,
  children,
}: {
  id: string;
  className?: string;
  containerClassName?: string;
  /** Classes for the section-switch wrapper between the section and its container (e.g. to pass height through). */
  transitionClassName?: string;
  children: ReactNode;
}) {
  return (
    <section
      id={id}
      aria-labelledby={`${id}-heading`}
      className={cn(
        "anchor-offset relative py-24 sm:py-28 lg:py-36",
        className,
      )}
    >
      <SectionTransition className={transitionClassName}>
        <Container className={containerClassName}>{children}</Container>
      </SectionTransition>
    </section>
  );
}

/** Section label: a short accent rule and uppercase text. Sections are not numbered. */
export function Eyebrow({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <p className={cn("flex items-center gap-3 font-mono text-eyebrow uppercase text-foreground-secondary", className)}>
      <span aria-hidden className="h-[2px] w-8 rounded-full bg-accent" />
      <span>{children}</span>
    </p>
  );
}

export function SectionHeading({
  id,
  eyebrow,
  title,
  intro,
  align = "start",
  className,
  as: Heading = "h2",
}: {
  /** Section id — the heading gets `${id}-heading`. */
  id: string;
  eyebrow: string;
  title: ReactNode;
  intro?: ReactNode;
  align?: "start" | "center";
  className?: string;
  as?: "h1" | "h2";
}) {
  return (
    <Stagger as="header" stagger={0.1} className={cn("max-w-3xl", align === "center" && "mx-auto text-center", className)}>
      <StaggerItem variant="left">
        <Eyebrow className={cn(align === "center" && "justify-center")}>
          {eyebrow}
        </Eyebrow>
      </StaggerItem>
      <StaggerItem>
        <Heading id={`${id}-heading`} className="mt-6 text-display-lg font-medium text-foreground">
          {title}
        </Heading>
      </StaggerItem>
      {intro && (
        <StaggerItem>
          <p className="mt-6 max-w-2xl text-lead text-foreground-secondary">{intro}</p>
        </StaggerItem>
      )}
    </Stagger>
  );
}

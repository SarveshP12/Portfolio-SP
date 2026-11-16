import type { ReactNode } from "react";
import { Container } from "@/components/ui/Container";
import { Eyebrow } from "@/components/ui/Section";
import { Stagger, StaggerItem } from "@/components/effects/Stagger";

/** Top-of-page header for routes other than the homepage. */
export function PageHeader({ eyebrow, title, intro, children }: { eyebrow: string; title: ReactNode; intro?: ReactNode; children?: ReactNode }) {
  return (
    <header className="relative border-b border-border/60 pb-16 pt-[calc(var(--nav-height)+4rem)] sm:pb-20 sm:pt-[calc(var(--nav-height)+6rem)]">
      <Container>
        {children}
        <Stagger trigger="mount" stagger={0.1} delay={0.15}>
          <StaggerItem variant="left">
            <Eyebrow>{eyebrow}</Eyebrow>
          </StaggerItem>
          <StaggerItem>
            <h1 className="mt-6 max-w-4xl text-display-lg font-medium text-foreground">{title}</h1>
          </StaggerItem>
          {intro && (
            <StaggerItem as="p" className="mt-6 max-w-2xl text-lead text-foreground-secondary">
              {intro}
            </StaggerItem>
          )}
        </Stagger>
      </Container>
    </header>
  );
}

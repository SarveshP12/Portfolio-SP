import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

/**
 * Honest "content not added yet" state. Used wherever real content is pending,
 * so nothing on the page implies work, data or links that don't exist.
 */
export function PlaceholderNote({
  label = "Coming soon",
  title,
  children,
  className,
}: {
  label?: string;
  title?: string;
  children?: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "rounded-2xl border border-dashed border-border bg-background/30 p-6 sm:p-8",
        className,
      )}
    >
      <p className="flex items-center gap-2 font-mono text-eyebrow uppercase text-foreground-secondary">
        <span aria-hidden className="size-1.5 rounded-full bg-status-idle" />
        {label}
      </p>
      {title && <p className="mt-4 font-display text-title text-foreground">{title}</p>}
      {children && <div className="mt-2 max-w-prose text-sm leading-relaxed text-foreground-secondary">{children}</div>}
    </div>
  );
}

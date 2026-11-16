import Link from "next/link";
import type { ComponentPropsWithoutRef, ReactNode } from "react";
import { cn, isExternalHref } from "@/lib/utils";

type Variant = "primary" | "secondary" | "ghost";
type Size = "sm" | "md" | "lg";

const base =
  "inline-flex items-center justify-center gap-2 rounded-xl font-medium whitespace-nowrap select-none transition-[background-color,border-color,color,box-shadow,filter] duration-200 ease-out";

const variants: Record<Variant, string> = {
  primary:
    "bg-gradient-to-r from-accent-tint to-accent-secondary text-accent-foreground font-semibold shadow-[0_8px_30px_-8px_color-mix(in_srgb,var(--accent)_70%,transparent)] hover:brightness-110 hover:shadow-[0_10px_36px_-6px_color-mix(in_srgb,var(--accent)_85%,transparent)]",
  secondary:
    "border border-foreground/35 bg-transparent text-foreground hover:border-accent-secondary hover:bg-foreground/5",
  ghost: "text-foreground-secondary hover:text-foreground",
};

const sizes: Record<Size, string> = {
  sm: "h-9 px-4 text-sm",
  md: "h-11 px-5 text-[0.9375rem]",
  lg: "h-12 px-6 text-base",
};

const disabledStyle =
  "border border-foreground/20 bg-transparent text-foreground-secondary cursor-not-allowed";

export function buttonStyles({
  variant = "primary",
  size = "md",
  disabled = false,
  className,
}: { variant?: Variant; size?: Size; disabled?: boolean; className?: string } = {}) {
  return cn(base, sizes[size], disabled ? disabledStyle : variants[variant], className);
}

interface CommonProps {
  variant?: Variant;
  size?: Size;
  className?: string;
  children: ReactNode;
}

type ButtonLinkProps = CommonProps & {
  href: string;
  download?: boolean;
} & Omit<ComponentPropsWithoutRef<"a">, "href" | "className" | "children">;

/**
 * Link styled as a button.
 * - "#id" → native anchor (smooth scroll handled by CSS, reduced-motion aware)
 * - "/path" → next/link
 * - http(s)/mailto → external anchor
 */
export function ButtonLink({ href, variant, size, className, children, download, ...rest }: ButtonLinkProps) {
  const classes = buttonStyles({ variant, size, className });

  if (href.startsWith("#") || download) {
    return (
      <a href={href} className={classes} download={download || undefined} {...rest}>
        {children}
      </a>
    );
  }

  if (isExternalHref(href)) {
    const isHttp = !href.startsWith("mailto:");
    return (
      <a
        href={href}
        className={classes}
        {...(isHttp ? { target: "_blank", rel: "noopener noreferrer" } : {})}
        {...rest}
      >
        {children}
      </a>
    );
  }

  return (
    <Link href={href} className={classes} {...rest}>
      {children}
    </Link>
  );
}

/** Non-interactive, clearly unavailable action (e.g. CV not uploaded yet). */
export function DisabledAction({
  size,
  className,
  children,
  note = "Soon",
}: Omit<CommonProps, "variant"> & { note?: string }) {
  return (
    <span aria-disabled="true" className={buttonStyles({ size, disabled: true, className })}>
      {children}
      <span className="font-mono text-[0.625rem] uppercase tracking-[0.14em] text-foreground-secondary/90">
        <span className="sr-only">(</span>
        {note}
        <span className="sr-only">)</span>
      </span>
    </span>
  );
}

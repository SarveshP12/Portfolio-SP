"use client";

import { motion, type Variants } from "motion/react";
import type { ReactNode } from "react";

const EASE = [0.22, 1, 0.36, 1] as const;

const tags = {
  div: motion.div,
  ul: motion.ul,
  ol: motion.ol,
  dl: motion.dl,
  li: motion.li,
  header: motion.header,
  span: motion.span,
  p: motion.p,
} as const;

type Tag = keyof typeof tags;

const itemVariants: Record<"rise" | "left" | "right" | "scale", Variants> = {
  rise: {
    hidden: { opacity: 0, y: 20, filter: "blur(6px)" },
    visible: { opacity: 1, y: 0, filter: "blur(0px)", transitionEnd: { filter: "none" }, transition: { duration: 0.7, ease: EASE } },
  },
  left: {
    hidden: { opacity: 0, x: -24 },
    visible: { opacity: 1, x: 0, transition: { duration: 0.7, ease: EASE } },
  },
  right: {
    hidden: { opacity: 0, x: 24 },
    visible: { opacity: 1, x: 0, transition: { duration: 0.7, ease: EASE } },
  },
  scale: {
    hidden: { opacity: 0, scale: 0.94 },
    visible: { opacity: 1, scale: 1, transition: { duration: 0.6, ease: EASE } },
  },
};

/**
 * Orchestrates its `StaggerItem` descendants. `trigger="mount"` plays on
 * first render (hero); `"view"` plays when scrolled into view.
 * Reduced motion → transforms are dropped by MotionConfig, fades remain.
 */
export function Stagger({
  as = "div",
  children,
  className,
  stagger = 0.08,
  delay = 0,
  trigger = "view",
  once = true,
  id,
  "aria-label": ariaLabel,
}: {
  as?: Tag;
  children: ReactNode;
  className?: string;
  stagger?: number;
  delay?: number;
  trigger?: "view" | "mount";
  /** `false` replays every time the element re-enters the viewport. */
  once?: boolean;
  id?: string;
  "aria-label"?: string;
}) {
  const Component = tags[as];
  const variants: Variants = {
    hidden: {},
    visible: { transition: { staggerChildren: stagger, delayChildren: delay } },
  };
  const play =
    trigger === "mount"
      ? { animate: "visible" }
      : { whileInView: "visible", viewport: { once, margin: "0px 0px -10% 0px" } };

  return (
    <Component id={id} aria-label={ariaLabel} className={className} variants={variants} initial="hidden" {...play}>
      {children}
    </Component>
  );
}

export function StaggerItem({
  as = "div",
  children,
  className,
  variant = "rise",
  hover = false,
}: {
  as?: Tag;
  children: ReactNode;
  className?: string;
  variant?: keyof typeof itemVariants;
  /** Subtle lift on hover/focus — for cards and chips. */
  hover?: boolean;
}) {
  const Component = tags[as];
  return (
    <Component
      className={className}
      variants={itemVariants[variant]}
      whileHover={hover ? { y: -4, transition: { type: "spring", stiffness: 400, damping: 28 } } : undefined}
    >
      {children}
    </Component>
  );
}

"use client";

import { motion, type TargetAndTransition } from "motion/react";
import type { ReactNode } from "react";

const from: Record<"rise" | "left" | "right" | "scale", TargetAndTransition> = {
  rise: { opacity: 0, y: 24, filter: "blur(6px)" },
  left: { opacity: 0, x: -32 },
  right: { opacity: 0, x: 32 },
  scale: { opacity: 0, scale: 0.92, filter: "blur(6px)" },
};

/** Scroll reveal for a single block. Animates once per element. */
export function Reveal({
  children,
  delay = 0,
  className,
  variant = "rise",
}: {
  children: ReactNode;
  delay?: number;
  className?: string;
  variant?: keyof typeof from;
}) {
  return (
    <motion.div
      className={className}
      initial={from[variant]}
      whileInView={{ opacity: 1, x: 0, y: 0, scale: 1, filter: "blur(0px)", transitionEnd: { filter: "none" } }}
      viewport={{ once: true, margin: "0px 0px -12% 0px" }}
      transition={{ duration: 0.8, ease: [0.22, 1, 0.36, 1], delay }}
    >
      {children}
    </motion.div>
  );
}

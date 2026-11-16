"use client";

import { motion } from "motion/react";
import type { ReactNode } from "react";

/**
 * Section-switch transition. The section's content settles in (fade, rise,
 * slight scale) each time it becomes the section in view, and eases back out
 * when you move away — so paging or jumping between sections via the nav
 * always plays a transition, not just the first visit.
 *
 * No blur here: filtering a full-viewport layer mid-glide drops frames.
 */
export function SectionTransition({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <motion.div
      className={className}
      initial={{ opacity: 0, y: 40, scale: 0.985 }}
      whileInView={{ opacity: 1, y: 0, scale: 1 }}
      viewport={{ once: false, amount: 0.12 }}
      transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1] }}
    >
      {children}
    </motion.div>
  );
}

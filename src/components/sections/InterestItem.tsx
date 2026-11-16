"use client";

import { motion } from "motion/react";

/**
 * One technical interest. The accent line is decorative and the same for
 * every row, so nothing reads as a ranked or measured proficiency.
 */
export function InterestItem({ label, index }: { label: string; index: number }) {
  const delay = 0.15 + index * 0.12;

  return (
    <motion.li
      initial={{ opacity: 0, x: -16 }}
      whileInView={{ opacity: 1, x: 0 }}
      viewport={{ once: true, margin: "0px 0px -10% 0px" }}
      transition={{ duration: 0.6, delay, ease: [0.22, 1, 0.36, 1] }}
    >
      <div className="flex items-center gap-3 text-[0.95rem] text-foreground">
        <span aria-hidden className="relative flex size-2.5 shrink-0">
          <motion.span
            className="absolute inset-0 rounded-full bg-accent/60"
            animate={{ scale: [1, 2.2], opacity: [0.6, 0] }}
            transition={{ duration: 2.2, repeat: Infinity, delay: index * 0.4, ease: "easeOut" }}
          />
          <span className="relative size-2.5 rounded-full bg-gradient-to-br from-accent to-accent-secondary" />
        </span>
        {label}
      </div>
      <div aria-hidden className="mt-2 h-[3px] overflow-hidden rounded-full bg-foreground/[0.06]">
        <motion.div
          className="h-full origin-left rounded-full bg-gradient-to-r from-accent via-accent-secondary/70 to-transparent"
          initial={{ scaleX: 0 }}
          whileInView={{ scaleX: 1 }}
          viewport={{ once: true, margin: "0px 0px -10% 0px" }}
          transition={{ duration: 1.1, delay: delay + 0.1, ease: [0.22, 1, 0.36, 1] }}
        />
      </div>
    </motion.li>
  );
}

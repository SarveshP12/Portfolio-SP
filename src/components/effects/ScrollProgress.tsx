"use client";

import { motion, useScroll, useSpring } from "motion/react";

/** Thin accent bar under the nav that tracks page scroll progress. */
export function ScrollProgress() {
  const { scrollYProgress } = useScroll();
  const scaleX = useSpring(scrollYProgress, { stiffness: 160, damping: 30, restDelta: 0.001 });

  return (
    <motion.div
      aria-hidden
      className="pointer-events-none fixed inset-x-0 top-(--nav-height) z-50 h-[2px] origin-left bg-gradient-to-r from-accent to-accent-secondary"
      style={{ scaleX }}
    />
  );
}

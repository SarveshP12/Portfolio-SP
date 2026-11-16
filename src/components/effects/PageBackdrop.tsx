"use client";

import { motion, useScroll, useTransform } from "motion/react";
import { usePrefersReducedMotion } from "@/hooks/useMediaQuery";

/*
 * Glow field, laid out down a canvas 3 viewports tall. Positions are in % of
 * that canvas, so the field reads as one continuous gradient from top to
 * bottom, alternating sides so it never pools in one place.
 */
const GLOWS: { x: number; y: number; w: string; h: string; color: string; strength: number }[] = [
  { x: 72, y: 4, w: "60vw", h: "55vh", color: "var(--accent)", strength: 34 },
  { x: 8, y: 14, w: "55vw", h: "50vh", color: "var(--accent)", strength: 26 },
  { x: 88, y: 26, w: "45vw", h: "45vh", color: "var(--accent-secondary)", strength: 16 },
  { x: 30, y: 38, w: "65vw", h: "45vh", color: "var(--accent)", strength: 24 },
  { x: 80, y: 52, w: "55vw", h: "50vh", color: "var(--specialisation-engineering)", strength: 14 },
  { x: 12, y: 64, w: "55vw", h: "50vh", color: "var(--accent)", strength: 26 },
  { x: 70, y: 78, w: "60vw", h: "45vh", color: "var(--accent-secondary)", strength: 16 },
  { x: 40, y: 94, w: "75vw", h: "55vh", color: "var(--accent)", strength: 30 },
];

const field = GLOWS.map(
  (g) => `radial-gradient(${g.w} ${g.h} at ${g.x}% ${g.y}%, color-mix(in srgb, ${g.color} ${g.strength}%, transparent), transparent 70%)`,
).join(", ");

/**
 * One continuous background for the whole site. A fixed viewport-sized
 * window looks onto the tall glow field, which drifts upward as the page
 * scrolls (two viewports of travel over the full page), so the gradient
 * flows from section to section with no seams. Transform-only, so it is
 * cheap to animate. Reduced motion → the field stays still.
 */
export function PageBackdrop() {
  const reduce = usePrefersReducedMotion();
  const { scrollYProgress } = useScroll();
  const y = useTransform(scrollYProgress, [0, 1], ["0%", "-66.6667%"]);

  return (
    <div aria-hidden className="pointer-events-none fixed inset-0 -z-10 overflow-hidden bg-background">
      <motion.div className="absolute inset-x-0 top-0 h-[300%]" style={{ y: reduce ? 0 : y, backgroundImage: field }} />
      {/* Soft vignette keeps the edges deep and the content area calm */}
      <div className="absolute inset-0 bg-[radial-gradient(120%_90%_at_50%_40%,transparent_60%,color-mix(in_srgb,var(--background)_45%,transparent)_100%)]" />
    </div>
  );
}

"use client";

import { motion } from "motion/react";
import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

/** Wipes its content in left → right, like a timeline being drawn. */
export function HeatmapSweep({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <motion.div
      className={cn("w-max", className)}
      initial={{ clipPath: "inset(0 100% 0 0)" }}
      whileInView={{ clipPath: "inset(0 0% 0 0)" }}
      viewport={{ once: true, margin: "0px 0px -10% 0px" }}
      transition={{ duration: 1.6, ease: [0.65, 0, 0.35, 1], delay: 0.2 }}
    >
      {children}
    </motion.div>
  );
}

"use client";

import { motion } from "motion/react";
import { cn } from "@/lib/utils";

/**
 * Hairline separator. A violet→lavender stroke draws across it once when it
 * scrolls into view (snaps in instantly with reduced motion).
 */
export function Divider({ animated = true, className }: { animated?: boolean; className?: string }) {
  return (
    <div role="separator" className={cn("relative h-px w-full overflow-hidden bg-border/70", className)}>
      {animated && (
        <motion.span
          aria-hidden
          className="absolute inset-0 origin-left bg-gradient-to-r from-accent via-accent-secondary/50 to-transparent"
          initial={{ scaleX: 0 }}
          whileInView={{ scaleX: 1 }}
          viewport={{ once: true, margin: "0px 0px -10% 0px" }}
          transition={{ duration: 1.4, ease: [0.22, 1, 0.36, 1] }}
        />
      )}
    </div>
  );
}

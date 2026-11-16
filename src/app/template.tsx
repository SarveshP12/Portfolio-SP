"use client";

import { motion } from "motion/react";
import type { ReactNode } from "react";

/**
 * Route transition. A template re-mounts on every navigation, so each page
 * (home, /projects, /articles, case studies) fades and rises in on arrival.
 *
 * Never put `filter` on this wrapper: it spans the whole page, and Chrome
 * rasterises huge filtered layers at low resolution (everything below the
 * first screen turns blurry) and repaints them on every scroll frame.
 */
export default function Template({ children }: { children: ReactNode }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1] }}
    >
      {children}
    </motion.div>
  );
}

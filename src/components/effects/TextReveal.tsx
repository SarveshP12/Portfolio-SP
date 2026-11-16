"use client";

import { motion, type Variants } from "motion/react";
import { Fragment } from "react";

const container: Variants = {
  hidden: {},
  visible: { transition: { staggerChildren: 0.045 } },
};

const word: Variants = {
  hidden: { y: "105%", opacity: 0 },
  visible: { y: "0%", opacity: 1, transition: { duration: 0.75, ease: [0.22, 1, 0.36, 1] } },
};

/**
 * Word-by-word rise for headings. Words stay real text (selectable, read
 * normally by screen readers). Reduced motion → opacity only, via MotionConfig.
 */
export function TextReveal({
  segments,
}: {
  /** `newLine` starts the segment on its own line from the `sm` breakpoint up. */
  segments: { text: string; className?: string; newLine?: boolean }[];
}) {
  const words = segments.flatMap((seg) =>
    seg.text.split(" ").map((w, i) => ({ w, className: seg.className, breakBefore: !!seg.newLine && i === 0 })),
  );

  return (
    <motion.span
      className="block"
      variants={container}
      initial="hidden"
      whileInView="visible"
      viewport={{ once: true, margin: "0px 0px -10% 0px" }}
    >
      {words.map(({ w, className, breakBefore }, i) => (
        <Fragment key={i}>
          {breakBefore && <br className="hidden sm:block" />}
          <span className="inline-block overflow-hidden pb-[0.1em] align-top">
            <motion.span className={className ? `inline-block ${className}` : "inline-block"} variants={word}>
              {w}
            </motion.span>
          </span>
          {i < words.length - 1 && " "}
        </Fragment>
      ))}
    </motion.span>
  );
}

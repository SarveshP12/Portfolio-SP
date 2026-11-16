"use client";

import { motion, useScroll, useTransform } from "motion/react";
import Image from "next/image";
import { useRef, type ReactNode } from "react";
import { usePrefersReducedMotion } from "@/hooks/useMediaQuery";
import type { ImageAsset } from "@/types/content";
import { cn } from "@/lib/utils";

/**
 * Image that drifts slightly slower than the page. The frame clips an
 * over-scaled image so the drift never shows an edge. Static with reduced motion.
 */
export function ParallaxImage({
  image,
  sizes,
  className,
  imageClassName,
  imagePosition,
  strength = 7,
  children,
}: {
  /** Overlays rendered above the image, inside the frame. */
  children?: ReactNode;
  image: ImageAsset;
  sizes: string;
  className?: string;
  imageClassName?: string;
  /** CSS object-position for the crop focus, e.g. "50% 30%". */
  imagePosition?: string;
  /** Total drift as a percentage of the image height. */
  strength?: number;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const reduce = usePrefersReducedMotion();
  const { scrollYProgress } = useScroll({ target: ref, offset: ["start end", "end start"] });
  const drift = useTransform(scrollYProgress, [0, 1], [`-${strength / 2}%`, `${strength / 2}%`]);

  return (
    <div ref={ref} className={cn("relative overflow-hidden", className)}>
      <motion.div className="absolute inset-0 scale-[1.1]" style={{ y: reduce ? 0 : drift }}>
        <Image
          src={image.src}
          alt={image.alt}
          fill
          sizes={sizes}
          className={cn("object-cover", imageClassName)}
          style={imagePosition ? { objectPosition: imagePosition } : undefined}
        />
      </motion.div>
      {children}
    </div>
  );
}

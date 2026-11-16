import type { SpecialisationId } from "@/types/content";

/**
 * Static Tailwind class names per specialisation (kept literal so Tailwind
 * can detect them). Use for small indicators only.
 */
export const specialisationStyles: Record<
  SpecialisationId,
  { dot: string; text: string; bar: string; ring: string }
> = {
  vision: {
    dot: "bg-spec-vision",
    text: "text-spec-vision-soft",
    bar: "from-spec-vision to-spec-vision-soft",
    ring: "border-spec-vision/35",
  },
  predictive: {
    dot: "bg-spec-predictive",
    text: "text-spec-predictive-soft",
    bar: "from-spec-predictive to-spec-predictive-soft",
    ring: "border-spec-predictive/35",
  },
  generative: {
    dot: "bg-spec-generative",
    text: "text-spec-generative-soft",
    bar: "from-spec-generative to-spec-generative-soft",
    ring: "border-spec-generative/35",
  },
  engineering: {
    dot: "bg-spec-engineering",
    text: "text-spec-engineering-soft",
    bar: "from-spec-engineering to-spec-engineering-soft",
    ring: "border-spec-engineering/35",
  },
};

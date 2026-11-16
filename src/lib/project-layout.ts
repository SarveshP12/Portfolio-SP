import type { ProjectCardVariant } from "@/components/content/ProjectCard";

export type Slot = { variant: ProjectCardVariant; span: string };

/**
 * Editorial rhythm: a wide spotlight first, then a 7/5 pair, then rows of
 * three compact cards. Remainders that would leave a lonely card fall back to
 * the pair. Keeps the grid from ever becoming rows of identical tiles.
 */
export function showcaseSlots(count: number): Slot[] {
  if (count === 0) return [];
  const slots: Slot[] = [{ variant: "spotlight", span: "lg:col-span-12" }];
  let rest = count - 1;
  // Prefer a 7/5 pair unless the remainder divides cleanly into rows of three.
  while (rest > 0) {
    if (rest % 3 === 0) {
      slots.push(...Array.from({ length: 3 }, () => ({ variant: "compact" as const, span: "md:col-span-1 lg:col-span-4" })));
      rest -= 3;
    } else if (rest >= 2) {
      slots.push({ variant: "standard", span: "lg:col-span-7" }, { variant: "standard", span: "lg:col-span-5" });
      rest -= 2;
    } else {
      slots.push({ variant: "standard", span: "md:col-span-2 lg:col-span-12" });
      rest -= 1;
    }
  }
  return slots;
}

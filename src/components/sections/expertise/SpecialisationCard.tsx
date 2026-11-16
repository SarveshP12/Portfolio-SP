"use client";

import { ArrowUpRight } from "lucide-react";
import { motion, useMotionValue, useSpring, useTransform } from "motion/react";
import { useRef, type PointerEvent } from "react";
import { technologies, technologyKindLabel } from "@/data/technologies";
import { usePrefersReducedMotion } from "@/hooks/useMediaQuery";
import { specNodeId } from "@/lib/knowledge-graph";
import { formatIndex } from "@/lib/utils";
import type { Specialisation, Technology, TechnologyId } from "@/types/content";
import { useGraphSelection } from "./GraphSelection";
import { SpecialisationMotif } from "./SpecialisationMotif";

const registry: Record<TechnologyId, Technology> = technologies;

/**
 * One of the four specialisation "specimen" cards: index and field of focus,
 * a line motif, the description, and the stack as a spec sheet. A soft
 * spotlight follows the cursor and the card tilts very slightly.
 */
export function SpecialisationCard({
  spec,
  index,
  sharedTechnologies,
}: {
  spec: Specialisation;
  index: number;
  /** Technologies that also appear in another specialisation. */
  sharedTechnologies: TechnologyId[];
}) {
  const shared = new Set(sharedTechnologies);
  const ref = useRef<HTMLElement>(null);
  const reduce = usePrefersReducedMotion();
  const { trace } = useGraphSelection();

  const px = useMotionValue(0.5);
  const py = useMotionValue(0.5);
  const rotateX = useSpring(useTransform(py, [0, 1], [3, -3]), { stiffness: 200, damping: 20 });
  const rotateY = useSpring(useTransform(px, [0, 1], [-3, 3]), { stiffness: 200, damping: 20 });

  const onMove = (e: PointerEvent<HTMLElement>) => {
    const el = ref.current;
    if (!el || e.pointerType !== "mouse") return;
    const r = el.getBoundingClientRect();
    const x = (e.clientX - r.left) / r.width;
    const y = (e.clientY - r.top) / r.height;
    el.style.setProperty("--mx", `${x * 100}%`);
    el.style.setProperty("--my", `${y * 100}%`);
    px.set(x);
    py.set(y);
  };
  const onLeave = () => {
    px.set(0.5);
    py.set(0.5);
  };

  const color = `var(--specialisation-${spec.id})`;
  const sharedCount = spec.technologies.filter((t) => shared.has(t)).length;

  return (
    <motion.article
      ref={ref}
      onPointerMove={onMove}
      onPointerLeave={onLeave}
      style={{
        rotateX: reduce ? 0 : rotateX,
        rotateY: reduce ? 0 : rotateY,
        transformPerspective: 1200,
        ["--spec" as string]: color,
      }}
      className="group relative flex h-full flex-col overflow-hidden rounded-[1.5rem] border border-border bg-surface/60 p-6 transition-[border-color] duration-500 hover:border-[color-mix(in_srgb,var(--spec)_45%,transparent)] lg:p-[clamp(1rem,2.4vh,1.5rem)]"
    >
      {/* Cursor spotlight + resting corner glow */}
      <div
        aria-hidden
        className="pointer-events-none absolute inset-0 opacity-0 transition-opacity duration-500 group-hover:opacity-100"
        style={{ background: "radial-gradient(420px circle at var(--mx,50%) var(--my,50%), color-mix(in srgb, var(--spec) 14%, transparent), transparent 60%)" }}
      />
      <div
        aria-hidden
        className="pointer-events-none absolute -right-24 -top-24 size-64 rounded-full opacity-40 blur-3xl"
        style={{ background: "color-mix(in srgb, var(--spec) 18%, transparent)" }}
      />

      <header className="relative">
        <div className="flex items-start justify-between gap-4">
          <p className="font-mono text-[0.7rem] uppercase tracking-[0.2em] text-foreground-secondary">
            <span style={{ color }}>{formatIndex(index)}</span>
            <span aria-hidden className="mx-2 text-foreground/25">/</span>
            {spec.focus}
          </p>
          <div className="-mt-1 shrink-0 [&_svg]:h-9 lg:[&_svg]:h-[clamp(1.75rem,4.5vh,2.5rem)]">
            <SpecialisationMotif id={spec.id} />
          </div>
        </div>
        <h3 className="mt-3 font-display text-[1.375rem] font-semibold leading-[1.18] tracking-[-0.02em] text-foreground lg:mt-[clamp(0.5rem,1.4vh,0.875rem)] lg:text-[clamp(1.0625rem,2.5vh,1.3rem)]">
          {spec.title}
        </h3>
      </header>

      <p className="relative mt-2.5 text-[0.95rem] leading-relaxed text-foreground/70 lg:text-[clamp(0.78rem,1.75vh,0.875rem)] lg:leading-[1.5]">
        {spec.description}
      </p>

      {/* Spec sheet */}
      <div className="relative mt-6 border-t border-dashed border-foreground/15 pt-4 lg:mt-[clamp(0.75rem,2vh,1.25rem)] lg:pt-[clamp(0.625rem,1.6vh,1rem)]">
        <p className="flex items-center justify-between font-mono text-[0.68rem] uppercase tracking-[0.18em] text-foreground-secondary">
          <span>Stack</span>
          <span>
            {String(spec.technologies.length).padStart(2, "0")} entries
            {sharedCount > 0 && <span className="text-foreground/40"> · {sharedCount} shared</span>}
          </span>
        </p>
        <ul className="mt-3 flex flex-wrap gap-1.5 lg:mt-[clamp(0.5rem,1.3vh,0.75rem)]">
          {spec.technologies.map((id, i) => {
            const tech = registry[id];
            return (
              <motion.li
                key={id}
                initial={{ opacity: 0, y: 8 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true }}
                transition={{ delay: 0.25 + i * 0.04, duration: 0.4 }}
                title={`${technologyKindLabel[tech.kind]}${shared.has(id) ? " · shared with another specialisation" : ""}`}
                className="flex items-center gap-1.5 rounded-md border border-foreground/12 bg-background/40 px-2 py-1 font-mono text-[0.72rem] text-foreground/90 lg:py-[clamp(0.125rem,0.5vh,0.25rem)] lg:text-[clamp(0.66rem,1.45vh,0.72rem)] transition-colors duration-300 hover:border-[color-mix(in_srgb,var(--spec)_55%,transparent)] hover:text-foreground"
              >
                <span
                  aria-hidden
                  className={tech.kind === "method" ? "size-1.5 rounded-full border" : "size-1.5 rounded-full"}
                  style={tech.kind === "method" ? { borderColor: color } : { background: color }}
                />
                {tech.label}
                {shared.has(id) && <span aria-label="shared" className="text-foreground/35">↔</span>}
              </motion.li>
            );
          })}
        </ul>
      </div>

      <div className="relative mt-auto flex items-center justify-end pt-5 lg:pt-[clamp(0.625rem,1.8vh,1.25rem)]">
        <button
          type="button"
          onClick={() => trace(specNodeId(spec.id))}
          className="flex items-center gap-1.5 rounded-full border border-foreground/15 px-3 py-1 text-[0.8125rem] text-foreground/85 transition-colors duration-300 hover:border-[color-mix(in_srgb,var(--spec)_60%,transparent)] hover:text-foreground"
        >
          Trace in graph
          <ArrowUpRight aria-hidden className="size-3.5 transition-transform duration-300 group-hover:rotate-45" />
        </button>
      </div>
    </motion.article>
  );
}

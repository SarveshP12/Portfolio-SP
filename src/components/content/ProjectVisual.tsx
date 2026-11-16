"use client";

import { motion } from "motion/react";
import Image from "next/image";
import type { Project } from "@/types/content";
import { usePrefersReducedMotion } from "@/hooks/useMediaQuery";
import { cn } from "@/lib/utils";

/**
 * Project artwork. A real `project.image` always wins; until one is supplied
 * each project gets a generated line illustration in its specialisation
 * colour. The illustrations are abstract — they evoke the idea of the
 * project and never depict data, results or a real interface.
 */
export function ProjectVisual({ project, className, sizes = "(min-width: 1024px) 50vw, 100vw" }: { project: Project; className?: string; sizes?: string }) {
  const c = `var(--specialisation-${project.specialisation})`;
  const soft = `var(--specialisation-${project.specialisation}-soft)`;

  return (
    <div
      className={cn("relative overflow-hidden", className)}
      style={{ background: `radial-gradient(80% 90% at 70% 30%, color-mix(in srgb, ${c} 16%, transparent), transparent 70%)` }}
    >
      <div aria-hidden className="bg-grid absolute inset-0 opacity-35 [mask-image:radial-gradient(80%_80%_at_50%_50%,#000,transparent)]" />
      {/* The artwork layer scales on card hover (group-hover set by the card). */}
      <div className="absolute inset-0 transition-transform duration-700 ease-[cubic-bezier(0.22,1,0.36,1)] group-hover:scale-[1.06]">
        {project.image ? (
          <Image src={project.image.src} alt={project.image.alt} fill sizes={sizes} className="object-cover" />
        ) : (
          <svg viewBox="0 0 400 240" preserveAspectRatio="xMidYMid slice" aria-hidden className="size-full" fill="none" strokeLinecap="round">
            <Artwork kind={project.visual} c={c} soft={soft} />
          </svg>
        )}
      </div>
      <div aria-hidden className="pointer-events-none absolute inset-x-0 bottom-0 h-1/3 bg-gradient-to-t from-surface/70 to-transparent" />
    </div>
  );
}

const draw = (delay = 0, duration = 1.4) => ({
  initial: { pathLength: 0, opacity: 0 },
  whileInView: { pathLength: 1, opacity: 1 },
  viewport: { once: true },
  transition: { duration, delay, ease: [0.22, 1, 0.36, 1] as const },
});

function Artwork({ kind, c, soft }: { kind: Project["visual"]; c: string; soft: string }) {
  const reduce = usePrefersReducedMotion();
  switch (kind) {
    /* Engine face: rotating fan blades inside nacelle rings, telemetry traces alongside */
    case "turbofan":
      return (
        <>
          {[86, 70, 54].map((r, i) => (
            <motion.circle key={r} cx={250} cy={120} r={r} stroke={i ? soft : c} strokeOpacity={0.7 - i * 0.18} strokeWidth={1.5} {...draw(i * 0.15)} />
          ))}
          {/* Native SVG rotation: pivots exactly on the hub (250,120) */}
          <g>
            {Array.from({ length: 12 }, (_, i) => (
              <path key={i} d="M250 120 C262 98 266 82 260 68" stroke={c} strokeOpacity={0.55} strokeWidth={1.5} transform={`rotate(${i * 30} 250 120)`} />
            ))}
            {!reduce && <animateTransform attributeName="transform" type="rotate" from="0 250 120" to="360 250 120" dur="18s" repeatCount="indefinite" />}
          </g>
          <circle cx={250} cy={120} r={9} fill={c} />
          {[60, 92, 124, 156].map((y, i) => (
            <motion.path
              key={y}
              d={`M24 ${y} q14 -${6 + i * 2} 28 0 t28 0 t28 0 t28 0 t28 0`}
              stroke={i === 3 ? c : soft}
              strokeOpacity={0.35 + i * 0.12}
              strokeWidth={1.25}
              {...draw(0.4 + i * 0.12)}
            />
          ))}
          <motion.circle cx={164} cy={156} r={3} fill={c} animate={{ opacity: [1, 0.2, 1] }} transition={{ duration: 1.6, repeat: Infinity }} />
        </>
      );

    /* A sun feeding a ring of peers that pass tokens along a chain of blocks */
    case "energy":
      return (
        <>
          <motion.circle cx={92} cy={86} r={26} fill={c} fillOpacity={0.18} stroke={c} strokeWidth={1.5} {...draw()} />
          {Array.from({ length: 10 }, (_, i) => (
            <motion.line key={i} x1={92} y1={48} x2={92} y2={38} stroke={soft} strokeWidth={1.5} transform={`rotate(${i * 36} 92 86)`} {...draw(0.3 + i * 0.04, 0.4)} />
          ))}
          {[0, 1, 2, 3, 4].map((i) => (
            <motion.rect key={i} x={150 + i * 46} y={150} width={30} height={30} rx={6} stroke={c} strokeOpacity={0.8} strokeWidth={1.5} fill={c} fillOpacity={0.06} {...draw(0.5 + i * 0.1, 0.6)} />
          ))}
          {[0, 1, 2, 3].map((i) => (
            <line key={i} x1={180 + i * 46} y1={165} x2={196 + i * 46} y2={165} stroke={soft} strokeOpacity={0.6} strokeWidth={1.25} />
          ))}
          <path d="M112 104 C140 130 140 150 150 160" stroke={soft} strokeOpacity={0.5} strokeDasharray="3 5" strokeWidth={1.25} />
          <motion.circle r={4} fill={c} animate={{ cx: [165, 211, 257, 303, 349], cy: 165, opacity: [0, 1, 1, 1, 0] }} transition={{ duration: 3.2, repeat: Infinity, ease: "easeInOut" }} />
          {[[300, 70], [350, 104], [262, 100]].map(([x, y], i) => (
            <motion.g key={i} style={{ transformBox: "view-box", transformOrigin: `${x}px ${y}px` }} initial={{ opacity: 0, scale: 0.6 }} whileInView={{ opacity: 1, scale: 1 }} viewport={{ once: true }} transition={{ delay: 0.8 + i * 0.12 }}>
              <circle cx={x} cy={y} r={11} stroke={c} strokeWidth={1.5} />
              <path d={`M${x - 4} ${y} h8 M${x} ${y - 4} v8`} stroke={soft} strokeWidth={1.25} />
            </motion.g>
          ))}
        </>
      );

    /* Documents → embedded points → a retrieved answer bubble */
    case "retrieval":
      return (
        <>
          {[0, 1, 2].map((i) => (
            <motion.rect key={i} x={40 + i * 10} y={50 + i * 12} width={70} height={92} rx={8} stroke={i === 2 ? c : soft} strokeOpacity={0.45 + i * 0.2} strokeWidth={1.5} fill="var(--background)" fillOpacity={0.5} {...draw(i * 0.12, 0.8)} />
          ))}
          {[96, 108, 120, 132].map((y) => (
            <line key={y} x1={70} x2={112} y1={y} y2={y} stroke={soft} strokeOpacity={0.45} strokeWidth={1.25} />
          ))}
          {Array.from({ length: 16 }, (_, i) => {
            const x = 170 + (i % 4) * 22 + ((i * 7) % 9);
            const y = 72 + Math.floor(i / 4) * 24 + ((i * 5) % 7);
            const hit = i === 5 || i === 10;
            return (
              <motion.circle
                key={i}
                cx={x}
                cy={y}
                r={hit ? 4.5 : 3}
                fill={hit ? c : soft}
                fillOpacity={hit ? 1 : 0.4}
                animate={hit ? { scale: [1, 1.5, 1] } : undefined}
                transition={hit ? { duration: 2, repeat: Infinity, delay: i * 0.1 } : undefined}
              />
            );
          })}
          <motion.path d="M318 80 h56 a10 10 0 0 1 10 10 v34 a10 10 0 0 1 -10 10 h-36 l-12 12 v-12 h-8 a10 10 0 0 1 -10 -10 v-34 a10 10 0 0 1 10 -10z" stroke={c} strokeWidth={1.5} fill={c} fillOpacity={0.08} {...draw(0.6)} />
          {[100, 112].map((y, i) => (
            <motion.line key={y} x1={322} x2={i ? 352 : 370} y1={y} y2={y} stroke={soft} strokeWidth={1.5} {...draw(1 + i * 0.15, 0.5)} />
          ))}
          <path d="M120 100 C140 100 150 112 168 112 M262 112 C285 112 290 104 306 104" stroke={soft} strokeOpacity={0.4} strokeDasharray="3 5" strokeWidth={1.25} />
        </>
      );

    /* A trail route through waypoints, each a service node */
    case "trail":
      return (
        <>
          <path d="M30 190 C90 190 90 120 150 120 S230 60 280 90 S350 160 380 60" stroke={soft} strokeOpacity={0.25} strokeWidth={8} />
          <motion.path d="M30 190 C90 190 90 120 150 120 S230 60 280 90 S350 160 380 60" stroke={c} strokeWidth={1.75} strokeDasharray="6 7" {...draw(0, 2)} />
          {[[30, 190], [150, 120], [280, 90], [380, 60]].map(([x, y], i) => (
            <motion.g key={i} initial={{ opacity: 0, y: 6 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }} transition={{ delay: 0.4 + i * 0.35 }}>
              <rect x={x - 11} y={y - 11} width={22} height={22} rx={6} fill="var(--background)" stroke={c} strokeWidth={1.5} />
              <circle cx={x} cy={y} r={3} fill={c} />
            </motion.g>
          ))}
          <path d="M240 200 l26 -40 l18 24 l14 -16 l30 32z" stroke={soft} strokeOpacity={0.35} strokeWidth={1.25} />
        </>
      );

    /* An open book with ideas rising from it */
    case "learning":
      return (
        <>
          <motion.path d="M200 190 C170 172 130 170 96 178 V96 C130 88 170 90 200 108 Z" stroke={c} strokeWidth={1.5} fill={c} fillOpacity={0.06} {...draw()} />
          <motion.path d="M200 190 C230 172 270 170 304 178 V96 C270 88 230 90 200 108 Z" stroke={c} strokeWidth={1.5} fill={c} fillOpacity={0.06} {...draw(0.15)} />
          {[120, 136, 152].map((y) => (
            <g key={y} stroke={soft} strokeOpacity={0.4} strokeWidth={1.25}>
              <line x1={116} x2={180} y1={y} y2={y + 6} />
              <line x1={220} x2={284} y1={y + 6} y2={y} />
            </g>
          ))}
          {[[160, 64], [200, 44], [242, 62], [182, 24], [222, 22]].map(([x, y], i) => (
            <motion.circle
              key={i}
              cx={x}
              cy={y}
              r={i < 3 ? 4 : 2.5}
              fill={i % 2 ? soft : c}
              animate={{ y: [0, -6, 0], opacity: [0.5, 1, 0.5] }}
              transition={{ duration: 3, repeat: Infinity, delay: i * 0.4, ease: "easeInOut" }}
            />
          ))}
          <path d="M160 64 L200 44 L242 62 M200 44 L182 24 M200 44 L222 22" stroke={soft} strokeOpacity={0.35} strokeWidth={1} />
        </>
      );

    /* An image frame with detections appearing and a scan line */
    case "vision":
      return (
        <>
          <rect x={60} y={30} width={280} height={180} rx={12} stroke={soft} strokeOpacity={0.4} strokeWidth={1.5} />
          <path d="M60 170 L130 110 L180 150 L240 90 L340 180" stroke={soft} strokeOpacity={0.3} strokeWidth={1.25} />
          <circle cx={290} cy={70} r={14} stroke={soft} strokeOpacity={0.3} strokeWidth={1.25} />
          {[
            [104, 92, 70, 76],
            [214, 72, 58, 60],
            [262, 120, 62, 70],
          ].map(([x, y, w, h], i) => (
            <motion.g key={i} initial={{ opacity: 0, scale: 1.15 }} whileInView={{ opacity: 1, scale: 1 }} viewport={{ once: true }} transition={{ delay: 0.4 + i * 0.3, duration: 0.5 }} style={{ transformBox: "view-box", transformOrigin: `${x + w / 2}px ${y + h / 2}px` }}>
              <rect x={x} y={y} width={w} height={h} rx={3} stroke={c} strokeWidth={1.75} />
              <rect x={x} y={y - 12} width={30} height={12} rx={2} fill={c} />
            </motion.g>
          ))}
          <motion.line x1={60} x2={340} y1={0} y2={0} stroke={c} strokeOpacity={0.6} strokeWidth={1} animate={{ y: [34, 206, 34] }} transition={{ duration: 4, repeat: Infinity, ease: "easeInOut" }} />
        </>
      );

    /* A commit graph: a main line with a feature branch that forks and merges back */
    case "repository":
      return (
        <>
          <motion.path d="M40 140 H360" stroke={c} strokeOpacity={0.75} strokeWidth={1.75} {...draw(0)} />
          <motion.path d="M110 140 C140 140 140 80 170 80 H250 C280 80 280 140 310 140" stroke={soft} strokeOpacity={0.55} strokeWidth={1.5} {...draw(0.3)} />
          <motion.path d="M200 80 C225 80 225 40 250 40 H300" stroke={soft} strokeOpacity={0.3} strokeWidth={1.25} {...draw(0.6)} />
          {[70, 110, 150, 230, 310, 350].map((x, i) => (
            <motion.circle key={`m${x}`} cx={x} cy={140} r={6} fill="var(--background)" stroke={c} strokeWidth={1.75} initial={{ opacity: 0 }} whileInView={{ opacity: 1 }} viewport={{ once: true }} transition={{ delay: 0.2 + i * 0.12 }} />
          ))}
          {[170, 210, 250].map((x, i) => (
            <motion.circle key={`b${x}`} cx={x} cy={80} r={5} fill="var(--background)" stroke={soft} strokeWidth={1.5} initial={{ opacity: 0 }} whileInView={{ opacity: 1 }} viewport={{ once: true }} transition={{ delay: 0.6 + i * 0.12 }} />
          ))}
          <motion.circle cx={300} cy={40} r={4} fill={soft} fillOpacity={0.6} initial={{ opacity: 0 }} whileInView={{ opacity: 1 }} viewport={{ once: true }} transition={{ delay: 1 }} />
          <motion.circle cx={350} cy={140} r={9} stroke={c} strokeOpacity={0.5} strokeWidth={1} animate={reduce ? undefined : { r: [7, 13, 7], opacity: [0.8, 0, 0.8] }} transition={{ duration: 2.4, repeat: Infinity }} />
          {[176, 192, 208].map((y, i) => (
            <rect key={y} x={60} y={y} width={[180, 120, 150][i]} height={4} rx={2} fill={soft} fillOpacity={0.12} />
          ))}
        </>
      );
  }
}

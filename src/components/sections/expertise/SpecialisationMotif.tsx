"use client";

import { motion } from "motion/react";
import type { SpecialisationId } from "@/types/content";

/**
 * A small, abstract line motif per specialisation. Purely decorative — it
 * evokes the discipline, it does not plot any data.
 */
export function SpecialisationMotif({ id }: { id: SpecialisationId }) {
  const color = `var(--specialisation-${id})`;
  const soft = `var(--specialisation-${id}-soft)`;
  const draw = {
    initial: { pathLength: 0, opacity: 0 },
    whileInView: { pathLength: 1, opacity: 1 },
    viewport: { once: true },
  };

  return (
    <svg viewBox="0 0 160 64" aria-hidden className="h-14 w-auto overflow-visible" fill="none" strokeLinecap="round">
      {id === "vision" && (
        <>
          {/* Detection frame: corner brackets around an aperture, with a scan line */}
          {["M44 8 H36 V16", "M116 8 H124 V16", "M44 56 H36 V48", "M116 56 H124 V48"].map((d, i) => (
            <motion.path key={d} d={d} stroke={color} strokeWidth={2} {...draw} transition={{ duration: 0.5, delay: 0.1 * i }} />
          ))}
          {[20, 13, 6].map((r, i) => (
            <motion.circle key={r} cx={80} cy={32} r={r} stroke={soft} strokeOpacity={0.35 + i * 0.25} strokeWidth={1.25} {...draw} transition={{ duration: 0.9, delay: 0.3 + i * 0.12 }} />
          ))}
          <motion.line
            x1={38}
            x2={122}
            y1={0}
            y2={0}
            stroke={color}
            strokeOpacity={0.7}
            strokeWidth={1}
            animate={{ y: [12, 52, 12] }}
            transition={{ duration: 3.2, repeat: Infinity, ease: "easeInOut" }}
          />
        </>
      )}

      {id === "predictive" && (
        <>
          {/* An observed curve that continues as a dashed projection */}
          <motion.path d="M6 46 C24 46 30 26 46 30 S70 50 84 36 S104 14 112 20" stroke={color} strokeWidth={2} {...draw} transition={{ duration: 1.2 }} />
          <motion.path d="M112 20 C124 26 136 12 154 8" stroke={soft} strokeWidth={2} strokeDasharray="3 5" {...draw} transition={{ duration: 0.8, delay: 1.1 }} />
          <motion.path d="M112 20 C126 20 138 26 154 30 L154 0 C138 2 126 12 112 20Z" fill={color} fillOpacity={0.08} initial={{ opacity: 0 }} whileInView={{ opacity: 1 }} viewport={{ once: true }} transition={{ delay: 1.4 }} />
          <motion.circle cx={112} cy={20} r={3.5} fill={color} animate={{ scale: [1, 1.6, 1], opacity: [1, 0.5, 1] }} transition={{ duration: 2.4, repeat: Infinity }} />
        </>
      )}

      {id === "generative" && (
        <>
          {/* Tokens streaming out of a retrieval source */}
          <motion.rect x={4} y={18} width={26} height={28} rx={6} stroke={color} strokeWidth={1.5} {...draw} transition={{ duration: 0.7 }} />
          {[24, 32, 40].map((y) => (
            <line key={y} x1={10} x2={24} y1={y} y2={y} stroke={soft} strokeOpacity={0.5} strokeWidth={1.25} />
          ))}
          {[0, 1, 2, 3, 4].map((i) => (
            <motion.rect
              key={i}
              x={42 + i * 23}
              y={26}
              width={i % 2 ? 14 : 19}
              height={12}
              rx={4}
              fill={color}
              fillOpacity={0.2 + i * 0.1}
              animate={{ opacity: [0, 1, 1, 0] }}
              transition={{ duration: 3.6, times: [0, 0.15, 0.85, 1], delay: i * 0.25, repeat: Infinity, repeatDelay: 0.4 }}
            />
          ))}
        </>
      )}

      {id === "engineering" && (
        <>
          {/* A stack of layers settling into place */}
          {[0, 1, 2].map((i) => (
            <motion.path
              key={i}
              d={`M80 ${8 + i * 14} L124 ${22 + i * 14} L80 ${36 + i * 14} L36 ${22 + i * 14} Z`}
              stroke={i === 0 ? color : soft}
              strokeOpacity={1 - i * 0.25}
              strokeWidth={1.5}
              fill={color}
              fillOpacity={0.06 + (2 - i) * 0.04}
              initial={{ y: -10, opacity: 0 }}
              whileInView={{ y: 0, opacity: 1 }}
              viewport={{ once: true }}
              transition={{ duration: 0.6, delay: 0.2 + (2 - i) * 0.15, ease: [0.22, 1, 0.36, 1] }}
            />
          ))}
          <motion.circle cx={80} cy={22} r={2.5} fill={color} animate={{ opacity: [0.3, 1, 0.3] }} transition={{ duration: 1.8, repeat: Infinity }} />
        </>
      )}
    </svg>
  );
}

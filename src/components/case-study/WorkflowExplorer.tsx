"use client";

import { motion } from "motion/react";
import { useId, useState } from "react";
import type { Workflow, WorkflowKind } from "@/types/case-study";
import { cn } from "@/lib/utils";
import { MermaidDiagram } from "./MermaidDiagram";
import { BasisBadge } from "./primitives";

const kindLabel: Record<WorkflowKind, string> = {
  application: "Application flow",
  data: "Data flow",
  api: "API request",
  ml: "ML pipeline",
};

/** Tabs across workflows; each shows its diagram beside a plain-language walk-through. */
export function WorkflowExplorer({ workflows }: { workflows: Workflow[] }) {
  const uid = useId();
  const [active, setActive] = useState(0);
  const wf = workflows[active];

  return (
    <div>
      {workflows.length > 1 && (
        <div role="tablist" aria-label="Workflows" className="mb-5 inline-flex flex-wrap gap-1 rounded-full border border-border bg-surface/40 p-1">
          {workflows.map((w, i) => (
            <button
              key={w.id}
              role="tab"
              id={`${uid}-tab-${i}`}
              aria-selected={i === active}
              aria-controls={`${uid}-panel`}
              onClick={() => setActive(i)}
              className={cn("relative rounded-full px-3.5 py-1.5 text-sm transition-colors", i === active ? "text-accent-foreground" : "text-foreground/70 hover:text-foreground")}
            >
              {i === active && (
                <motion.span layoutId={`${uid}-pill`} aria-hidden className="absolute inset-0 rounded-full bg-gradient-to-r from-accent-tint to-accent-secondary" />
              )}
              <span className="relative">{kindLabel[w.kind]}</span>
            </button>
          ))}
        </div>
      )}

      <div id={`${uid}-panel`} role={workflows.length > 1 ? "tabpanel" : undefined} aria-labelledby={workflows.length > 1 ? `${uid}-tab-${active}` : undefined}>
        <div className="grid gap-6 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
          <MermaidDiagram key={wf.id} code={wf.mermaid} label={`${wf.title} diagram`} />
          <div>
            <p className="font-mono text-[0.625rem] uppercase tracking-[0.12em] text-accent-secondary">{kindLabel[wf.kind]}</p>
            <h3 className="mt-1 font-display text-lg font-medium text-foreground">{wf.title}</h3>
            <div className="mt-2">
              <BasisBadge basis={wf.basis} />
            </div>
            <ol className="mt-4 space-y-3">
              {wf.steps.map((s, i) => (
                <li key={s} className="flex gap-3 text-sm leading-relaxed text-foreground/85">
                  <span aria-hidden className="grid size-5 shrink-0 place-items-center rounded-full border border-border font-mono text-[0.625rem] text-accent-secondary">
                    {i + 1}
                  </span>
                  {s}
                </li>
              ))}
            </ol>
          </div>
        </div>
      </div>
    </div>
  );
}

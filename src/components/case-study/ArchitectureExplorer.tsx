"use client";

import "@xyflow/react/dist/base.css";
import {
  Background,
  BackgroundVariant,
  Controls,
  Handle,
  MarkerType,
  Position,
  ReactFlow,
  ReactFlowProvider,
  type Edge,
  type Node,
  type NodeProps,
} from "@xyflow/react";
import { Box, ChevronDown, Cloud, Cpu, Database, Monitor, Workflow, X } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useMemo, useState } from "react";
import type { ArchitectureDiagram, ArchNode, ArchNodeKind } from "@/types/case-study";
import { cn } from "@/lib/utils";

const kindMeta: Record<ArchNodeKind, { label: string; icon: typeof Box; tint: string }> = {
  client: { label: "Client", icon: Monitor, tint: "text-spec-engineering-soft" },
  service: { label: "Service", icon: Box, tint: "text-accent-secondary" },
  model: { label: "Model", icon: Cpu, tint: "text-spec-predictive-soft" },
  data: { label: "Data", icon: Database, tint: "text-spec-generative-soft" },
  external: { label: "External", icon: Cloud, tint: "text-spec-vision-soft" },
  process: { label: "Process", icon: Workflow, tint: "text-foreground-secondary" },
};

type ArchFlowNode = Node<{ node: ArchNode }, "arch">;

function ArchNodeView({ data, selected }: NodeProps<ArchFlowNode>) {
  const m = kindMeta[data.node.kind];
  const Icon = m.icon;
  return (
    <div
      className={cn(
        "w-44 rounded-xl border bg-surface px-3 py-2.5 shadow-lg transition-[border-color,box-shadow]",
        selected ? "border-accent shadow-[0_0_0_3px_color-mix(in_srgb,var(--accent)_30%,transparent)]" : "border-border hover:border-foreground/30",
      )}
    >
      <Handle type="target" position={Position.Left} className="!size-2 !border-0 !bg-accent-secondary/70" />
      <p className={cn("flex items-center gap-1.5 font-mono text-[0.5625rem] uppercase tracking-[0.12em]", m.tint)}>
        <Icon aria-hidden className="size-3" />
        {m.label}
      </p>
      <p className="mt-1 text-[0.8125rem] font-medium leading-snug text-foreground">{data.node.label}</p>
      <Handle type="source" position={Position.Right} className="!size-2 !border-0 !bg-accent-secondary/70" />
    </div>
  );
}

const nodeTypes = { arch: ArchNodeView };

/**
 * Interactive architecture diagram (React Flow): pan, zoom, select a node to
 * read its description and expand its details. Nodes are not draggable or
 * connectable — this is a reader, not an editor.
 */
function Explorer({ diagram }: { diagram: ArchitectureDiagram }) {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [expanded, setExpanded] = useState(false);

  const nodes = useMemo<ArchFlowNode[]>(
    () =>
      diagram.nodes.map((n) => ({
        id: n.id,
        type: "arch",
        position: { x: n.x, y: n.y },
        data: { node: n },
        selected: n.id === selectedId,
        draggable: false,
        connectable: false,
        ariaLabel: `${kindMeta[n.kind].label}: ${n.label}`,
      })),
    [diagram.nodes, selectedId],
  );

  const edges = useMemo<Edge[]>(
    () =>
      diagram.edges.map((e) => {
        const active = selectedId !== null && (e.source === selectedId || e.target === selectedId);
        return {
          id: e.id,
          source: e.source,
          target: e.target,
          label: e.label,
          animated: e.animated,
          markerEnd: { type: MarkerType.ArrowClosed, width: 16, height: 16, color: active ? "var(--accent-secondary)" : "var(--foreground-secondary)" },
          style: { stroke: active ? "var(--accent-secondary)" : "color-mix(in srgb, var(--foreground-secondary) 70%, transparent)", strokeWidth: active ? 2 : 1.5 },
          labelStyle: { fill: "var(--foreground-secondary)", fontSize: 11, fontFamily: "var(--font-jetbrains-mono), monospace" },
          labelBgStyle: { fill: "var(--background)" },
          labelBgPadding: [6, 3] as [number, number],
          labelBgBorderRadius: 4,
        };
      }),
    [diagram.edges, selectedId],
  );

  const selected = diagram.nodes.find((n) => n.id === selectedId) ?? null;
  const select = (id: string | null) => {
    setSelectedId(id);
    setExpanded(false);
  };

  return (
    <div className="grid overflow-hidden rounded-2xl border border-border bg-background/50 lg:grid-cols-[minmax(0,1fr)_17rem]">
      <div className="arch-flow relative h-[22rem] sm:h-[26rem]">
        <ReactFlow
          nodes={nodes}
          edges={edges}
          nodeTypes={nodeTypes}
          onNodeClick={(_, n) => select(n.id)}
          onPaneClick={() => select(null)}
          fitView
          fitViewOptions={{ padding: 0.2 }}
          minZoom={0.4}
          maxZoom={1.8}
          nodesDraggable={false}
          nodesConnectable={false}
          elementsSelectable
        >
          <Background variant={BackgroundVariant.Dots} gap={20} size={1} color="color-mix(in srgb, var(--foreground-secondary) 35%, transparent)" />
          <Controls showInteractive={false} position="bottom-left" />
        </ReactFlow>
        <p className="pointer-events-none absolute right-3 top-3 font-mono text-[0.5625rem] uppercase tracking-[0.12em] text-foreground-secondary/80">
          Drag to pan · scroll to zoom · click a node
        </p>
      </div>

      {/* Inspector */}
      <aside aria-live="polite" className="border-t border-border p-5 lg:border-l lg:border-t-0">
        {selected ? (
          <div>
            <div className="flex items-start justify-between gap-2">
              <div>
                <p className={cn("font-mono text-[0.625rem] uppercase tracking-[0.12em]", kindMeta[selected.kind].tint)}>{kindMeta[selected.kind].label}</p>
                <h4 className="mt-1 font-display text-lg font-medium text-foreground">{selected.label}</h4>
              </div>
              <button type="button" onClick={() => select(null)} className="grid size-7 place-items-center rounded-full border border-border text-foreground-secondary hover:text-foreground">
                <X aria-hidden className="size-3.5" />
                <span className="sr-only">Clear selection</span>
              </button>
            </div>
            <p className="mt-3 text-sm leading-relaxed text-foreground-secondary">{selected.description}</p>
            {selected.details && selected.details.length > 0 && (
              <div className="mt-4">
                <button
                  type="button"
                  aria-expanded={expanded}
                  onClick={() => setExpanded((v) => !v)}
                  className="inline-flex items-center gap-1 text-xs font-medium text-accent-secondary"
                >
                  {expanded ? "Hide details" : `Show details (${selected.details.length})`}
                  <ChevronDown aria-hidden className={cn("size-3.5 transition-transform", expanded && "rotate-180")} />
                </button>
                <AnimatePresence initial={false}>
                  {expanded && (
                    <motion.ul
                      initial={{ height: 0, opacity: 0 }}
                      animate={{ height: "auto", opacity: 1 }}
                      exit={{ height: 0, opacity: 0 }}
                      className="mt-2 space-y-1.5 overflow-hidden"
                    >
                      {selected.details.map((d) => (
                        <li key={d} className="flex gap-2 text-xs text-foreground/80">
                          <span aria-hidden className="mt-1.5 size-1 shrink-0 rounded-full bg-accent-secondary" />
                          {d}
                        </li>
                      ))}
                    </motion.ul>
                  )}
                </AnimatePresence>
              </div>
            )}
            {(() => {
              const links = diagram.edges.filter((e) => e.source === selected.id || e.target === selected.id);
              if (!links.length) return null;
              const name = (id: string) => diagram.nodes.find((n) => n.id === id)?.label ?? id;
              return (
                <ul className="mt-5 space-y-1 border-t border-border pt-4 text-xs text-foreground-secondary">
                  {links.map((e) => (
                    <li key={e.id}>
                      {e.source === selected.id ? "→" : "←"} {name(e.source === selected.id ? e.target : e.source)}
                      {e.label && <span className="text-foreground-secondary/70"> · {e.label}</span>}
                    </li>
                  ))}
                </ul>
              );
            })()}
          </div>
        ) : (
          <div>
            <p className="font-mono text-[0.625rem] uppercase tracking-[0.12em] text-foreground-secondary">Components</p>
            <ul className="mt-3 space-y-1">
              {diagram.nodes.map((n) => {
                const Icon = kindMeta[n.kind].icon;
                return (
                  <li key={n.id}>
                    <button
                      type="button"
                      onClick={() => select(n.id)}
                      className="flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-left text-sm text-foreground/85 transition-colors hover:bg-surface"
                    >
                      <Icon aria-hidden className={cn("size-3.5", kindMeta[n.kind].tint)} />
                      {n.label}
                    </button>
                  </li>
                );
              })}
            </ul>
          </div>
        )}
      </aside>
    </div>
  );
}

export function ArchitectureExplorer({ diagram }: { diagram: ArchitectureDiagram }) {
  return (
    <ReactFlowProvider>
      <Explorer diagram={diagram} />
    </ReactFlowProvider>
  );
}

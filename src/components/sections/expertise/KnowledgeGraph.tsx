"use client";

import {
  forceCollide,
  forceLink,
  forceManyBody,
  forceSimulation,
  forceX,
  forceY,
  type SimulationLinkDatum,
  type SimulationNodeDatum,
} from "d3-force";
import { ChevronDown, RotateCcw } from "lucide-react";
import { AnimatePresence, motion, useInView } from "motion/react";
import { useMemo, useRef, useState, type ReactNode } from "react";
import { projects } from "@/data/projects";
import { specialisationById } from "@/data/specialisations";
import { technologies, technologyKindLabel } from "@/data/technologies";
import { buildKnowledgeGraph, focusSet, type KnowledgeGraph as Graph } from "@/lib/knowledge-graph";
import { cn } from "@/lib/utils";
import type { GraphNode, GraphNodeType, SpecialisationId, Technology, TechnologyId } from "@/types/content";
import { useGraphSelection } from "./GraphSelection";

const W = 1000;
const H = 640;
const ease = [0.22, 1, 0.36, 1] as const;
const registry: Record<TechnologyId, Technology> = technologies;

/** Anchor positions for the four specialisations — two clusters that share bridges. */
const SPEC_ANCHORS: Record<SpecialisationId, [number, number]> = {
  vision: [270, 200],
  predictive: [270, 450],
  generative: [730, 200],
  engineering: [730, 450],
};

const RADIUS: Record<GraphNodeType, number> = {
  specialisation: 24,
  project: 11,
  language: 11,
  framework: 9,
  library: 8,
  platform: 8,
  method: 5,
};

const TYPE_LABEL: Record<GraphNodeType, string> = {
  specialisation: "Specialisation",
  project: "Project",
  ...technologyKindLabel,
};

const TYPE_ORDER: GraphNodeType[] = ["specialisation", "project", "language", "framework", "library", "platform", "method"];

type SimNode = SimulationNodeDatum & GraphNode;
type Positioned = GraphNode & { x: number; y: number };

/** Deterministic force layout (d3-force's default random source is a seeded LCG). */
function layout(graph: Graph): Positioned[] {
  const nodes: SimNode[] = graph.nodes.map((n) => {
    if (n.type === "specialisation" && n.specialisation) {
      const [fx, fy] = SPEC_ANCHORS[n.specialisation];
      return { ...n, x: fx, y: fy, fx, fy };
    }
    return { ...n };
  });
  const links: SimulationLinkDatum<SimNode>[] = graph.edges.map((e) => ({ source: e.source, target: e.target }));

  const sim = forceSimulation(nodes)
    .force(
      "link",
      forceLink<SimNode, SimulationLinkDatum<SimNode>>(links)
        .id((d) => d.id)
        .distance((l) => ((l.source as SimNode).type === "project" ? 120 : 105))
        .strength(0.7),
    )
    .force("charge", forceManyBody<SimNode>().strength(-240))
    .force("collide", forceCollide<SimNode>().radius((d) => RADIUS[d.type] + 26))
    // Projects drift to the outer edges; everything else stays near the centre.
    .force(
      "x",
      forceX<SimNode>((d) =>
        d.type === "project" && d.specialisation ? (SPEC_ANCHORS[d.specialisation][0] < W / 2 ? 60 : W - 60) : W / 2,
      ).strength((d) => (d.type === "project" ? 0.12 : 0.03)),
    )
    .force("y", forceY<SimNode>(H / 2).strength(0.05))
    .stop();

  for (let i = 0; i < 400; i++) sim.tick();

  const pad = 40;
  return nodes.map((n) => ({
    ...n,
    x: Math.round(Math.max(pad, Math.min(W - pad, n.x ?? 0)) * 10) / 10,
    y: Math.round(Math.max(pad, Math.min(H - pad, n.y ?? 0)) * 10) / 10,
  }));
}

const colorOf = (n: GraphNode) => (n.specialisation ? `var(--specialisation-${n.specialisation})` : "var(--foreground)");

/** Node glyph — the shape encodes the node type (see legend). */
function Glyph({ type, color, placeholder }: { type: GraphNodeType; color: string; placeholder?: boolean }) {
  const r = RADIUS[type];
  switch (type) {
    case "specialisation":
      return (
        <>
          <circle r={r + 8} fill={color} fillOpacity={0.08} />
          <circle r={r} fill="var(--background)" stroke={color} strokeWidth={2} />
          <circle r={r * 0.38} fill={color} />
        </>
      );
    case "project":
      return (
        <rect
          x={-r}
          y={-r}
          width={r * 2}
          height={r * 2}
          rx={3}
          transform="rotate(45)"
          fill="var(--background)"
          stroke={color}
          strokeWidth={1.75}
          strokeDasharray={placeholder ? "3 3" : undefined}
        />
      );
    case "language":
      return <circle r={r} fill={color} fillOpacity={0.9} />;
    case "framework":
      return <rect x={-r} y={-r} width={r * 2} height={r * 2} rx={3} fill={color} fillOpacity={0.25} stroke={color} strokeWidth={1.5} />;
    case "library":
      return <circle r={r} fill="var(--background)" stroke={color} strokeWidth={1.75} />;
    case "platform":
      return <rect x={-r} y={-r} width={r * 2} height={r * 2} rx={r * 0.6} fill="var(--background)" stroke={color} strokeWidth={1.5} strokeDasharray="2 2.5" />;
    case "method":
      return <circle r={r} fill={color} fillOpacity={0.6} />;
  }
}

function LegendGlyph({ type }: { type: GraphNodeType }) {
  return (
    <svg viewBox="-16 -16 32 32" className="size-4" aria-hidden>
      <g transform={type === "specialisation" ? "scale(0.45)" : undefined}>
        <Glyph type={type} color="var(--accent-secondary)" />
      </g>
    </svg>
  );
}

/** Long, human-readable title for the inspector. */
function fullTitle(n: GraphNode) {
  if (n.type === "specialisation" && n.specialisation) return specialisationById[n.specialisation].title;
  if (n.id.startsWith("tech:")) return registry[n.id.slice(5) as TechnologyId].label;
  return n.label;
}

export function KnowledgeGraph() {
  const graph = useMemo(() => buildKnowledgeGraph(), []);
  const nodes = useMemo(() => layout(graph), [graph]);
  const pos = useMemo(() => new Map(nodes.map((n) => [n.id, n])), [nodes]);

  const { selected, select } = useGraphSelection();
  const [hovered, setHovered] = useState<string | null>(null);
  const active = hovered ?? selected;
  const focus = useMemo(() => (active ? focusSet(graph, active) : null), [graph, active]);

  const svgRef = useRef<SVGSVGElement>(null);
  const inView = useInView(svgRef, { once: true, margin: "0px 0px -15% 0px" });

  const state = (id: string) =>
    !focus ? "idle" : id === active ? "active" : focus.direct.has(id) ? "direct" : focus.indirect.has(id) ? "indirect" : "dim";

  const toggle = (id: string) => select(selected === id ? null : id);
  const selectedProject = selected?.startsWith("project:") ? selected : null;

  const projectNodes = graph.nodes.filter((n) => n.type === "project");
  const specNodes = graph.nodes.filter((n) => n.type === "specialisation");
  const presentTypes = TYPE_ORDER.filter((t) => graph.nodes.some((n) => n.type === t));

  return (
    <div className="grid gap-5 lg:h-full lg:min-h-0 lg:grid-cols-[minmax(0,1fr)_19rem] xl:grid-cols-[minmax(0,1fr)_21rem]">
      {/* ── Canvas ── */}
      <div className="relative flex flex-col overflow-hidden rounded-[1.5rem] border border-border lg:min-h-0 bg-[radial-gradient(70%_60%_at_50%_45%,color-mix(in_srgb,var(--accent)_7%,transparent),transparent_75%)]">
        <div aria-hidden className="bg-grid pointer-events-none absolute inset-0 opacity-40 [mask-image:radial-gradient(70%_70%_at_50%_50%,#000,transparent)]" />

        {/* Explorer controls (also the mobile view's primary interface) */}
        <div className="relative flex flex-wrap items-center gap-2 border-b border-foreground/10 px-4 py-3">
          {specNodes.map((n) => (
            <Chip key={n.id} active={selected === n.id} color={colorOf(n)} onClick={() => toggle(n.id)}>
              {n.label}
            </Chip>
          ))}
          <span aria-hidden className="mx-1 hidden h-5 w-px bg-foreground/15 sm:block" />
          <label className="relative flex items-center">
            <span className="sr-only">Select a project</span>
            <select
              value={selectedProject ?? ""}
              onChange={(e) => select(e.target.value || null)}
              className={cn(
                "w-52 appearance-none truncate rounded-full border border-dashed bg-transparent py-1.5 pl-3 pr-8 text-[0.8125rem] transition-colors duration-300 focus-visible:outline-2",
                selectedProject ? "border-accent/70 text-foreground" : "border-foreground/20 text-foreground/75 hover:border-foreground/40",
              )}
            >
              <option value="" className="bg-background">Select a project…</option>
              {projectNodes.map((n) => (
                <option key={n.id} value={n.id} className="bg-background">
                  {n.label}
                  {n.placeholder ? " (placeholder)" : ""}
                </option>
              ))}
            </select>
            <ChevronDown aria-hidden className="pointer-events-none absolute right-2.5 size-3.5 text-foreground/60" />
          </label>
        </div>

        {/* Graph — tablet and up. Phones use the chips + inspector instead. */}
        <svg
          ref={svgRef}
          viewBox={`0 0 ${W} ${H}`}
          role="img"
          aria-label="Knowledge graph linking projects and specialisations to the technologies they use. Use the buttons above to explore it."
          className="relative hidden w-full select-none md:block md:aspect-[1000/640] lg:aspect-auto lg:h-0 lg:flex-1"
          onClick={() => select(null)}
        >
          {/* Edges */}
          <g>
            {graph.edges.map((e, i) => {
              const a = pos.get(e.source)!;
              const b = pos.get(e.target)!;
              const sa = state(e.source);
              const sb = state(e.target);
              const lit = !!focus && sa !== "dim" && sb !== "dim";
              const strong = !!focus && (sa === "active" || sb === "active");
              const specEnd = a.type === "specialisation" ? a : b.type === "specialisation" ? b : a;
              const color = lit ? colorOf(specEnd) : "var(--foreground)";
              return (
                <g key={`${e.source}-${e.target}`}>
                  <motion.line
                    x1={a.x}
                    y1={a.y}
                    x2={b.x}
                    y2={b.y}
                    stroke={color}
                    strokeWidth={strong ? 1.75 : 1}
                    initial={{ pathLength: 0, opacity: 0 }}
                    animate={inView ? { pathLength: 1, opacity: !focus ? 0.18 : lit ? (strong ? 0.6 : 0.35) : 0.04 } : undefined}
                    transition={{ pathLength: { duration: 0.9, delay: 0.3 + i * 0.012, ease }, opacity: { duration: 0.3 } }}
                  />
                  {/* Flowing dashes along the active node's links */}
                  {strong && (
                    <line x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke={color} strokeWidth={2} className="graph-edge-flow pointer-events-none" />
                  )}
                </g>
              );
            })}
          </g>

          {/* Nodes */}
          {nodes.map((n, i) => {
            const s = state(n.id);
            const color = colorOf(n);
            const r = RADIUS[n.type];
            const order = TYPE_ORDER.indexOf(n.type);
            return (
              <g key={n.id} transform={`translate(${n.x} ${n.y})`}>
                <motion.g
                  className="cursor-pointer"
                  initial={{ scale: 0, opacity: 0 }}
                  animate={inView ? { scale: s === "active" ? 1.15 : 1, opacity: s === "dim" ? 0.15 : s === "indirect" ? 0.6 : 1 } : undefined}
                  transition={{
                    scale: { type: "spring", stiffness: 260, damping: 20, delay: inView && !focus ? 0.1 + order * 0.12 + i * 0.008 : 0 },
                    opacity: { duration: 0.3 },
                  }}
                  onPointerEnter={() => setHovered(n.id)}
                  onPointerLeave={() => setHovered(null)}
                  onClick={(ev) => {
                    ev.stopPropagation();
                    toggle(n.id);
                  }}
                >
                  {/* generous invisible hit area */}
                  <circle r={Math.max(r + 10, 18)} fill="transparent" />
                  {s === "active" && (
                    <motion.circle
                      r={r + 6}
                      fill="none"
                      stroke={color}
                      strokeWidth={1.5}
                      initial={{ scale: 1, opacity: 0.8 }}
                      animate={{ scale: 1.9, opacity: 0 }}
                      transition={{ duration: 1.6, repeat: Infinity, ease: "easeOut" }}
                    />
                  )}
                  <Glyph type={n.type} color={color} placeholder={n.placeholder} />
                  <text
                    y={r + (n.type === "specialisation" ? 26 : 16)}
                    textAnchor="middle"
                    className={cn(
                      "pointer-events-none fill-foreground font-sans",
                      n.type === "specialisation" ? "text-[15px] font-semibold" : "text-[12px]",
                      n.type !== "specialisation" && s === "idle" && "fill-foreground/70",
                    )}
                    style={{ paintOrder: "stroke", stroke: "var(--background)", strokeWidth: 4, strokeLinejoin: "round" }}
                  >
                    {n.label}
                  </text>
                </motion.g>
              </g>
            );
          })}
        </svg>

        {/* Legend */}
        <ul className="relative hidden flex-wrap gap-x-5 gap-y-2 border-t border-foreground/10 px-5 py-2.5 md:flex">
          {presentTypes.map((t) => (
            <li key={t} className="flex items-center gap-2 font-mono text-[0.68rem] uppercase tracking-[0.14em] text-foreground/55">
              <LegendGlyph type={t} />
              {TYPE_LABEL[t]}
            </li>
          ))}
        </ul>
      </div>

      {/* ── Inspector ── */}
      <Inspector graph={graph} active={active} selected={selected} focus={focus} onSelect={select} onHover={setHovered} />
    </div>
  );
}

function Chip({
  active,
  color,
  onClick,
  children,
}: {
  active: boolean;
  color: string;
  onClick: () => void;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      aria-pressed={active}
      onClick={onClick}
      className={cn(
        "flex items-center gap-2 rounded-full border px-3 py-1.5 text-[0.8125rem] transition-colors duration-300",
        active ? "bg-foreground/[0.06] text-foreground" : "border-foreground/15 text-foreground/75 hover:border-foreground/35 hover:text-foreground",
      )}
      style={active ? { borderColor: color } : undefined}
    >
      <span aria-hidden className="size-1.5 rounded-full" style={{ background: color }} />
      {children}
    </button>
  );
}

function Inspector({
  graph,
  active,
  selected,
  focus,
  onSelect,
  onHover,
}: {
  graph: Graph;
  active: string | null;
  selected: string | null;
  focus: ReturnType<typeof focusSet> | null;
  onSelect: (id: string | null) => void;
  onHover: (id: string | null) => void;
}) {
  const node = active ? graph.byId.get(active) : null;

  const groups = useMemo(() => {
    if (!node || !focus) return [];
    const ids = [...focus.direct, ...focus.indirect].filter((id) => id !== node.id);
    return TYPE_ORDER.map((t) => ({
      type: t,
      items: ids
        .map((id) => graph.byId.get(id)!)
        .filter((n) => n.type === t)
        .map((n) => ({ node: n, indirect: focus.indirect.has(n.id) })),
    })).filter((g) => g.items.length > 0);
  }, [graph, node, focus]);

  let description: ReactNode = null;
  if (node?.type === "specialisation" && node.specialisation) description = specialisationById[node.specialisation].description;
  else if (node?.type === "project") {
    const p = projects.find((x) => `project:${x.slug}` === node.id);
    description = p?.description;
  } else if (node) {
    const specs = graph.techSpecs.get(node.id) ?? [];
    description =
      specs.length > 0
        ? `${technologyKindLabel[node.type as keyof typeof technologyKindLabel]} used in ${specs.map((s) => specialisationById[s].shortTitle).join(" and ")}.`
        : `${technologyKindLabel[node.type as keyof typeof technologyKindLabel]} used in the linked projects.`;
  }

  return (
    <aside
      aria-live="polite"
      data-native-scroll
      className="relative flex min-h-[18rem] flex-col overflow-y-auto overscroll-contain rounded-[1.5rem] border border-border bg-surface/50 p-5 lg:min-h-0 [scrollbar-width:thin]"
    >
      <div className="flex items-center justify-between">
        <p className="font-mono text-[0.68rem] uppercase tracking-[0.18em] text-foreground/50">Inspector</p>
        <button
          type="button"
          onClick={() => {
            onSelect(null);
            onHover(null);
          }}
          disabled={!selected}
          className="flex items-center gap-1.5 rounded-full border border-foreground/15 px-3 py-1 text-xs text-foreground/80 transition-colors enabled:hover:border-accent/60 enabled:hover:text-foreground disabled:opacity-35"
        >
          <RotateCcw aria-hidden className="size-3" />
          Reset
        </button>
      </div>

      <AnimatePresence mode="wait" initial={false}>
        {node ? (
          <motion.div
            key={node.id}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6 }}
            transition={{ duration: 0.25, ease }}
            className="mt-5 flex flex-1 flex-col"
          >
            <p className="flex items-center gap-2 font-mono text-[0.68rem] uppercase tracking-[0.16em]" style={{ color: colorOf(node) }}>
              <span aria-hidden className="size-1.5 rounded-full" style={{ background: colorOf(node) }} />
              {TYPE_LABEL[node.type]}
              {node.placeholder && <span className="text-foreground/45">· placeholder</span>}
            </p>
            <h4 className="mt-2 font-display text-xl font-semibold leading-snug text-foreground">{fullTitle(node)}</h4>
            {description && <p className="mt-2 text-sm leading-relaxed text-foreground/65">{description}</p>}

            {focus && focus.indirect.size > 0 && (
              <p className="mt-3 rounded-xl border border-dashed border-foreground/20 px-3 py-2 text-xs leading-relaxed text-foreground/60">
                No technologies are recorded for this project yet, so its specialisation&apos;s toolkit is shown faded.
              </p>
            )}

            <div className="mt-5 space-y-4">
              {groups.map((g) => (
                <div key={g.type}>
                  <p className="font-mono text-[0.65rem] uppercase tracking-[0.16em] text-foreground/45">
                    {TYPE_LABEL[g.type]} · {g.items.length}
                  </p>
                  <ul className="mt-2 flex flex-wrap gap-1.5">
                    {g.items.map(({ node: n, indirect }, i) => (
                      <motion.li key={n.id} initial={{ opacity: 0, scale: 0.9 }} animate={{ opacity: 1, scale: 1 }} transition={{ delay: i * 0.03 }}>
                        <button
                          type="button"
                          onClick={() => onSelect(n.id)}
                          className={cn(
                            "rounded-md border px-2 py-1 font-mono text-[0.75rem] transition-colors hover:border-accent/60 hover:text-foreground",
                            indirect ? "border-dashed border-foreground/15 text-foreground/50" : "border-foreground/15 text-foreground/85",
                          )}
                        >
                          {n.label}
                        </button>
                      </motion.li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          </motion.div>
        ) : (
          <motion.div
            key="empty"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="mt-5 flex flex-1 flex-col"
          >
            <h4 className="font-display text-xl font-semibold text-foreground">Pick a starting point</h4>
            <p className="mt-2 text-sm leading-relaxed text-foreground/65">
              Hover a node to inspect it, or select a specialisation or project to trace everything connected to it.
            </p>
            <dl className="mt-auto grid grid-cols-3 gap-3 border-t border-foreground/10 pt-5">
              {[
                ["Nodes", graph.nodes.length],
                ["Links", graph.edges.length],
                ["Areas", graph.nodes.filter((n) => n.type === "specialisation").length],
              ].map(([k, v]) => (
                <div key={k}>
                  <dt className="font-mono text-[0.65rem] uppercase tracking-[0.16em] text-foreground/45">{k}</dt>
                  <dd className="mt-1 font-display text-2xl font-semibold tabular-nums text-foreground">{v}</dd>
                </div>
              ))}
            </dl>
          </motion.div>
        )}
      </AnimatePresence>
    </aside>
  );
}

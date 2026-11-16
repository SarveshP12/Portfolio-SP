import { projects } from "@/data/projects";
import { specialisations } from "@/data/specialisations";
import { technologies } from "@/data/technologies";
import type { GraphEdge, GraphNode, SpecialisationId, Technology, TechnologyId } from "@/types/content";

/**
 * Builds the technology knowledge graph from static, curated data:
 *
 *   specialisation ──uses──▶ technology      (Specialisation.technologies)
 *   project ──belongs-to──▶ specialisation   (Project.specialisation)
 *   project ──uses──▶ technology             (Project.technologies)
 *
 * Nothing is inferred from repositories. Technologies that no specialisation
 * or project references are left out so the graph has no orphan nodes.
 */

export const specNodeId = (id: SpecialisationId) => `spec:${id}`;
export const techNodeId = (id: TechnologyId) => `tech:${id}`;
export const projectNodeId = (slug: string) => `project:${slug}`;

const registry: Record<TechnologyId, Technology> = technologies;
const techIds = Object.keys(registry) as TechnologyId[];

export interface KnowledgeGraph {
  nodes: GraphNode[];
  edges: GraphEdge[];
  /** Undirected adjacency, keyed by node id. */
  neighbours: Map<string, Set<string>>;
  byId: Map<string, GraphNode>;
  /** Specialisations each technology belongs to (for colour and inspector copy). */
  techSpecs: Map<string, SpecialisationId[]>;
}

export function buildKnowledgeGraph(): KnowledgeGraph {
  const nodes: GraphNode[] = [];
  const edges: GraphEdge[] = [];
  const techSpecs = new Map<string, SpecialisationId[]>();
  const usedTech = new Set<TechnologyId>();

  for (const spec of specialisations) {
    nodes.push({ id: specNodeId(spec.id), label: spec.shortTitle, type: "specialisation", specialisation: spec.id });
    for (const tech of spec.technologies) {
      usedTech.add(tech);
      edges.push({ source: specNodeId(spec.id), target: techNodeId(tech), relation: "uses" });
      techSpecs.set(techNodeId(tech), [...(techSpecs.get(techNodeId(tech)) ?? []), spec.id]);
    }
  }

  for (const project of projects) {
    const id = projectNodeId(project.slug);
    nodes.push({
      id,
      label: project.title,
      type: "project",
      specialisation: project.specialisation,
    });
    edges.push({ source: id, target: specNodeId(project.specialisation), relation: "belongs-to" });
    for (const tech of project.technologies) {
      usedTech.add(tech);
      edges.push({ source: id, target: techNodeId(tech), relation: "uses" });
    }
  }

  for (const tech of techIds) {
    if (!usedTech.has(tech)) continue;
    const t = registry[tech];
    const specs = techSpecs.get(techNodeId(tech)) ?? [];
    nodes.push({
      id: techNodeId(tech),
      label: t.short ?? t.label,
      type: t.kind,
      specialisation: specs.length === 1 ? specs[0] : null,
    });
  }

  const neighbours = new Map<string, Set<string>>(nodes.map((n) => [n.id, new Set<string>()]));
  for (const e of edges) {
    neighbours.get(e.source)?.add(e.target);
    neighbours.get(e.target)?.add(e.source);
  }

  return { nodes, edges, neighbours, byId: new Map(nodes.map((n) => [n.id, n])), techSpecs };
}

/**
 * The set of nodes to highlight for a focused node, split into direct
 * neighbours and, for projects with no recorded technologies, the toolkit of
 * their specialisation (shown as an indirect, dimmer path).
 */
export function focusSet(graph: KnowledgeGraph, id: string) {
  const direct = new Set<string>([id, ...(graph.neighbours.get(id) ?? [])]);
  const indirect = new Set<string>();
  const node = graph.byId.get(id);
  if (node?.type === "project") {
    const hasTech = [...(graph.neighbours.get(id) ?? [])].some((n) => n.startsWith("tech:"));
    if (!hasTech && node.specialisation) {
      for (const n of graph.neighbours.get(specNodeId(node.specialisation)) ?? []) {
        if (n.startsWith("tech:") && !direct.has(n)) indirect.add(n);
      }
    }
  }
  return { direct, indirect };
}

/**
 * Case-study model for /projects/[slug].
 *
 * Every section is optional — the page renders only what is supplied and
 * lists the rest under "Documentation status". Nothing is ever generated.
 *
 * `basis` says how much to trust a block:
 *   - "verified":   taken from the real implementation / supplied by Sarvesh
 *   - "conceptual": an overview derived from confirmed project facts; not a
 *                   claim about how the code is actually structured
 *   - "fixture":    development-only test content (never shipped)
 */

export type Basis = "verified" | "conceptual" | "fixture";

/* ── Overview ── */
export interface CaseStudyOverview {
  problem?: string;
  motivation?: string;
  objectives?: string[];
  solution?: string;
  features?: { title: string; description: string }[];
  audience?: string;
}

/* ── Technical implementation ── */
export type ImplementationLayer = "architecture" | "stack" | "frontend" | "backend" | "database" | "ml" | "apis" | "deployment";

export interface ImplementationBlock {
  layer: ImplementationLayer;
  summary: string;
  points?: string[];
  /** Technology labels shown as chips. */
  tools?: string[];
}

/* ── Architecture (React Flow) ── */
export type ArchNodeKind = "client" | "service" | "model" | "data" | "external" | "process";

export interface ArchNode {
  id: string;
  label: string;
  kind: ArchNodeKind;
  description: string;
  /** Shown when the node is selected and expanded. */
  details?: string[];
  /** Position on the canvas (px). */
  x: number;
  y: number;
}

export interface ArchEdge {
  id: string;
  source: string;
  target: string;
  label?: string;
  /** Animated dashes for streaming / async flows. */
  animated?: boolean;
}

export interface ArchitectureDiagram {
  basis: Basis;
  caption: string;
  nodes: ArchNode[];
  edges: ArchEdge[];
}

/* ── Database (ER) ── */
export interface DbField {
  name: string;
  type: string;
  key?: "PK" | "FK" | "UK";
  nullable?: boolean;
  note?: string;
}

export interface DbTable {
  name: string;
  description?: string;
  fields: DbField[];
}

export interface DbRelation {
  from: string;
  to: string;
  /** Mermaid crow's-foot cardinality, e.g. "||--o{". */
  cardinality: "||--||" | "||--o{" | "||--|{" | "}o--o{" | "|o--o{";
  label: string;
}

export interface DatabaseSchema {
  basis: Basis;
  engine?: string;
  tables: DbTable[];
  relations: DbRelation[];
  constraints?: string[];
}

/* ── Workflows (Mermaid) ── */
export type WorkflowKind = "application" | "data" | "api" | "ml";

export interface Workflow {
  id: string;
  kind: WorkflowKind;
  title: string;
  basis: Basis;
  /** Mermaid source (flowchart / sequenceDiagram …). */
  mermaid: string;
  /** Plain-language walk-through shown beside the diagram. */
  steps: string[];
}

/* ── Implementation explorer ── */
export interface ImplementationDetails {
  basis: Basis;
  modules?: { name: string; responsibility: string; files?: string[] }[];
  endpoints?: { method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE"; path: string; description: string }[];
  dependencies?: { name: string; purpose: string }[];
  tests?: { name: string; scope: string }[];
}

/* ── Progress ── */
export type FeatureStatus = "completed" | "in-progress" | "planned" | "blocked" | "unverified";

export interface FeatureProgress {
  name: string;
  description: string;
  status: FeatureStatus;
  /** Commit, PR, file, demo or note backing the status. */
  evidence?: { label: string; href?: string };
  /** ISO date. */
  updatedAt?: string;
}

/* ── Decisions ── */
export interface EngineeringDecision {
  title: string;
  context: string;
  alternatives: string[];
  choice: string;
  reasoning: string;
  tradeoffs: string[];
}

/* ── Evaluation (ML) ── */
export interface EvaluationMetric {
  name: string;
  /** Display value, e.g. "0.912" or "38 ms". */
  value: string;
}

export interface CurvePoint {
  x: number;
  y: number;
}

export interface EvaluationCurve {
  kind: "roc" | "pr" | "loss";
  title: string;
  xLabel: string;
  yLabel: string;
  series: { name: string; points: CurvePoint[] }[];
  /** e.g. "AUC 0.94" */
  summary?: string;
}

export interface ModelEvaluation {
  basis: Basis;
  /** Dataset, split, protocol — required so numbers always have context. */
  context: string;
  metrics?: EvaluationMetric[];
  confusionMatrix?: { labels: string[]; values: number[][] };
  curves?: EvaluationCurve[];
  latency?: { value: string; hardware: string };
}

/* ── Assistant ── */
export interface AssistantConfig {
  suggestedQuestions: string[];
}

/* ── The record ── */
export interface CaseStudy {
  slug: string;
  overview?: CaseStudyOverview;
  implementation?: ImplementationBlock[];
  architecture?: ArchitectureDiagram;
  database?: DatabaseSchema;
  workflows?: Workflow[];
  details?: ImplementationDetails;
  progress?: FeatureProgress[];
  decisions?: EngineeringDecision[];
  evaluation?: ModelEvaluation;
  assistant?: AssistantConfig;
  links?: { label: string; href: string }[];
}

/** Generated documentation (backend: app/intelligence). Shared by the admin console and public pages. */

export type Classification = "verified" | "inferred" | "missing" | "unverifiable";
export type Confidence = "high" | "medium" | "low";

export interface DocEvidence {
  fact_id: string;
  path: string | null;
  symbol: string | null;
  start_line: number | null;
  end_line: number | null;
  cell: number | null;
  commit_sha: string | null;
  source: string;
}

export interface DocClaim {
  id?: number;
  subsection_key: string;
  kind: string;
  text: string;
  classification: Classification;
  confidence: Confidence;
  origin?: "analysis" | "llm";
  data: Record<string, unknown>;
  evidence: DocEvidence[];
}

export interface DocSection {
  key: string;
  title: string;
  status: string;
  generator?: string | null;
  reused_from_section_id?: number | null;
  warnings?: string[];
  error?: string | null;
  source_files?: number;
  claims: DocClaim[];
}

export interface DocVersionSummary {
  id: number;
  repository_id: number;
  version_number: number;
  commit_sha: string | null;
  status: "queued" | "running" | "succeeded" | "partial" | "failed";
  trigger: "manual" | "scan";
  generator: string | null;
  approval_status: "draft" | "approved" | "published" | "superseded" | "rejected";
  approved_by: string | null;
  approved_at: string | null;
  published_at: string | null;
  sections_regenerated: number;
  sections_reused: number;
  changed_files: { added: number; modified: number; removed: number; base_version: number | null; sample: string[] };
  warnings: string[];
  error: string | null;
  started_at: string | null;
  finished_at: string | null;
  created_at: string | null;
}

export interface PublishedDocumentation {
  repository: { id: number; name: string; full_name: string; html_url: string; description: string | null };
  version: { number: number; commit_sha: string | null; generator: string | null; published_at: string | null };
  sections: DocSection[];
}

/** Subsection titles, in display order (mirrors SECTIONS in documentation_generation_service.py). */
export const SUBSECTIONS: Record<string, [string, string][]> = {
  overview: [
    ["purpose", "Purpose"],
    ["problem", "Problem being solved"],
    ["core_functionality", "Core functionality"],
    ["target_users", "Target users"],
    ["capabilities", "Major capabilities"],
  ],
  architecture: [
    ["summary", "Summary"],
    ["frontend", "Frontend architecture"],
    ["backend", "Backend architecture"],
    ["database", "Database architecture"],
    ["integrations", "External integrations"],
    ["security", "Authentication and authorisation"],
    ["background", "Background processing"],
    ["infrastructure", "Infrastructure"],
  ],
  codebase: [
    ["directories", "Directory structure"],
    ["modules", "Important modules"],
    ["symbols", "Key classes and functions"],
    ["api", "API reference"],
    ["data_models", "Data models"],
    ["dependencies", "Dependencies"],
  ],
  engineering: [
    ["installation", "Installation"],
    ["configuration", "Configuration"],
    ["environment", "Environment variables"],
    ["testing", "Testing"],
    ["build", "Build"],
    ["deployment", "Deployment"],
    ["ci", "CI/CD pipelines"],
  ],
  ai_ml: [
    ["datasets", "Dataset information"],
    ["preprocessing", "Preprocessing"],
    ["features", "Feature engineering"],
    ["model_architecture", "Model architecture"],
    ["training", "Training pipeline"],
    ["evaluation", "Evaluation methodology"],
    ["inference", "Inference pipeline"],
    ["limitations", "Model limitations"],
  ],
  diagrams: [
    ["architecture", "Architecture: module dependencies and external services"],
    ["database", "Database: data model"],
    ["api_flow", "Request flow: endpoints → handlers → data"],
  ],
};

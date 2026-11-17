/* Project progress — admin (private) and public (approved-only) shapes from the backend. */

export type ProgressStatus = "completed" | "in_progress" | "planned" | "blocked" | "unable_to_verify";
export type PublicProgressStatus = ProgressStatus;
export type FeaturePriority = "critical" | "high" | "medium" | "low";

export interface RationaleItem {
  text: string;
  evidence?: string[];
}

export interface Assessment {
  id: number;
  suggested_status: ProgressStatus;
  confidence: "high" | "medium" | "low";
  signals: Record<string, unknown>;
  rationale: RationaleItem[];
  commit_sha: string | null;
  trigger: string;
  generator: string;
  affected_by: string[];
  created_at: string | null;
}

export interface Evidence {
  id: number;
  kind: string;
  reference: string;
  title: string | null;
  url: string | null;
  commit_sha: string | null;
  start_line: number | null;
  end_line: number | null;
  strength: "strong" | "supporting" | "weak";
  origin: "auto" | "admin";
  created_by: string | null;
}

export interface Feature {
  id: number;
  project_slug: string;
  repository_id: number | null;
  milestone_id: number | null;
  title: string;
  description: string | null;
  expected_outcome: string | null;
  priority: FeaturePriority;
  keywords: string[];
  related_paths: string[];
  manual_notes: string | null;
  is_public: boolean;
  position: number;
  suggested_status: ProgressStatus | null;
  suggested_at: string | null;
  approved_status: ProgressStatus | null;
  approved_at: string | null;
  approved_by: string | null;
  completed_on: string | null;
  blocked_reason: string | null;
  needs_review: boolean;
  assessment: Assessment | null;
  evidence?: Evidence[];
}

export interface Milestone {
  id: number;
  project_slug: string;
  title: string;
  description: string | null;
  target_date: string | null;
  status: "planned" | "in_progress" | "completed" | "blocked";
  completed_on: string | null;
  is_public: boolean;
  position: number;
}

export interface ApprovalRecord {
  action: string;
  previous_status: string | null;
  new_status: string | null;
  note: string | null;
  actor: string;
  assessment_id: number | null;
  created_at: string | null;
}

export interface PublicProgress {
  slug: string;
  summary: {
    total: number;
    by_status: Partial<Record<ProgressStatus, number>>;
    completed_percent: number | null;
    last_verified: string | null;
  };
  features: {
    title: string;
    description: string | null;
    expected_outcome: string | null;
    priority: FeaturePriority;
    status: ProgressStatus;
    completed_on: string | null;
    milestone_id: number | null;
    verified_at: string | null;
    evidence: { kind: string; title: string | null; url: string | null }[];
  }[];
  milestones: {
    id: number;
    title: string;
    description: string | null;
    status: Milestone["status"];
    target_date: string | null;
    completed_on: string | null;
  }[];
}

/* ── Activity dashboard ── */

export interface ActivityEventRow {
  id: number;
  type: string;
  repository_id: number;
  repository: string;
  title: string | null;
  state: string | null;
  occurred_at: string | null;
  url: string | null;
  commit_sha: string | null;
  branch: string | null;
  actor: string | null;
  changed_files: number;
  source: string;
}

export interface ActivitySummary {
  source: "github";
  range: { from: string; to: string };
  filters: { repository_id: number | null; types: string[] };
  calendar: { weeks: { date: string; count: number }[][]; total: number };
  totals: { events: number; by_type: Record<string, number>; active_days: number };
  weekly: { week: string; counts: Record<string, number>; total: number }[];
  monthly: { month: string; counts: Record<string, number>; total: number }[];
  repositories: { id: number; name: string; events: number; last_sync: string | null; sync_warnings: string[] }[];
  recent: ActivityEventRow[];
  sync: {
    repository_id: number;
    last_incremental_at: string | null;
    last_full_at: string | null;
    last_error: string | null;
    warnings: string[];
  }[];
}

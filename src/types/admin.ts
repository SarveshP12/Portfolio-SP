/** Shapes returned by the private backend (see backend/app/api/serializers.py). */

export type Role = "admin" | "viewer";
export type SyncStatus = "never" | "queued" | "running" | "succeeded" | "failed";
export type ScanStatus = "queued" | "running" | "succeeded" | "failed";
export type ConnectionStatus = "connected" | "inaccessible" | "disconnected";

export interface Integration {
  github_login: string;
  status: "active" | "disconnected" | "error";
  has_credentials: boolean;
  scopes: string | null;
  token_expires_at: string | null;
  connected_at: string | null;
  disconnected_at: string | null;
  last_error: string | null;
  last_error_at: string | null;
}

export interface Me {
  user: { github_user_id: number; github_login: string };
  role: Role;
  integration: Integration | null;
}

export interface RemoteRepository {
  github_repo_id: number;
  full_name: string;
  name: string;
  owner_login: string;
  description: string | null;
  html_url: string;
  visibility: string;
  is_private: boolean;
  is_fork: boolean;
  is_archived: boolean;
  default_branch: string | null;
  language: string | null;
  topics: string[];
  stargazers_count: number;
  forks_count: number;
  pushed_at: string | null;
  updated_at: string | null;
  imported_repository_id: number | null;
}

export interface Repository {
  id: number;
  github_repo_id: number;
  full_name: string;
  name: string;
  owner_login: string;
  description: string | null;
  html_url: string;
  visibility: string;
  is_private: boolean;
  is_fork: boolean;
  is_archived: boolean;
  default_branch: string | null;
  primary_language: string | null;
  topics: string[];
  stargazers_count: number;
  forks_count: number;
  pushed_at: string | null;
  github_updated_at: string | null;
  tracking_enabled: boolean;
  /** Shown on the public homepage (only ever honoured when portfolio_eligible). */
  show_on_portfolio: boolean;
  /** Public on GitHub — private repositories are never shown publicly. */
  portfolio_eligible: boolean;
  connection_status: ConnectionStatus;
  sync_status: SyncStatus;
  last_sync_error: string | null;
  last_synced_at: string | null;
  last_successful_sync_at: string | null;
  imported_at: string | null;
}

export interface Scan {
  id: number;
  trigger: "import" | "manual" | "webhook";
  status: ScanStatus;
  branch: string | null;
  commit_sha: string | null;
  files_total: number;
  files_recorded: number;
  files_inspected: number;
  files_excluded: number;
  bytes_fetched: number;
  tree_truncated: boolean;
  limits_hit: string[];
  warnings: string[];
  error: string | null;
  started_at: string | null;
  finished_at: string | null;
  created_at: string | null;
}

export interface Evidence {
  path: string;
  via: string;
}

export interface TechnologyFinding {
  name: string;
  category: string;
  evidence: Evidence[];
}

export interface ApiEntryPoint {
  kind: string;
  framework: string;
  method: string;
  path: string;
  file: string;
  line: number | null;
  handler?: string;
  detected_by: string;
}

export interface AppEntryPoint {
  kind: string;
  file: string;
  detail: string;
  line: number | null;
  detected_by: string;
}

export interface RepositoryProfile {
  version: number;
  commit_sha: string | null;
  summary: {
    files_total: number;
    by_category: Record<string, number>;
    top_level: string[];
    manifests: string[];
    next_pages: number;
  };
  languages: { name: string; bytes: number | null; percentage: number | null; files: number; source: string }[];
  technologies: TechnologyFinding[];
  api_entry_points: ApiEntryPoint[];
  app_entry_points: AppEntryPoint[];
  api_definitions: string[];
  database: { migrations: { directory: string; files: number }[]; schemas: string[] };
  tests: { files: number; directories: string[]; frameworks: string[] };
  ci: { path: string; name: string; triggers: string[]; jobs: string[]; note?: string }[];
  deployment: { path: string; base_images?: string[] }[];
  documentation: { readme: string | null; files: number };
  notes: string[];
}

export interface RepositoryDetail {
  repository: Repository;
  metadata: {
    homepage: string | null;
    license: string | null;
    size_kb: number | null;
    head_commit_sha: string | null;
    tags: { name: string; sha: string | null }[];
    releases: { name: string | null; tag: string | null; published_at: string | null; prerelease: boolean; draft: boolean; url: string | null }[];
    contributors: { login: string; contributions: number; type: string }[];
    readme_path: string | null;
    readme_excerpt: string | null;
  } | null;
  profile: RepositoryProfile | null;
  branches: { name: string; commit_sha: string | null; is_default: boolean; is_protected: boolean }[];
  branch_count: number;
  languages: { language: string; bytes: number; percentage: number }[];
  latest_scan: Scan | null;
}

export interface TreeListing {
  path: string;
  directories: { path: string; name: string; file_count: number }[];
  files: {
    path: string;
    name: string;
    size_bytes: number;
    category: string;
    language: string | null;
    is_excluded: boolean;
    exclusion_reason: string | null;
    inspected: boolean;
  }[];
}

export interface Dependency {
  ecosystem: string;
  name: string;
  version_spec: string | null;
  manifest_path: string;
  dependency_type: string;
}

/** GET /webhooks/deliveries — recent GitHub webhook deliveries (no payloads are stored). */
export interface WebhookDelivery {
  delivery_id: string;
  event: string;
  action: string | null;
  repository: string | null;
  outcome: string | null;
  failed: boolean;
  received_at: string | null;
}

/** A LinkedIn / Medium post entered in /admin/writing (backend `writing_entries`). */
export interface WritingEntry {
  id: number;
  platform: "linkedin" | "medium";
  url: string;
  title: string;
  excerpt: string;
  category: "ai" | "ml" | "cv" | "software" | "research" | "personal";
  tags: string[];
  published_on: string;
  cover_image_url: string | null;
  reading_minutes: number | null;
  featured: boolean;
  is_visible: boolean;
  created_at: string | null;
  updated_at: string | null;
}

export type WritingEntryInput = Omit<WritingEntry, "id" | "created_at" | "updated_at">;

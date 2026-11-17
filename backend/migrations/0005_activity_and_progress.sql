-- 0005 — Engineering activity ingestion and evidence-based project progress.

-- New job types for the durable queue.
ALTER TABLE jobs DROP CONSTRAINT IF EXISTS jobs_type_check;
ALTER TABLE jobs ADD CONSTRAINT jobs_type_check CHECK (job_type IN ('scan', 'documentation', 'activity', 'progress'));

-- ---------------------------------------------------------------------------
-- GitHub activity (authorised, read-only ingestion)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS github_activity (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    repository_id   BIGINT      NOT NULL REFERENCES github_repositories (id) ON DELETE CASCADE,
    activity_type   TEXT        NOT NULL CONSTRAINT github_activity_type_check CHECK (activity_type IN (
                        'commit', 'pull_request', 'pull_request_merged', 'issue', 'release', 'branch_update',
                        'workflow_run')),
    external_id     TEXT        NOT NULL,
    occurred_at     TIMESTAMPTZ NOT NULL,
    actor_login     TEXT,
    title           TEXT,
    url             TEXT,
    commit_sha      VARCHAR(64),
    branch          TEXT,
    state           TEXT,
    changed_files   JSONB       NOT NULL DEFAULT '[]'::jsonb,
    additions       INTEGER,
    deletions       INTEGER,
    data            JSONB       NOT NULL DEFAULT '{}'::jsonb,
    source          TEXT        NOT NULL DEFAULT 'api' CONSTRAINT github_activity_source_check CHECK (source IN ('api', 'webhook')),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT github_activity_unique_key UNIQUE (repository_id, activity_type, external_id)
);
CREATE INDEX IF NOT EXISTS github_activity_repo_time_idx ON github_activity (repository_id, occurred_at DESC);
CREATE INDEX IF NOT EXISTS github_activity_time_idx ON github_activity (occurred_at DESC);
CREATE INDEX IF NOT EXISTS github_activity_type_time_idx ON github_activity (activity_type, occurred_at DESC);
CREATE INDEX IF NOT EXISTS github_activity_sha_idx ON github_activity (commit_sha) WHERE commit_sha IS NOT NULL;

CREATE TABLE IF NOT EXISTS activity_sync_state (
    repository_id         BIGINT      PRIMARY KEY REFERENCES github_repositories (id) ON DELETE CASCADE,
    cursors               JSONB       NOT NULL DEFAULT '{}'::jsonb,
    last_incremental_at   TIMESTAMPTZ,
    last_full_at          TIMESTAMPTZ,
    last_head_sha         VARCHAR(64),
    last_error            TEXT,
    warnings              JSONB       NOT NULL DEFAULT '[]'::jsonb,
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------------
-- Projects: milestones, features, evidence, assessments, approvals
-- project_slug identifies a portfolio project (hand-written case study slug or "github-<id>").
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS project_milestones (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    project_slug    TEXT        NOT NULL CONSTRAINT project_milestones_slug_check CHECK (project_slug ~ '^[a-z0-9][a-z0-9-]{0,99}$'),
    title           TEXT        NOT NULL CONSTRAINT project_milestones_title_check CHECK (length(title) BETWEEN 1 AND 200),
    description     TEXT,
    target_date     DATE,
    status          TEXT        NOT NULL DEFAULT 'planned'
                    CONSTRAINT project_milestones_status_check CHECK (status IN ('planned', 'in_progress', 'completed', 'blocked')),
    completed_on    DATE,
    is_public       BOOLEAN     NOT NULL DEFAULT true,
    position        INTEGER     NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS project_milestones_slug_idx ON project_milestones (project_slug, position);

CREATE TABLE IF NOT EXISTS project_features (
    id                 BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    project_slug       TEXT        NOT NULL CONSTRAINT project_features_slug_check CHECK (project_slug ~ '^[a-z0-9][a-z0-9-]{0,99}$'),
    repository_id      BIGINT      REFERENCES github_repositories (id) ON DELETE SET NULL,
    milestone_id       BIGINT      REFERENCES project_milestones (id) ON DELETE SET NULL,
    title              TEXT        NOT NULL CONSTRAINT project_features_title_check CHECK (length(title) BETWEEN 1 AND 200),
    description        TEXT,
    expected_outcome   TEXT,
    priority           TEXT        NOT NULL DEFAULT 'medium'
                       CONSTRAINT project_features_priority_check CHECK (priority IN ('critical', 'high', 'medium', 'low')),
    keywords           JSONB       NOT NULL DEFAULT '[]'::jsonb,
    related_paths      JSONB       NOT NULL DEFAULT '[]'::jsonb,
    manual_notes       TEXT,
    position           INTEGER     NOT NULL DEFAULT 0,
    is_public          BOOLEAN     NOT NULL DEFAULT true,
    -- Machine suggestion and human decision are stored separately.
    suggested_status   TEXT        CONSTRAINT project_features_suggested_check CHECK (suggested_status IS NULL OR suggested_status IN (
                           'completed', 'in_progress', 'planned', 'blocked', 'unable_to_verify')),
    suggested_at       TIMESTAMPTZ,
    approved_status    TEXT        CONSTRAINT project_features_approved_check CHECK (approved_status IS NULL OR approved_status IN (
                           'completed', 'in_progress', 'planned', 'blocked', 'unable_to_verify')),
    approved_at        TIMESTAMPTZ,
    approved_by        TEXT,
    completed_on       DATE,
    blocked_reason     TEXT,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT project_features_blocked_reason CHECK (approved_status IS DISTINCT FROM 'blocked' OR blocked_reason IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS project_features_slug_idx ON project_features (project_slug, position);
CREATE INDEX IF NOT EXISTS project_features_repo_idx ON project_features (repository_id);

CREATE TABLE IF NOT EXISTS progress_assessments (
    id                BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    feature_id        BIGINT      NOT NULL REFERENCES project_features (id) ON DELETE CASCADE,
    repository_id     BIGINT      REFERENCES github_repositories (id) ON DELETE SET NULL,
    commit_sha        VARCHAR(64),
    analysis_id       BIGINT      REFERENCES code_analyses (id) ON DELETE SET NULL,
    suggested_status  TEXT        NOT NULL CONSTRAINT progress_assessments_status_check CHECK (suggested_status IN (
                          'completed', 'in_progress', 'planned', 'blocked', 'unable_to_verify')),
    confidence        TEXT        NOT NULL CONSTRAINT progress_assessments_confidence_check CHECK (confidence IN ('high', 'medium', 'low')),
    signals           JSONB       NOT NULL DEFAULT '{}'::jsonb,
    rationale         JSONB       NOT NULL DEFAULT '[]'::jsonb,
    trigger           TEXT        NOT NULL CONSTRAINT progress_assessments_trigger_check CHECK (trigger IN ('manual', 'webhook', 'scheduled', 'scan')),
    generator         TEXT        NOT NULL,
    affected_by       JSONB       NOT NULL DEFAULT '[]'::jsonb,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS progress_assessments_feature_idx ON progress_assessments (feature_id, created_at DESC);

CREATE TABLE IF NOT EXISTS feature_evidence (
    id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    feature_id       BIGINT      NOT NULL REFERENCES project_features (id) ON DELETE CASCADE,
    assessment_id    BIGINT      REFERENCES progress_assessments (id) ON DELETE CASCADE,
    kind             TEXT        NOT NULL CONSTRAINT feature_evidence_kind_check CHECK (kind IN (
                         'file', 'symbol', 'endpoint', 'entity', 'test', 'commit', 'pull_request', 'issue',
                         'workflow_run', 'release', 'manual')),
    reference        TEXT        NOT NULL,
    title            TEXT,
    url              TEXT,
    commit_sha       VARCHAR(64),
    start_line       INTEGER,
    end_line         INTEGER,
    strength         TEXT        NOT NULL DEFAULT 'supporting'
                     CONSTRAINT feature_evidence_strength_check CHECK (strength IN ('strong', 'supporting', 'weak')),
    origin           TEXT        NOT NULL CONSTRAINT feature_evidence_origin_check CHECK (origin IN ('auto', 'admin')),
    data             JSONB       NOT NULL DEFAULT '{}'::jsonb,
    created_by       TEXT,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS feature_evidence_feature_idx ON feature_evidence (feature_id, origin, kind);

-- Append-only audit of every human decision.
CREATE TABLE IF NOT EXISTS progress_approval_records (
    id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    feature_id       BIGINT      NOT NULL REFERENCES project_features (id) ON DELETE CASCADE,
    assessment_id    BIGINT      REFERENCES progress_assessments (id) ON DELETE SET NULL,
    action           TEXT        NOT NULL CONSTRAINT progress_approval_action_check CHECK (action IN (
                         'accept', 'override', 'block', 'unblock', 'note', 'evidence', 'completion_date')),
    previous_status  TEXT,
    new_status       TEXT,
    note             TEXT,
    actor            TEXT        NOT NULL,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS progress_approval_feature_idx ON progress_approval_records (feature_id, created_at DESC);

DO $$
DECLARE t TEXT;
BEGIN
    FOREACH t IN ARRAY ARRAY['github_activity', 'activity_sync_state', 'project_milestones', 'project_features',
                             'progress_assessments', 'feature_evidence', 'progress_approval_records'] LOOP
        EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
            EXECUTE format('REVOKE ALL ON TABLE %I FROM anon', t);
        END IF;
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
            EXECUTE format('REVOKE ALL ON TABLE %I FROM authenticated', t);
        END IF;
    END LOOP;
END;
$$;

-- Scheduled scans (periodic synchronisation) are a new scan trigger.
ALTER TABLE repository_scans DROP CONSTRAINT IF EXISTS repository_scans_trigger_check;
ALTER TABLE repository_scans ADD CONSTRAINT repository_scans_trigger_check
    CHECK (trigger IN ('import', 'manual', 'webhook', 'scheduled'));

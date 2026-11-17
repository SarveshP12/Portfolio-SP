-- 0004 — Durable background jobs, versioned knowledge graphs and resolved call sites.

-- ---------------------------------------------------------------------------
-- Jobs: a PostgreSQL-backed durable queue (claimed with FOR UPDATE SKIP LOCKED).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS jobs (
    id                BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    job_type          TEXT        NOT NULL CONSTRAINT jobs_type_check CHECK (job_type IN ('scan', 'documentation')),
    repository_id     BIGINT      REFERENCES github_repositories (id) ON DELETE CASCADE,
    status            TEXT        NOT NULL DEFAULT 'queued'
                      CONSTRAINT jobs_status_check CHECK (status IN ('queued', 'running', 'completed', 'failed', 'cancelled', 'retrying')),
    stage             TEXT,
    priority          INTEGER     NOT NULL DEFAULT 100,
    payload           JSONB       NOT NULL DEFAULT '{}'::jsonb,
    checkpoint        JSONB       NOT NULL DEFAULT '{}'::jsonb,
    result            JSONB       NOT NULL DEFAULT '{}'::jsonb,
    files_processed   INTEGER     NOT NULL DEFAULT 0,
    files_total       INTEGER,
    attempts          INTEGER     NOT NULL DEFAULT 0,
    max_attempts      INTEGER     NOT NULL DEFAULT 3,
    run_after         TIMESTAMPTZ NOT NULL DEFAULT now(),
    timeout_seconds   INTEGER     NOT NULL DEFAULT 3600,
    cancel_requested  BOOLEAN     NOT NULL DEFAULT false,
    worker_id         TEXT,
    heartbeat_at      TIMESTAMPTZ,
    peak_memory_mb    NUMERIC(10, 1),
    error             TEXT,
    error_detail      TEXT,
    idempotency_key   TEXT,
    created_by        TEXT,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    started_at        TIMESTAMPTZ,
    finished_at       TIMESTAMPTZ,
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT jobs_attempts_check CHECK (attempts >= 0 AND max_attempts >= 1),
    CONSTRAINT jobs_progress_check CHECK (files_processed >= 0 AND (files_total IS NULL OR files_total >= 0))
);
CREATE INDEX IF NOT EXISTS jobs_claim_idx ON jobs (status, run_after, priority, id)
    WHERE status IN ('queued', 'retrying');
CREATE INDEX IF NOT EXISTS jobs_running_idx ON jobs (heartbeat_at) WHERE status = 'running';
CREATE INDEX IF NOT EXISTS jobs_repo_created_idx ON jobs (repository_id, created_at);
-- Idempotency: at most one active job per key (e.g. "scan:42").
CREATE UNIQUE INDEX IF NOT EXISTS jobs_active_idempotency_idx ON jobs (idempotency_key)
    WHERE status IN ('queued', 'running', 'retrying');

CREATE TABLE IF NOT EXISTS job_events (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    job_id      BIGINT      NOT NULL REFERENCES jobs (id) ON DELETE CASCADE,
    level       TEXT        NOT NULL DEFAULT 'info' CONSTRAINT job_events_level_check CHECK (level IN ('info', 'warning', 'error')),
    stage       TEXT,
    message     TEXT        NOT NULL,
    data        JSONB       NOT NULL DEFAULT '{}'::jsonb,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS job_events_job_idx ON job_events (job_id, id);

-- ---------------------------------------------------------------------------
-- Versioned knowledge graphs. A graph version wraps one code analysis
-- (repository + commit). Older versions are retained by default.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS graph_versions (
    id                BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    repository_id     BIGINT      NOT NULL REFERENCES github_repositories (id) ON DELETE CASCADE,
    analysis_id       BIGINT      NOT NULL UNIQUE REFERENCES code_analyses (id) ON DELETE CASCADE,
    base_version_id   BIGINT      REFERENCES graph_versions (id) ON DELETE SET NULL,
    version_number    INTEGER     NOT NULL,
    commit_sha        VARCHAR(64) NOT NULL,
    analysis_version  INTEGER     NOT NULL,
    node_count        INTEGER     NOT NULL DEFAULT 0,
    edge_count        INTEGER     NOT NULL DEFAULT 0,
    call_site_count   INTEGER     NOT NULL DEFAULT 0,
    unresolved_calls  INTEGER     NOT NULL DEFAULT 0,
    diff_summary      JSONB       NOT NULL DEFAULT '{}'::jsonb,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT graph_versions_repo_number_key UNIQUE (repository_id, version_number)
);

ALTER TABLE graph_nodes ADD COLUMN IF NOT EXISTS content_hash VARCHAR(64);
ALTER TABLE graph_edges ADD COLUMN IF NOT EXISTS edge_key TEXT;
ALTER TABLE graph_edges ADD COLUMN IF NOT EXISTS confidence TEXT;
ALTER TABLE graph_edges ADD COLUMN IF NOT EXISTS resolution TEXT;
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'graph_edges_confidence_check') THEN
        ALTER TABLE graph_edges ADD CONSTRAINT graph_edges_confidence_check
            CHECK (confidence IS NULL OR confidence IN ('high', 'medium', 'unresolved'));
    END IF;
END;
$$;
CREATE INDEX IF NOT EXISTS graph_nodes_analysis_key_idx ON graph_nodes (analysis_id, node_key);
CREATE INDEX IF NOT EXISTS graph_edges_analysis_key_idx ON graph_edges (analysis_id, edge_key);

CREATE TABLE IF NOT EXISTS graph_changes (
    id                BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    graph_version_id  BIGINT  NOT NULL REFERENCES graph_versions (id) ON DELETE CASCADE,
    element           TEXT    NOT NULL CONSTRAINT graph_changes_element_check CHECK (element IN ('node', 'edge')),
    change            TEXT    NOT NULL CONSTRAINT graph_changes_change_check CHECK (change IN ('added', 'modified', 'removed')),
    key               TEXT    NOT NULL,
    kind              TEXT    NOT NULL,
    name              TEXT,
    file_path         TEXT
);
CREATE INDEX IF NOT EXISTS graph_changes_version_idx ON graph_changes (graph_version_id, element, change);

-- Every call expression found by the parsers, resolved or not.
CREATE TABLE IF NOT EXISTS call_sites (
    id                 BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    analysis_id        BIGINT  NOT NULL REFERENCES code_analyses (id) ON DELETE CASCADE,
    repository_id      BIGINT  NOT NULL REFERENCES github_repositories (id) ON DELETE CASCADE,
    caller_node_id     BIGINT  REFERENCES graph_nodes (id) ON DELETE CASCADE,
    callee_node_id     BIGINT  REFERENCES graph_nodes (id) ON DELETE SET NULL,
    caller_symbol      TEXT    NOT NULL,
    callee_expression  TEXT    NOT NULL,
    callee_symbol      TEXT,
    file_path          TEXT    NOT NULL,
    line               INTEGER,
    resolution         TEXT    NOT NULL,
    confidence         TEXT    NOT NULL CONSTRAINT call_sites_confidence_check CHECK (confidence IN ('high', 'medium', 'unresolved')),
    reason             TEXT,
    analysis_version   INTEGER NOT NULL,
    -- A resolved call must name its target; an unresolved one must say why.
    CONSTRAINT call_sites_resolution_check CHECK (
        (confidence = 'unresolved' AND reason IS NOT NULL) OR (confidence <> 'unresolved' AND callee_symbol IS NOT NULL)
    )
);
CREATE INDEX IF NOT EXISTS call_sites_analysis_idx ON call_sites (analysis_id, confidence);
CREATE INDEX IF NOT EXISTS ix_call_sites_caller ON call_sites (caller_node_id);
CREATE INDEX IF NOT EXISTS ix_call_sites_callee ON call_sites (callee_node_id);
CREATE INDEX IF NOT EXISTS ix_call_sites_repository_id ON call_sites (repository_id);

ALTER TABLE documentation_versions ADD COLUMN IF NOT EXISTS graph_version_id BIGINT
    REFERENCES graph_versions (id) ON DELETE SET NULL;

DO $$
DECLARE t TEXT;
BEGIN
    FOREACH t IN ARRAY ARRAY['jobs', 'job_events', 'graph_versions', 'graph_changes', 'call_sites'] LOOP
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

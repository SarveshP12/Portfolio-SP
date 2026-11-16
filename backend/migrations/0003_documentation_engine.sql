-- 0003 — Repository analysis, codebase knowledge graph and versioned documentation.
-- No repository source text is stored: code_files keeps only extracted symbols.

CREATE TABLE IF NOT EXISTS code_analyses (
    id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    repository_id    BIGINT      NOT NULL REFERENCES github_repositories (id) ON DELETE CASCADE,
    scan_id          BIGINT      REFERENCES repository_scans (id) ON DELETE SET NULL,
    commit_sha       VARCHAR(64) NOT NULL,
    status           TEXT        NOT NULL DEFAULT 'running'
                     CONSTRAINT code_analyses_status_check CHECK (status IN ('running', 'succeeded', 'failed')),
    files_considered INTEGER     NOT NULL DEFAULT 0,
    files_analysed   INTEGER     NOT NULL DEFAULT 0,
    files_reused     INTEGER     NOT NULL DEFAULT 0,
    files_failed     INTEGER     NOT NULL DEFAULT 0,
    bytes_fetched    BIGINT      NOT NULL DEFAULT 0,
    limits_hit       JSONB       NOT NULL DEFAULT '[]'::jsonb,
    warnings         JSONB       NOT NULL DEFAULT '[]'::jsonb,
    stats            JSONB       NOT NULL DEFAULT '{}'::jsonb,
    file_manifest    JSONB       NOT NULL DEFAULT '{}'::jsonb,
    error            TEXT,
    started_at       TIMESTAMPTZ,
    finished_at      TIMESTAMPTZ,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS code_analyses_repo_created_idx ON code_analyses (repository_id, created_at);

CREATE TABLE IF NOT EXISTS code_files (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    repository_id   BIGINT      NOT NULL REFERENCES github_repositories (id) ON DELETE CASCADE,
    path            TEXT        NOT NULL,
    blob_sha        VARCHAR(64) NOT NULL,
    language        TEXT,
    parser          TEXT        NOT NULL,
    parser_version  INTEGER     NOT NULL,
    size_bytes      BIGINT      NOT NULL DEFAULT 0,
    line_count      INTEGER     NOT NULL DEFAULT 0,
    analysis        JSONB       NOT NULL DEFAULT '{}'::jsonb,
    error           TEXT,
    analysed_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT code_files_repo_path_key UNIQUE (repository_id, path)
);
CREATE INDEX IF NOT EXISTS ix_code_files_repository_id ON code_files (repository_id);

CREATE TABLE IF NOT EXISTS graph_nodes (
    id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    analysis_id    BIGINT  NOT NULL REFERENCES code_analyses (id) ON DELETE CASCADE,
    repository_id  BIGINT  NOT NULL REFERENCES github_repositories (id) ON DELETE CASCADE,
    node_key       TEXT    NOT NULL,
    kind           TEXT    NOT NULL CONSTRAINT graph_nodes_kind_check CHECK (kind IN (
                       'module', 'file', 'class', 'function', 'method', 'component', 'endpoint', 'entity',
                       'dependency', 'external_service')),
    name           TEXT    NOT NULL,
    file_path      TEXT,
    start_line     INTEGER,
    end_line       INTEGER,
    properties     JSONB   NOT NULL DEFAULT '{}'::jsonb,
    CONSTRAINT graph_nodes_analysis_key UNIQUE (analysis_id, node_key)
);
CREATE INDEX IF NOT EXISTS graph_nodes_analysis_kind_idx ON graph_nodes (analysis_id, kind);
CREATE INDEX IF NOT EXISTS ix_graph_nodes_repository_id ON graph_nodes (repository_id);

CREATE TABLE IF NOT EXISTS graph_edges (
    id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    analysis_id    BIGINT  NOT NULL REFERENCES code_analyses (id) ON DELETE CASCADE,
    repository_id  BIGINT  NOT NULL REFERENCES github_repositories (id) ON DELETE CASCADE,
    source_id      BIGINT  NOT NULL REFERENCES graph_nodes (id) ON DELETE CASCADE,
    target_id      BIGINT  NOT NULL REFERENCES graph_nodes (id) ON DELETE CASCADE,
    kind           TEXT    NOT NULL CONSTRAINT graph_edges_kind_check CHECK (kind IN (
                       'contains', 'imports', 'calls', 'depends_on', 'exposes', 'reads_from', 'writes_to',
                       'inherits_from')),
    file_path      TEXT,
    line           INTEGER,
    properties     JSONB   NOT NULL DEFAULT '{}'::jsonb
);
CREATE INDEX IF NOT EXISTS graph_edges_analysis_kind_idx ON graph_edges (analysis_id, kind);
CREATE INDEX IF NOT EXISTS ix_graph_edges_source_id ON graph_edges (source_id);
CREATE INDEX IF NOT EXISTS ix_graph_edges_target_id ON graph_edges (target_id);
CREATE INDEX IF NOT EXISTS ix_graph_edges_repository_id ON graph_edges (repository_id);

CREATE TABLE IF NOT EXISTS documentation_versions (
    id                    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    repository_id         BIGINT      NOT NULL REFERENCES github_repositories (id) ON DELETE CASCADE,
    analysis_id           BIGINT      REFERENCES code_analyses (id) ON DELETE SET NULL,
    base_version_id       BIGINT      REFERENCES documentation_versions (id) ON DELETE SET NULL,
    version_number        INTEGER     NOT NULL,
    commit_sha            VARCHAR(64),
    status                TEXT        NOT NULL DEFAULT 'queued'
                          CONSTRAINT documentation_versions_status_check CHECK (status IN ('queued', 'running', 'succeeded', 'partial', 'failed')),
    trigger               TEXT        NOT NULL
                          CONSTRAINT documentation_versions_trigger_check CHECK (trigger IN ('manual', 'scan')),
    generator             TEXT,
    changed_files         JSONB       NOT NULL DEFAULT '{}'::jsonb,
    sections_regenerated  INTEGER     NOT NULL DEFAULT 0,
    sections_reused       INTEGER     NOT NULL DEFAULT 0,
    approval_status       TEXT        NOT NULL DEFAULT 'draft'
                          CONSTRAINT documentation_versions_approval_check CHECK (approval_status IN ('draft', 'approved', 'published', 'superseded', 'rejected')),
    approved_by           TEXT,
    approved_at           TIMESTAMPTZ,
    published_at          TIMESTAMPTZ,
    markdown              TEXT,
    warnings              JSONB       NOT NULL DEFAULT '[]'::jsonb,
    error                 TEXT,
    started_at            TIMESTAMPTZ,
    finished_at           TIMESTAMPTZ,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT documentation_versions_repo_number_key UNIQUE (repository_id, version_number)
);
CREATE UNIQUE INDEX IF NOT EXISTS documentation_versions_one_active_idx
    ON documentation_versions (repository_id) WHERE status IN ('queued', 'running');
CREATE UNIQUE INDEX IF NOT EXISTS documentation_versions_one_published_idx
    ON documentation_versions (repository_id) WHERE approval_status = 'published';

CREATE TABLE IF NOT EXISTS documentation_sections (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    version_id      BIGINT      NOT NULL REFERENCES documentation_versions (id) ON DELETE CASCADE,
    section_key     TEXT        NOT NULL,
    title           TEXT        NOT NULL,
    position        INTEGER     NOT NULL DEFAULT 0,
    status          TEXT        NOT NULL
                    CONSTRAINT documentation_sections_status_check CHECK (status IN ('succeeded', 'partial', 'failed', 'reused', 'skipped')),
    generator       TEXT,
    input_hash      VARCHAR(64),
    source_files    JSONB       NOT NULL DEFAULT '[]'::jsonb,
    reused_from_id  BIGINT      REFERENCES documentation_sections (id) ON DELETE SET NULL,
    warnings        JSONB       NOT NULL DEFAULT '[]'::jsonb,
    error           TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT documentation_sections_version_key UNIQUE (version_id, section_key)
);

CREATE TABLE IF NOT EXISTS documentation_claims (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    section_id      BIGINT      NOT NULL REFERENCES documentation_sections (id) ON DELETE CASCADE,
    subsection_key  TEXT        NOT NULL,
    position        INTEGER     NOT NULL DEFAULT 0,
    kind            TEXT        NOT NULL DEFAULT 'statement',
    text            TEXT        NOT NULL,
    classification  TEXT        NOT NULL
                    CONSTRAINT documentation_claims_classification_check CHECK (classification IN ('verified', 'inferred', 'missing', 'unverifiable')),
    confidence      TEXT        NOT NULL
                    CONSTRAINT documentation_claims_confidence_check CHECK (confidence IN ('high', 'medium', 'low')),
    origin          TEXT        NOT NULL DEFAULT 'analysis'
                    CONSTRAINT documentation_claims_origin_check CHECK (origin IN ('analysis', 'llm')),
    data            JSONB       NOT NULL DEFAULT '{}'::jsonb,
    evidence        JSONB       NOT NULL DEFAULT '[]'::jsonb,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- Verified or inferred claims must carry evidence.
    CONSTRAINT documentation_claims_evidence_check CHECK (
        classification IN ('missing', 'unverifiable') OR jsonb_array_length(evidence) > 0
    )
);
CREATE INDEX IF NOT EXISTS documentation_claims_section_idx ON documentation_claims (section_id, subsection_key, position);

DO $$
DECLARE t TEXT;
BEGIN
    FOREACH t IN ARRAY ARRAY['code_analyses', 'code_files', 'graph_nodes', 'graph_edges', 'documentation_versions',
                             'documentation_sections', 'documentation_claims'] LOOP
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

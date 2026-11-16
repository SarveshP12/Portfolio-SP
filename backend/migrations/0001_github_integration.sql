-- 0001 — GitHub integration and repository intelligence foundation.
-- Target: Supabase PostgreSQL (plain PostgreSQL 14+ also works).
-- Applied by `python -m app.migrate`, or paste into the Supabase SQL editor.

CREATE TABLE IF NOT EXISTS admin_sessions (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    token_hash      VARCHAR(64) NOT NULL UNIQUE,
    github_user_id  BIGINT      NOT NULL,
    github_login    TEXT        NOT NULL,
    role            TEXT        NOT NULL CONSTRAINT admin_sessions_role_check CHECK (role IN ('admin', 'viewer')),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at      TIMESTAMPTZ NOT NULL,
    revoked_at      TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS ix_admin_sessions_github_user_id ON admin_sessions (github_user_id);

CREATE TABLE IF NOT EXISTS github_integrations (
    id                        BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    github_user_id            BIGINT      NOT NULL UNIQUE,
    github_login              TEXT        NOT NULL,
    status                    TEXT        NOT NULL DEFAULT 'active'
                              CONSTRAINT github_integrations_status_check CHECK (status IN ('active', 'disconnected', 'error')),
    access_token_encrypted    BYTEA,
    refresh_token_encrypted   BYTEA,
    token_expires_at          TIMESTAMPTZ,
    refresh_token_expires_at  TIMESTAMPTZ,
    scopes                    TEXT,
    last_error                TEXT,
    last_error_at             TIMESTAMPTZ,
    connected_at              TIMESTAMPTZ,
    disconnected_at           TIMESTAMPTZ,
    created_at                TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at                TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- A disconnected integration must not retain credentials.
    CONSTRAINT github_integrations_disconnected_no_tokens CHECK (
        status <> 'disconnected' OR (access_token_encrypted IS NULL AND refresh_token_encrypted IS NULL)
    )
);

CREATE TABLE IF NOT EXISTS github_repositories (
    id                        BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    integration_id            BIGINT      NOT NULL REFERENCES github_integrations (id) ON DELETE CASCADE,
    github_repo_id            BIGINT      NOT NULL,
    owner_login               TEXT        NOT NULL,
    name                      TEXT        NOT NULL,
    full_name                 TEXT        NOT NULL,
    description               TEXT,
    html_url                  TEXT        NOT NULL,
    visibility                TEXT        NOT NULL
                              CONSTRAINT github_repositories_visibility_check CHECK (visibility IN ('public', 'private', 'internal')),
    is_private                BOOLEAN     NOT NULL DEFAULT false,
    is_fork                   BOOLEAN     NOT NULL DEFAULT false,
    is_archived               BOOLEAN     NOT NULL DEFAULT false,
    default_branch            TEXT,
    primary_language          TEXT,
    topics                    JSONB       NOT NULL DEFAULT '[]'::jsonb,
    stargazers_count          INTEGER     NOT NULL DEFAULT 0,
    forks_count               INTEGER     NOT NULL DEFAULT 0,
    pushed_at                 TIMESTAMPTZ,
    github_updated_at         TIMESTAMPTZ,
    tracking_enabled          BOOLEAN     NOT NULL DEFAULT true,
    connection_status         TEXT        NOT NULL DEFAULT 'connected'
                              CONSTRAINT github_repositories_connection_check CHECK (connection_status IN ('connected', 'inaccessible', 'disconnected')),
    sync_status               TEXT        NOT NULL DEFAULT 'never'
                              CONSTRAINT github_repositories_sync_check CHECK (sync_status IN ('never', 'queued', 'running', 'succeeded', 'failed')),
    last_sync_error           TEXT,
    last_synced_at            TIMESTAMPTZ,
    last_successful_sync_at   TIMESTAMPTZ,
    imported_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_at                TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at                TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT github_repositories_integration_repo_key UNIQUE (integration_id, github_repo_id),
    CONSTRAINT github_repositories_counts_check CHECK (stargazers_count >= 0 AND forks_count >= 0)
);
CREATE INDEX IF NOT EXISTS ix_github_repositories_integration_id ON github_repositories (integration_id);
CREATE INDEX IF NOT EXISTS github_repositories_github_repo_id_idx ON github_repositories (github_repo_id);
CREATE INDEX IF NOT EXISTS github_repositories_tracking_idx ON github_repositories (tracking_enabled);

CREATE TABLE IF NOT EXISTS repository_branches (
    id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    repository_id  BIGINT      NOT NULL REFERENCES github_repositories (id) ON DELETE CASCADE,
    name           TEXT        NOT NULL,
    commit_sha     VARCHAR(64),
    is_default     BOOLEAN     NOT NULL DEFAULT false,
    is_protected   BOOLEAN     NOT NULL DEFAULT false,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT repository_branches_repo_name_key UNIQUE (repository_id, name)
);
CREATE INDEX IF NOT EXISTS ix_repository_branches_repository_id ON repository_branches (repository_id);

CREATE TABLE IF NOT EXISTS repository_metadata (
    repository_id    BIGINT      PRIMARY KEY REFERENCES github_repositories (id) ON DELETE CASCADE,
    homepage         TEXT,
    license_spdx     TEXT,
    size_kb          INTEGER,
    tags             JSONB       NOT NULL DEFAULT '[]'::jsonb,
    releases         JSONB       NOT NULL DEFAULT '[]'::jsonb,
    contributors     JSONB       NOT NULL DEFAULT '[]'::jsonb,
    readme_path      TEXT,
    readme_excerpt   TEXT,
    head_commit_sha  VARCHAR(64),
    profile          JSONB,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS repository_scans (
    id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    repository_id    BIGINT      NOT NULL REFERENCES github_repositories (id) ON DELETE CASCADE,
    trigger          TEXT        NOT NULL
                     CONSTRAINT repository_scans_trigger_check CHECK (trigger IN ('import', 'manual', 'webhook')),
    status           TEXT        NOT NULL DEFAULT 'queued'
                     CONSTRAINT repository_scans_status_check CHECK (status IN ('queued', 'running', 'succeeded', 'failed')),
    branch           TEXT,
    commit_sha       VARCHAR(64),
    files_total      INTEGER     NOT NULL DEFAULT 0,
    files_recorded   INTEGER     NOT NULL DEFAULT 0,
    files_inspected  INTEGER     NOT NULL DEFAULT 0,
    files_excluded   INTEGER     NOT NULL DEFAULT 0,
    bytes_fetched    BIGINT      NOT NULL DEFAULT 0,
    tree_truncated   BOOLEAN     NOT NULL DEFAULT false,
    limits_hit       JSONB       NOT NULL DEFAULT '[]'::jsonb,
    warnings         JSONB       NOT NULL DEFAULT '[]'::jsonb,
    error            TEXT,
    profile          JSONB,
    started_at       TIMESTAMPTZ,
    finished_at      TIMESTAMPTZ,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT repository_scans_finished_check CHECK (finished_at IS NULL OR started_at IS NULL OR finished_at >= started_at)
);
CREATE INDEX IF NOT EXISTS repository_scans_repo_created_idx ON repository_scans (repository_id, created_at);
-- At most one queued/running scan per repository.
CREATE UNIQUE INDEX IF NOT EXISTS repository_scans_one_active_idx
    ON repository_scans (repository_id) WHERE status IN ('queued', 'running');

CREATE TABLE IF NOT EXISTS repository_files (
    id                BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    repository_id     BIGINT      NOT NULL REFERENCES github_repositories (id) ON DELETE CASCADE,
    scan_id           BIGINT      REFERENCES repository_scans (id) ON DELETE SET NULL,
    path              TEXT        NOT NULL,
    directory         TEXT        NOT NULL,
    name              TEXT        NOT NULL,
    extension         TEXT,
    size_bytes        BIGINT      NOT NULL DEFAULT 0,
    blob_sha          VARCHAR(64),
    category          TEXT        NOT NULL CONSTRAINT repository_files_category_check CHECK (category IN (
                          'readme', 'documentation', 'manifest', 'lockfile', 'config', 'ci', 'deployment',
                          'api_definition', 'migration', 'schema', 'test', 'source', 'asset', 'binary',
                          'vendored', 'sensitive', 'other')),
    language          TEXT,
    is_excluded       BOOLEAN     NOT NULL DEFAULT false,
    exclusion_reason  TEXT,
    inspected         BOOLEAN     NOT NULL DEFAULT false,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT repository_files_repo_path_key UNIQUE (repository_id, path),
    CONSTRAINT repository_files_size_check CHECK (size_bytes >= 0)
);
CREATE INDEX IF NOT EXISTS ix_repository_files_scan_id ON repository_files (scan_id);
CREATE INDEX IF NOT EXISTS repository_files_repo_dir_idx ON repository_files (repository_id, directory);
CREATE INDEX IF NOT EXISTS repository_files_repo_category_idx ON repository_files (repository_id, category);

CREATE TABLE IF NOT EXISTS repository_languages (
    id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    repository_id  BIGINT        NOT NULL REFERENCES github_repositories (id) ON DELETE CASCADE,
    language       TEXT          NOT NULL,
    bytes          BIGINT        NOT NULL,
    percentage     NUMERIC(5, 2) NOT NULL,
    created_at     TIMESTAMPTZ   NOT NULL DEFAULT now(),
    CONSTRAINT repository_languages_repo_language_key UNIQUE (repository_id, language),
    CONSTRAINT repository_languages_bytes_check CHECK (bytes >= 0)
);
CREATE INDEX IF NOT EXISTS ix_repository_languages_repository_id ON repository_languages (repository_id);

CREATE TABLE IF NOT EXISTS repository_dependencies (
    id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    repository_id    BIGINT      NOT NULL REFERENCES github_repositories (id) ON DELETE CASCADE,
    scan_id          BIGINT      REFERENCES repository_scans (id) ON DELETE SET NULL,
    ecosystem        TEXT        NOT NULL,
    name             TEXT        NOT NULL,
    version_spec     TEXT,
    manifest_path    TEXT        NOT NULL,
    dependency_type  TEXT        NOT NULL DEFAULT 'runtime'
                     CONSTRAINT repository_dependencies_type_check CHECK (dependency_type IN ('runtime', 'development', 'optional', 'peer', 'build')),
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT repository_dependencies_unique_key UNIQUE (repository_id, manifest_path, ecosystem, name, dependency_type)
);
CREATE INDEX IF NOT EXISTS ix_repository_dependencies_repository_id ON repository_dependencies (repository_id);
CREATE INDEX IF NOT EXISTS repository_dependencies_name_idx ON repository_dependencies (ecosystem, name);

CREATE TABLE IF NOT EXISTS github_webhook_deliveries (
    delivery_id     TEXT        PRIMARY KEY,
    event           TEXT        NOT NULL,
    action          TEXT,
    github_repo_id  BIGINT,
    outcome         TEXT,
    received_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- updated_at maintenance (the application also sets it; this covers manual edits).
CREATE OR REPLACE FUNCTION sos_touch_updated_at() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    NEW.updated_at := now();
    RETURN NEW;
END;
$$;

DO $$
DECLARE t TEXT;
BEGIN
    FOREACH t IN ARRAY ARRAY['github_integrations', 'github_repositories', 'repository_branches', 'repository_metadata'] LOOP
        EXECUTE format('DROP TRIGGER IF EXISTS %I_touch ON %I', t, t);
        EXECUTE format('CREATE TRIGGER %I_touch BEFORE UPDATE ON %I FOR EACH ROW EXECUTE FUNCTION sos_touch_updated_at()', t, t);
    END LOOP;
END;
$$;

-- Supabase exposes the public schema through PostgREST. These tables are only
-- ever accessed by the backend's direct database connection, so enable RLS
-- with no policies and revoke the API roles' privileges outright.
DO $$
DECLARE t TEXT;
BEGIN
    FOREACH t IN ARRAY ARRAY[
        'admin_sessions', 'github_integrations', 'github_repositories', 'repository_branches',
        'repository_metadata', 'repository_scans', 'repository_files', 'repository_languages',
        'repository_dependencies', 'github_webhook_deliveries'
    ] LOOP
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

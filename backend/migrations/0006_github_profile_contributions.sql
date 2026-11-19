-- 0006 — GitHub profile contribution snapshots (whole-profile calendar, refreshed by the worker scheduler).

-- New job type for the durable queue.
ALTER TABLE jobs DROP CONSTRAINT IF EXISTS jobs_type_check;
ALTER TABLE jobs ADD CONSTRAINT jobs_type_check
    CHECK (job_type IN ('scan', 'documentation', 'activity', 'progress', 'profile'));

-- One row per GitHub login: the last successful contribution calendar plus aggregate counts.
-- Only dates and numbers are stored. No repository name, message, link or file ever reaches this table.
CREATE TABLE IF NOT EXISTS github_profile_contributions (
    login                  TEXT        PRIMARY KEY
                                       CONSTRAINT github_profile_login_check CHECK (login ~ '^[a-z0-9-]{1,39}$'),
    days                   JSONB       NOT NULL DEFAULT '{}'::jsonb,  -- {"YYYY-MM-DD": count}, all contributions
    private_days           JSONB       NOT NULL DEFAULT '{}'::jsonb,  -- {"YYYY-MM-DD": count}, dated private share
    window_start           DATE,
    window_end             DATE,
    total_contributions    INTEGER     NOT NULL DEFAULT 0,
    private_contributions  INTEGER     NOT NULL DEFAULT 0,
    restricted_contributions INTEGER   NOT NULL DEFAULT 0,             -- private, undated (GitHub hides details)
    split_complete         BOOLEAN     NOT NULL DEFAULT TRUE,          -- FALSE: private_days was truncated
    by_type                JSONB       NOT NULL DEFAULT '{}'::jsonb,  -- {"commits": {"total": n, "private": m}, ...}
    fetched_at             TIMESTAMPTZ,                               -- last successful refresh
    last_attempt_at        TIMESTAMPTZ,
    last_error             TEXT,
    updated_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT github_profile_counts_check
        CHECK (total_contributions >= 0 AND private_contributions >= 0
               AND private_contributions <= total_contributions
               AND restricted_contributions >= 0 AND restricted_contributions <= private_contributions),
    CONSTRAINT github_profile_window_check
        CHECK (window_start IS NULL OR window_end IS NULL OR window_start <= window_end)
);

DO $$
BEGIN
    ALTER TABLE github_profile_contributions ENABLE ROW LEVEL SECURITY;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
        REVOKE ALL ON TABLE github_profile_contributions FROM anon;
    END IF;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
        REVOKE ALL ON TABLE github_profile_contributions FROM authenticated;
    END IF;
END;
$$;

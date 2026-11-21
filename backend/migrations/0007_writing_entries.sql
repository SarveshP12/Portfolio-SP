-- 0007 — Writing entries managed from the admin (LinkedIn posts, and Medium stories the RSS feed misses).
-- Each row is a link to a post published elsewhere plus the short text shown on the card.
-- Post bodies are never stored. Rows with is_visible = FALSE never reach the public API.

CREATE TABLE IF NOT EXISTS writing_entries (
    id                       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    platform                 TEXT        NOT NULL
                                         CONSTRAINT writing_entries_platform_check CHECK (platform IN ('linkedin', 'medium')),
    url                      TEXT        NOT NULL
                                         CONSTRAINT writing_entries_url_check
                                         CHECK (url LIKE 'https://%' AND length(url) <= 500),
    title                    TEXT        NOT NULL
                                         CONSTRAINT writing_entries_title_check CHECK (length(title) BETWEEN 1 AND 200),
    excerpt                  TEXT        NOT NULL DEFAULT ''
                                         CONSTRAINT writing_entries_excerpt_check CHECK (length(excerpt) <= 600),
    category                 TEXT        NOT NULL
                                         CONSTRAINT writing_entries_category_check
                                         CHECK (category IN ('ai', 'ml', 'cv', 'software', 'research', 'personal')),
    tags                     JSONB       NOT NULL DEFAULT '[]'::jsonb,
    published_on             DATE        NOT NULL,
    cover_image_url          TEXT
                                         CONSTRAINT writing_entries_cover_check
                                         CHECK (cover_image_url IS NULL
                                                OR (cover_image_url LIKE 'https://%' AND length(cover_image_url) <= 1000)),
    reading_minutes          INTEGER
                                         CONSTRAINT writing_entries_reading_check
                                         CHECK (reading_minutes IS NULL OR reading_minutes BETWEEN 1 AND 120),
    featured                 BOOLEAN     NOT NULL DEFAULT FALSE,
    is_visible               BOOLEAN     NOT NULL DEFAULT TRUE,
    created_by_github_user_id BIGINT,
    created_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT writing_entries_url_key UNIQUE (url)
);

CREATE INDEX IF NOT EXISTS writing_entries_public_idx ON writing_entries (is_visible, published_on DESC);

DO $$
BEGIN
    ALTER TABLE writing_entries ENABLE ROW LEVEL SECURITY;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
        REVOKE ALL ON TABLE writing_entries FROM anon;
    END IF;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
        REVOKE ALL ON TABLE writing_entries FROM authenticated;
    END IF;
END;
$$;

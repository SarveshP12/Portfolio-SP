-- 0002 — Show imported repositories on the public portfolio.
-- Imported repositories are shown by default; the admin can hide any of them.
-- Private/internal repositories are never shown regardless of this flag
-- (enforced in the public API query).

ALTER TABLE github_repositories
    ADD COLUMN IF NOT EXISTS show_on_portfolio BOOLEAN NOT NULL DEFAULT true;

CREATE INDEX IF NOT EXISTS github_repositories_portfolio_idx
    ON github_repositories (show_on_portfolio) WHERE show_on_portfolio;

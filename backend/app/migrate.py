"""Minimal, ordered SQL migration runner.

    python -m app.migrate            # apply pending migrations
    python -m app.migrate --status   # list applied / pending

Each file in ../migrations runs in its own transaction and is recorded in
schema_migrations with its SHA-256, so an edited applied migration is reported.
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.db import get_engine

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "migrations"


def _files() -> list[Path]:
    return sorted(MIGRATIONS_DIR.glob("*.sql"))


def _ensure_table(engine: Engine) -> None:
    with engine.begin() as conn:
        conn.execute(
            text(
                "CREATE TABLE IF NOT EXISTS schema_migrations ("
                " version TEXT PRIMARY KEY, checksum VARCHAR(64) NOT NULL,"
                " applied_at TIMESTAMPTZ NOT NULL DEFAULT now())"
            )
        )
        conn.execute(text("ALTER TABLE schema_migrations ENABLE ROW LEVEL SECURITY"))
        conn.execute(
            text(
                "DO $$ BEGIN "
                "IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN "
                "REVOKE ALL ON TABLE schema_migrations FROM anon; END IF; "
                "IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN "
                "REVOKE ALL ON TABLE schema_migrations FROM authenticated; END IF; "
                "END $$"
            )
        )


def _applied(engine: Engine) -> dict[str, str]:
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT version, checksum FROM schema_migrations")).all()
    return {r[0]: r[1] for r in rows}


def apply_migrations(engine: Engine | None = None) -> list[str]:
    engine = engine or get_engine()
    if engine.dialect.name != "postgresql":
        raise RuntimeError("SQL migrations target PostgreSQL; set DATABASE_URL to your Supabase connection string.")
    _ensure_table(engine)
    applied = _applied(engine)
    newly: list[str] = []
    for path in _files():
        sql = path.read_text(encoding="utf-8")
        checksum = hashlib.sha256(sql.encode()).hexdigest()
        if path.name in applied:
            if applied[path.name] != checksum:
                print(f"WARNING: {path.name} changed after it was applied; write a new migration instead.")
            continue
        raw = engine.raw_connection()
        try:
            cur = raw.cursor()
            cur.execute(sql)
            cur.execute("INSERT INTO schema_migrations (version, checksum) VALUES (%s, %s)", (path.name, checksum))
            raw.commit()
        except Exception:
            raw.rollback()
            raise
        finally:
            raw.close()
        newly.append(path.name)
    return newly


def main(argv: list[str]) -> int:
    engine = get_engine()
    if "--status" in argv:
        _ensure_table(engine)
        applied = _applied(engine)
        for path in _files():
            print(f"{'applied ' if path.name in applied else 'pending '} {path.name}")
        return 0
    done = apply_migrations(engine)
    print("Applied: " + (", ".join(done) if done else "nothing (up to date)"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

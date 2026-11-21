from __future__ import annotations

import os
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest
from cryptography.fernet import Fernet

_tmp = Path(tempfile.mkdtemp(prefix="sos-tests-"))
ADMIN_ID = 1001
VIEWER_ID = 2002

# Configure before the app modules read settings. TEST_DATABASE_URL lets the
# same suite run against a real (migrated) PostgreSQL instance.
os.environ["SOS_ENV_FILE"] = ""  # never read backend/.env: tests see only what is set here
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{(_tmp / 'test.db').as_posix()}"
os.environ["TOKEN_ENCRYPTION_KEY"] = Fernet.generate_key().decode()
os.environ["GITHUB_CLIENT_ID"] = "Iv1.testclient"
os.environ["GITHUB_CLIENT_SECRET"] = "test-client-secret"
os.environ["GITHUB_WEBHOOK_SECRET"] = "test-webhook-secret"
os.environ["ADMIN_GITHUB_USER_IDS"] = str(ADMIN_ID)
os.environ["VIEWER_GITHUB_USER_IDS"] = str(VIEWER_ID)
os.environ["APP_URL"] = "http://localhost:3000"
os.environ["JOBS_EXECUTION"] = "inline"
os.environ["LOG_FORMAT"] = "text"
os.environ["SCAN_MAX_FILE_BYTES"] = "4096"

# Register every table on Base.metadata before the first create_all. Without this the first test of a
# run got an empty SQLite schema whenever it was not preceded by an import of app.main.
import app.models  # noqa: E402, F401
from app.config import get_settings  # noqa: E402
from app.db import Base, get_engine  # noqa: E402
from app.github import client as gh_client  # noqa: E402
from tests.fake_github import FakeGitHub  # noqa: E402


def _reset_schema() -> None:
    engine = get_engine()
    if engine.dialect.name == "sqlite":
        Base.metadata.drop_all(engine)
        Base.metadata.create_all(engine)
    else:
        # Postgres: schema comes from migrations/*.sql — truncate between tests.
        from app.migrate import apply_migrations

        apply_migrations(engine)
        names = ", ".join(t.name for t in reversed(Base.metadata.sorted_tables))
        with engine.begin() as conn:
            conn.exec_driver_sql(f"TRUNCATE {names} RESTART IDENTITY CASCADE")


@pytest.fixture(autouse=True)
def _db() -> Iterator[None]:
    get_settings.cache_clear()
    _reset_schema()
    yield


@pytest.fixture
def github() -> Iterator[FakeGitHub]:
    fake = FakeGitHub()
    gh_client.set_transport(fake.transport())
    yield fake
    gh_client.set_transport(None)


@pytest.fixture
def client(github: FakeGitHub):
    from fastapi.testclient import TestClient

    from app.main import create_app

    with TestClient(create_app(), base_url="http://localhost:3000") as c:
        yield c


def sign_in(client, github: FakeGitHub, user_id: int = ADMIN_ID, login: str = "octo-admin"):
    github.current_user = {"id": user_id, "login": login}
    start = client.get("/auth/github/login", follow_redirects=False)
    assert start.status_code == 302
    state = start.headers["location"].split("state=")[1].split("&")[0]
    return client.get(f"/auth/github/callback?code=abc&state={state}", follow_redirects=False)


CSRF = {"x-sos-csrf": "1"}

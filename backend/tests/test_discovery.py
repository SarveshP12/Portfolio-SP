from __future__ import annotations

import pytest

from app.discovery.classifier import classify
from app.discovery.manifests import parse_manifest
from app.discovery.python_ast import analyse_python
from app.discovery.sensitive import redact, sensitive_reason
from app.security.webhooks import compute_signature, verify_signature


@pytest.mark.parametrize(
    "path",
    [
        ".env",
        "api/.env.production",
        "deploy/id_rsa",
        "certs/tls.key",
        "x/service-account-prod.json",
        ".aws/credentials",
        "infra/prod.tfvars",
        "secrets.yaml",
        ".npmrc",
        "terraform.tfstate",
    ],
)
def test_sensitive_paths_excluded(path):
    assert sensitive_reason(path) is not None
    c = classify(path)
    assert c.is_excluded and c.category == "sensitive"


@pytest.mark.parametrize("path", [".env.example", "src/environment.ts", "docs/keys.md", "README.md"])
def test_non_sensitive_paths(path):
    assert sensitive_reason(path) is None


@pytest.mark.parametrize(
    ("path", "category"),
    [
        ("package.json", "manifest"),
        ("backend/requirements-dev.txt", "manifest"),
        ("yarn.lock", "lockfile"),
        (".github/workflows/ci.yml", "ci"),
        ("Dockerfile", "deployment"),
        ("infra/main.tf", "deployment"),
        ("openapi.yaml", "api_definition"),
        ("proto/service.proto", "api_definition"),
        ("alembic/versions/001_init.py", "migration"),
        ("prisma/schema.prisma", "schema"),
        ("src/foo.test.ts", "test"),
        ("tests/test_api.py", "test"),
        ("README.md", "readme"),
        ("docs/guide.md", "documentation"),
        ("tsconfig.json", "config"),
        ("src/app/page.tsx", "source"),
        ("node_modules/x/index.js", "vendored"),
        ("public/a.png", "binary"),
        (".env.example", "config"),
    ],
)
def test_classification(path, category):
    assert classify(path).category == category


def test_redaction():
    text = (
        "token ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghij0123 and AKIAABCDEFGHIJKLMNOP\n"
        'password = "hunter2hunter2"\npostgres://user:pa55word@db.example.com/x\n'
        "-----BEGIN PRIVATE KEY-----\nMIIE\n-----END PRIVATE KEY-----"
    )
    out = redact(text)
    for secret in ("ghp_ABCD", "AKIAABCD", "hunter2hunter2", "pa55word", "MIIE"):
        assert secret not in out
    assert 'password = "[REDACTED]"' in out


def test_parse_package_json():
    r = parse_manifest(
        "web/package.json",
        '{"dependencies":{"next":"1"},"devDependencies":{"vitest":"2"},'
        '"scripts":{"start":"node server.js"},"bin":{"tool":"cli.js"}}',
    )
    assert {(d.name, d.dependency_type) for d in r.dependencies} == {("next", "runtime"), ("vitest", "development")}
    assert r.facts["scripts"]["start"] == "node server.js"
    assert r.facts["bin"] == {"tool": "cli.js"}


def test_parse_requirements_and_pyproject_poetry():
    r = parse_manifest(
        "requirements.txt",
        "Django>=5 # web\n-r base.txt\nrequests[socks]==2.32; python_version>'3'\ngit+https://x/y.git\n",
    )
    assert [(d.name, d.version_spec) for d in r.dependencies] == [("django", ">=5"), ("requests", "==2.32")]
    p = parse_manifest(
        "pyproject.toml",
        '[tool.poetry.dependencies]\npython="^3.12"\nflask="^3"\n[tool.poetry.group.dev.dependencies]\npytest="^8"\n',
    )
    assert {(d.name, d.dependency_type) for d in p.dependencies} == {("flask", "runtime"), ("pytest", "development")}


def test_setup_py_is_not_executed():
    src = "import os\nos.system('touch /tmp/pwned')\nsetup(install_requires=['numpy>=1', 'pandas'])\n"
    r = parse_manifest("setup.py", src)
    assert [d.name for d in r.dependencies] == ["numpy", "pandas"]


def test_go_mod_and_cargo():
    g = parse_manifest(
        "go.mod", "module x\n\nrequire (\n\tgithub.com/gin-gonic/gin v1.9.0\n\tgolang.org/x/y v0.1.0 // indirect\n)\n"
    )
    assert [d.name for d in g.dependencies] == ["github.com/gin-gonic/gin"]
    c = parse_manifest("Cargo.toml", '[dependencies]\naxum = "0.7"\ntokio = { version = "1", features=["full"] }\n')
    assert {(d.name, d.version_spec) for d in c.dependencies} == {("axum", "0.7"), ("tokio", "1")}


def test_malformed_manifest_reports_error():
    assert parse_manifest("package.json", "{not json").error
    assert parse_manifest("pyproject.toml", "[[[").error


def test_python_ast_flask_and_django():
    flask = analyse_python(
        "app.py",
        "from flask import Flask, Blueprint\napp = Flask(__name__)\nbp = Blueprint('b', __name__, url_prefix='/api')\n"
        "@app.route('/', methods=['GET', 'POST'])\ndef index(): pass\n@bp.route('/users')\ndef users(): pass\n",
    )
    assert {(r.method, r.path) for r in flask.routes} == {("GET", "/"), ("POST", "/"), ("GET", "/api/users")}
    django = analyse_python(
        "site/urls.py", "from django.urls import path\nurlpatterns = [path('admin/', admin.site.urls)]\n"
    )
    assert django.routes[0].path == "/admin/"


def test_python_ast_survives_bad_input():
    assert analyse_python("bad.py", "def (:").error == "SyntaxError"
    assert analyse_python("deep.py", "x = " + "(" * 5000 + ")" * 5000).error is not None


def test_webhook_signature():
    body = b'{"a":1}'
    sig = compute_signature("s3cret", body)
    assert verify_signature("s3cret", body, sig)
    assert not verify_signature("s3cret", body + b" ", sig)
    assert not verify_signature("", body, sig)
    assert not verify_signature("s3cret", body, None)

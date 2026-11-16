"""Path-based classification of repository files (no content needed)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from posixpath import basename, dirname, splitext

from app.discovery.sensitive import is_env_template, sensitive_reason

LANGUAGE_BY_EXT: dict[str, str] = {
    ".py": "Python",
    ".pyi": "Python",
    ".ipynb": "Jupyter Notebook",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".mts": "TypeScript",
    ".cts": "TypeScript",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
    ".go": "Go",
    ".rs": "Rust",
    ".java": "Java",
    ".kt": "Kotlin",
    ".kts": "Kotlin",
    ".scala": "Scala",
    ".rb": "Ruby",
    ".php": "PHP",
    ".cs": "C#",
    ".fs": "F#",
    ".swift": "Swift",
    ".m": "Objective-C",
    ".c": "C",
    ".h": "C",
    ".cc": "C++",
    ".cpp": "C++",
    ".cxx": "C++",
    ".hpp": "C++",
    ".dart": "Dart",
    ".ex": "Elixir",
    ".exs": "Elixir",
    ".erl": "Erlang",
    ".hs": "Haskell",
    ".lua": "Lua",
    ".r": "R",
    ".jl": "Julia",
    ".sql": "SQL",
    ".sh": "Shell",
    ".bash": "Shell",
    ".zsh": "Shell",
    ".ps1": "PowerShell",
    ".vue": "Vue",
    ".svelte": "Svelte",
    ".astro": "Astro",
    ".html": "HTML",
    ".htm": "HTML",
    ".css": "CSS",
    ".scss": "SCSS",
    ".sass": "Sass",
    ".less": "Less",
    ".graphql": "GraphQL",
    ".gql": "GraphQL",
    ".proto": "Protocol Buffers",
    ".tf": "HCL",
    ".hcl": "HCL",
    ".sol": "Solidity",
    ".zig": "Zig",
    ".nim": "Nim",
    ".clj": "Clojure",
    ".groovy": "Groovy",
    ".md": "Markdown",
    ".mdx": "MDX",
    ".rst": "reStructuredText",
    ".yml": "YAML",
    ".yaml": "YAML",
    ".toml": "TOML",
    ".json": "JSON",
    ".xml": "XML",
    ".prisma": "Prisma",
}

BINARY_EXTS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".avif",
    ".ico",
    ".bmp",
    ".tif",
    ".tiff",
    ".psd",
    ".mp3",
    ".wav",
    ".ogg",
    ".flac",
    ".mp4",
    ".mov",
    ".webm",
    ".avi",
    ".mkv",
    ".woff",
    ".woff2",
    ".ttf",
    ".otf",
    ".eot",
    ".zip",
    ".gz",
    ".tgz",
    ".bz2",
    ".xz",
    ".7z",
    ".rar",
    ".tar",
    ".jar",
    ".war",
    ".whl",
    ".egg",
    ".exe",
    ".dll",
    ".so",
    ".dylib",
    ".a",
    ".o",
    ".obj",
    ".class",
    ".pyc",
    ".pyo",
    ".wasm",
    ".bin",
    ".pdf",
    ".doc",
    ".docx",
    ".xls",
    ".xlsx",
    ".ppt",
    ".pptx",
    ".pt",
    ".pth",
    ".onnx",
    ".h5",
    ".hdf5",
    ".pkl",
    ".pickle",
    ".joblib",
    ".npy",
    ".npz",
    ".parquet",
    ".safetensors",
    ".ckpt",
    ".tflite",
    ".pb",
    ".db",
    ".sqlite",
    ".sqlite3",
}
ASSET_EXTS = {".svg", ".csv", ".tsv"}

VENDORED_DIRS = {
    "node_modules",
    "vendor",
    "bower_components",
    ".venv",
    "venv",
    "__pycache__",
    ".tox",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".next",
    ".nuxt",
    ".svelte-kit",
    ".turbo",
    ".cache",
    "dist",
    "build",
    "out",
    "target",
    "coverage",
    ".gradle",
    "Pods",
    "DerivedData",
    ".idea",
    ".git",
}

MANIFESTS = {
    "package.json",
    "requirements.txt",
    "pyproject.toml",
    "pipfile",
    "setup.py",
    "setup.cfg",
    "environment.yml",
    "go.mod",
    "cargo.toml",
    "pom.xml",
    "build.gradle",
    "build.gradle.kts",
    "settings.gradle",
    "gemfile",
    "composer.json",
    "pubspec.yaml",
    "mix.exs",
    "deno.json",
    "deno.jsonc",
    "project.clj",
    "packages.config",
    "vcpkg.json",
    "conanfile.txt",
    "bun.lockb",
}
LOCKFILES = {
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "poetry.lock",
    "pipfile.lock",
    "uv.lock",
    "cargo.lock",
    "go.sum",
    "gemfile.lock",
    "composer.lock",
    "pubspec.lock",
    "mix.lock",
    "bun.lock",
}
DEPLOYMENT_NAMES = {
    "dockerfile",
    "docker-compose.yml",
    "docker-compose.yaml",
    "compose.yml",
    "compose.yaml",
    "vercel.json",
    "netlify.toml",
    "fly.toml",
    "render.yaml",
    "railway.json",
    "railway.toml",
    "procfile",
    "app.yaml",
    "app.json",
    "heroku.yml",
    "serverless.yml",
    "serverless.yaml",
    "skaffold.yaml",
    "chart.yaml",
    "kustomization.yaml",
    "amplify.yml",
    "firebase.json",
    "wrangler.toml",
    "nixpacks.toml",
    "apprunner.yaml",
    "cloudbuild.yaml",
    "appspec.yml",
    "samconfig.toml",
    "template.yaml",
}
CI_NAMES = {
    ".gitlab-ci.yml",
    "jenkinsfile",
    ".travis.yml",
    "azure-pipelines.yml",
    "bitbucket-pipelines.yml",
    "cloudbuild.yml",
    ".drone.yml",
    "buildkite.yml",
}
CONFIG_NAMES = {
    "tsconfig.json",
    "jsconfig.json",
    "next.config.js",
    "next.config.mjs",
    "next.config.ts",
    "vite.config.ts",
    "vite.config.js",
    "webpack.config.js",
    "rollup.config.js",
    "babel.config.js",
    ".babelrc",
    "tailwind.config.js",
    "tailwind.config.ts",
    "postcss.config.js",
    "postcss.config.mjs",
    "eslint.config.js",
    "eslint.config.mjs",
    ".eslintrc",
    ".eslintrc.json",
    ".eslintrc.js",
    ".prettierrc",
    "jest.config.js",
    "jest.config.ts",
    "vitest.config.ts",
    "vitest.config.js",
    "playwright.config.ts",
    "cypress.config.ts",
    "cypress.config.js",
    "pytest.ini",
    "tox.ini",
    "noxfile.py",
    "conftest.py",
    "mypy.ini",
    ".flake8",
    "ruff.toml",
    ".pre-commit-config.yaml",
    "makefile",
    "justfile",
    "taskfile.yml",
    "nx.json",
    "turbo.json",
    "lerna.json",
    "pnpm-workspace.yaml",
    "angular.json",
    "svelte.config.js",
    "nuxt.config.ts",
    "astro.config.mjs",
    "remix.config.js",
    "alembic.ini",
    "manage.py",
    ".editorconfig",
    ".gitignore",
    ".dockerignore",
    ".nvmrc",
    ".python-version",
    ".tool-versions",
    "biome.json",
    "drizzle.config.ts",
    "supabase/config.toml",
    "nginx.conf",
    "gunicorn.conf.py",
    "uwsgi.ini",
}
API_DEF_RE = re.compile(r"(^|/)(openapi|swagger|asyncapi)[^/]*\.(json|ya?ml)$", re.I)
TEST_PATH_RE = re.compile(
    r"(^|/)(tests?|__tests__|spec|specs|e2e|cypress|integration[-_]tests?)/|"
    r"(^|/)test_[^/]+\.py$|(^|/)[^/]+_test\.(py|go)$|\.(test|spec)\.[cm]?[jt]sx?$|Tests?\.(java|kt|cs)$",
    re.I,
)
MIGRATION_RE = re.compile(
    r"(^|/)(migrations?|alembic/versions|db/migrate|supabase/migrations|prisma/migrations|flyway|liquibase)/",
    re.I,
)
SCHEMA_RE = re.compile(r"(^|/)(schema\.prisma|schema\.sql|schema\.rb|structure\.sql|models?\.py|.*\.dbml)$", re.I)
DOC_DIR_RE = re.compile(r"(^|/)(docs?|documentation|wiki|adr|adrs)/", re.I)


@dataclass(frozen=True)
class Classified:
    path: str
    directory: str
    name: str
    extension: str | None
    category: str
    language: str | None
    is_excluded: bool
    exclusion_reason: str | None


def _vendored(parts: list[str]) -> bool:
    return any(p in VENDORED_DIRS for p in parts[:-1])


def classify(path: str) -> Classified:
    name = basename(path)
    lower = name.lower()
    directory = dirname(path)
    stem, ext = splitext(lower)
    extension = ext or None
    language = LANGUAGE_BY_EXT.get(ext)
    parts = path.split("/")

    def out(category: str, excluded: bool = False, reason: str | None = None) -> Classified:
        return Classified(path, directory, name, extension, category, language, excluded, reason)

    reason = sensitive_reason(path)
    if reason:
        return out("sensitive", True, reason)
    if _vendored(parts):
        return out("vendored", True, "vendored or generated directory")
    if ext in BINARY_EXTS:
        return out("binary", True, "binary file")
    if is_env_template(path):
        return out("config")
    if lower in LOCKFILES:
        return out("lockfile")
    if lower in MANIFESTS or (lower.startswith("requirements") and ext in (".txt", ".in")):
        return out("manifest")
    if path.lower().startswith(".github/workflows/") and ext in (".yml", ".yaml"):
        return out("ci")
    if lower in CI_NAMES or path.lower().startswith(".circleci/"):
        return out("ci")
    if (
        lower in DEPLOYMENT_NAMES
        or lower.startswith("dockerfile")
        or lower.endswith(".dockerfile")
        or ext in (".tf", ".hcl")
        or any(
            p in ("k8s", "kubernetes", "helm", "charts", "terraform", "infra", "deploy", "deployment")
            for p in (q.lower() for q in parts[:-1])
        )
    ):
        return out("deployment")
    if API_DEF_RE.search(path) or ext in (".graphql", ".gql", ".proto"):
        return out("api_definition")
    if MIGRATION_RE.search(path):
        return out("migration")
    if SCHEMA_RE.search(path) or ext == ".prisma":
        return out("schema")
    if TEST_PATH_RE.search(path):
        return out("test")
    if stem == "readme" or lower.startswith("readme."):
        return out("readme")
    if DOC_DIR_RE.search(path) or ext in (".md", ".mdx", ".rst", ".adoc") or lower in ("license", "changelog"):
        return out("documentation")
    if lower in CONFIG_NAMES or path.lower() in CONFIG_NAMES or ext in (".ini", ".cfg", ".conf", ".toml"):
        return out("config")
    if lower.startswith(".") and ext in ("", ".json", ".yml", ".yaml", ".js", ".cjs"):
        return out("config")
    if ext in ASSET_EXTS:
        return out("asset")
    if language and language not in ("Markdown", "JSON", "YAML", "TOML", "XML"):
        return out("source")
    if ext in (".yml", ".yaml", ".json"):
        return out("config")
    return out("other")

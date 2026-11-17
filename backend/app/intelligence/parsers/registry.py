"""Parser registry: maps files to parsers and records what each language supports.

Adding a language = writing a parser (path, source) -> FileAnalysis and
registering a LanguageSupport entry; the analysis engine needs no changes.

Support levels
  full      dedicated parser: symbols, imports with aliases, calls with receiver
            and local-type information, routes, data access, env vars, ML/auth
            signals, tests. Call resolution uses import aliases + inferred types.
  standard  Tree-sitter: symbols, imports, inheritance, calls (receiver/type
            aware), routes for the ecosystem's main framework(s), env vars, tests.
  partial   Tree-sitter: symbols, includes/imports, calls, env vars and tests;
            no route detection; cross-file resolution relies on unique names.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from posixpath import basename
from typing import Any

from app.discovery.sensitive import is_env_template
from app.intelligence.parsers.config_parser import config_parser_for
from app.intelligence.parsers.python_parser import parse_notebook, parse_python
from app.intelligence.parsers.schema_parser import parse_env_template, parse_prisma, parse_sql
from app.intelligence.parsers.treesitter_languages import make_parser
from app.intelligence.parsers.ts_parser import parse_typescript

Parser = Callable[[str, str], dict[str, Any]]


@dataclass(frozen=True)
class LanguageSupport:
    key: str
    language: str
    extensions: tuple[str, ...]
    parser: Parser
    level: str  # full | standard | partial | config
    features: tuple[str, ...] = field(default_factory=tuple)
    routes: str = ""  # frameworks whose routes are recognised

    def to_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "language": self.language,
            "extensions": list(self.extensions),
            "level": self.level,
            "features": list(self.features),
            "routes": self.routes,
        }


FULL = (
    "symbols",
    "imports",
    "aliases",
    "calls",
    "type_inference",
    "routes",
    "data_access",
    "env_vars",
    "tests",
    "auth_markers",
    "ml_markers",
)
STANDARD = ("symbols", "imports", "inheritance", "calls", "type_inference", "routes", "env_vars", "tests", "frameworks")
PARTIAL = ("symbols", "imports", "calls", "env_vars", "tests")

REGISTRY: list[LanguageSupport] = [
    LanguageSupport("python", "Python", (".py", ".pyi"), parse_python, "full", FULL, "FastAPI, Flask, Django"),
    LanguageSupport("notebook", "Jupyter Notebook", (".ipynb",), parse_notebook, "full", FULL, "—"),
    LanguageSupport(
        "typescript",
        "TypeScript",
        (".ts", ".tsx", ".mts", ".cts"),
        parse_typescript,
        "full",
        FULL,
        "Next.js, Express, Fastify, Hono",
    ),
    LanguageSupport(
        "javascript",
        "JavaScript",
        (".js", ".jsx", ".mjs", ".cjs"),
        parse_typescript,
        "full",
        FULL,
        "Next.js, Express, Fastify, Hono",
    ),
    LanguageSupport("java", "Java", (".java",), make_parser("java"), "standard", STANDARD, "Spring, JAX-RS"),
    LanguageSupport("kotlin", "Kotlin", (".kt", ".kts"), make_parser("kotlin"), "standard", STANDARD, "Spring, Ktor"),
    LanguageSupport(
        "go", "Go", (".go",), make_parser("go"), "standard", STANDARD, "net/http, Gin, Echo, chi, Fiber, Gorilla mux"
    ),
    LanguageSupport("rust", "Rust", (".rs",), make_parser("rust"), "standard", STANDARD, "Actix Web, Axum"),
    LanguageSupport(
        "csharp",
        "C#",
        (".cs",),
        make_parser("csharp"),
        "standard",
        STANDARD,
        "ASP.NET Core (controllers, minimal APIs)",
    ),
    LanguageSupport("php", "PHP", (".php",), make_parser("php"), "standard", STANDARD, "Laravel"),
    LanguageSupport("ruby", "Ruby", (".rb",), make_parser("ruby"), "standard", STANDARD, "Sinatra, Rails routes"),
    LanguageSupport("swift", "Swift", (".swift",), make_parser("swift"), "standard", STANDARD, "Vapor"),
    LanguageSupport("c", "C", (".c", ".h"), make_parser("c"), "partial", PARTIAL, ""),
    LanguageSupport(
        "cpp", "C++", (".cpp", ".cc", ".cxx", ".hpp", ".hh", ".hxx"), make_parser("cpp"), "partial", PARTIAL, ""
    ),
    LanguageSupport("sql", "SQL", (".sql",), parse_sql, "config", ("tables", "references")),
    LanguageSupport("prisma", "Prisma", (".prisma",), parse_prisma, "config", ("models", "relations")),
]
_BY_EXT = {ext: s for s in REGISTRY for ext in s.extensions}


def register(support: LanguageSupport) -> None:
    """Add (or replace) a language at runtime."""
    REGISTRY[:] = [s for s in REGISTRY if s.key != support.key] + [support]
    for ext in support.extensions:
        _BY_EXT[ext] = support


def support_for(path: str) -> LanguageSupport | None:
    lower = path.lower()
    name = basename(lower)
    if lower.endswith((".d.ts", ".min.js")) or ".min." in name:
        return None
    dot = name.rfind(".")
    return _BY_EXT.get(name[dot:]) if dot != -1 else None


def parser_for(path: str) -> Parser | None:
    """Source parsers first, then env templates and engineering config files."""
    support = support_for(path)
    if support is not None:
        return support.parser
    if is_env_template(path):
        return parse_env_template
    return config_parser_for(path)


def supported_languages() -> list[dict[str, Any]]:
    return [s.to_dict() for s in REGISTRY]

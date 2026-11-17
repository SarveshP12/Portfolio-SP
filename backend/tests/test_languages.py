"""Multi-language parsing against representative fixture repositories (tests/fixtures/languages)."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.intelligence.code_analysis_service import AnalysedFile
from app.intelligence.dependency_analysis_service import analyse_dependencies
from app.intelligence.parsers.registry import REGISTRY, parser_for, support_for

FIXTURES = Path(__file__).parent / "fixtures" / "languages"


def load(lang: str) -> dict[str, AnalysedFile]:
    out = {}
    for f in sorted((FIXTURES / lang).rglob("*")):
        rel = f.relative_to(FIXTURES / lang).as_posix()
        support = support_for(rel)
        if f.is_file() and support is not None:
            out[rel] = AnalysedFile(
                rel,
                "x" * 40,
                "source",
                support.language,
                f.stat().st_size,
                support.parser(rel, f.read_text()),
                reused=False,
            )
    return out


def syms(files: dict[str, AnalysedFile]) -> set[tuple[str, str]]:
    return {(s["kind"], s["qualname"]) for f in files.values() for s in f.analysis["symbols"]}


def routes(files: dict[str, AnalysedFile]) -> set[tuple[str, str, str]]:
    return {(e["method"], e["path"], e["framework"]) for f in files.values() for e in f.analysis["endpoints"]}


def envs(files: dict[str, AnalysedFile]) -> set[str]:
    return {v["name"] for f in files.values() for v in f.analysis["env_vars"]}


def internal_edges(files: dict[str, AnalysedFile]) -> set[tuple[str, str]]:
    return {(d["source"], d["target"]) for d in analyse_dependencies(files, []).internal}


EXPECTED: dict[str, dict] = {
    "java": {
        "symbols": {("class", "UserController"), ("method", "UserController.get"), ("method", "UserService.save")},
        "routes": {("GET", "/api/users/{id}", "Spring"), ("POST", "/api/users", "Spring")},
        "env": {"APP_REGION"},
        "edge": ("src/main/java/com/demo/UserController.java", "src/main/java/com/demo/service/UserService.java"),
        "framework": "Spring",
    },
    "kotlin": {
        "symbols": {("class", "TaskRoutes"), ("method", "TaskRoutes.register"), ("method", "TaskRepository.all")},
        "routes": {("GET", "/tasks", "Ktor")},
        "env": {"TASKS_TOKEN"},
        "edge": ("src/main/kotlin/demo/Application.kt", "src/main/kotlin/demo/repo/TaskRepository.kt"),
        "framework": "Ktor",
    },
    "go": {
        "symbols": {
            ("class", "Server"),
            ("function", "NewServer"),
            ("method", "Server.listItems"),
            ("method", "Store.All"),
        },
        "routes": {("GET", "/items", "Go HTTP"), ("ANY", "/health", "Go HTTP")},
        "env": {"PORT"},
        "edge": ("main.go", "store/store.go"),
        "framework": "Gin",
    },
    "rust": {
        "symbols": {
            ("function", "list_items"),
            ("class", "Config"),
            ("method", "Config.from_env"),
            ("method", "Database.all"),
        },
        "routes": {("GET", "/items", "Actix Web")},
        "env": {"PORT"},
        "edge": ("src/main.rs", "src/db.rs"),
        "framework": "Actix Web",
    },
    "csharp": {
        "symbols": {
            ("class", "OrdersController"),
            ("method", "OrdersController.Create"),
            ("method", "OrderService.Save"),
        },
        "routes": {("GET", "/api/orders/{id}", "ASP.NET Core"), ("POST", "/api/orders", "ASP.NET Core")},
        "env": {"ORDERS_KEY"},
        "edge": ("Controllers/OrdersController.cs", "Services/OrderService.cs"),
        "framework": "ASP.NET Core",
    },
    "php": {
        "symbols": {
            ("class", "PostController"),
            ("method", "PostController.store"),
            ("method", "PostController.render"),
        },
        "routes": {("GET", "/posts", "Laravel"), ("POST", "/posts", "Laravel")},
        "env": {"POSTS_KEY"},
        "edge": ("routes/web.php", "app/Http/Controllers/PostController.php"),
        "framework": "Laravel",
    },
    "ruby": {
        "symbols": {("class", "App"), ("method", "App.format_body"), ("class", "Greeter"), ("method", "Greeter.greet")},
        "routes": {("GET", "/hello", "Sinatra/Rails"), ("POST", "/echo", "Sinatra/Rails")},
        "env": {"GREETING"},
        "edge": ("app.rb", "lib/greeter.rb"),
        "framework": "Sinatra",
    },
    "swift": {
        "symbols": {("function", "routes"), ("class", "TodoService"), ("method", "TodoService.add")},
        "routes": {("GET", "/todos", "Vapor"), ("POST", "/todos", "Vapor")},
        "env": {"TODO_KEY"},
        "edge": None,
        "framework": "Vapor",
    },
    "c": {
        "symbols": {("function", "main"), ("function", "buffer_new"), ("function", "buffer_free"), ("class", "buffer")},
        "routes": set(),
        "env": {"APP_NAME"},
        "edge": ("src/main.c", "src/buffer.h"),
        "framework": None,
    },
    "cpp": {
        "symbols": {
            ("class", "shapes.Circle"),
            ("method", "shapes.Circle.area"),
            ("function", "app.run"),
            ("function", "describe"),
        },
        "routes": set(),
        "env": {"UNIT"},
        "edge": ("src/main.cpp", "src/shapes.hpp"),
        "framework": None,
    },
}


@pytest.mark.parametrize("lang", sorted(EXPECTED))
def test_language_fixture(lang: str) -> None:
    files = load(lang)
    exp = EXPECTED[lang]
    assert files, f"no files parsed for {lang}"
    assert all(not f.analysis["errors"] for f in files.values()), {p: f.analysis["errors"] for p, f in files.items()}
    assert exp["symbols"] <= syms(files)
    assert routes(files) == exp["routes"]
    assert envs(files) == exp["env"]
    if exp["edge"]:
        assert exp["edge"] in internal_edges(files)
    frameworks = {fw["name"] for f in files.values() for fw in f.analysis["frameworks"]}
    if exp["framework"]:
        assert exp["framework"] in frameworks
    # Every symbol and call keeps a source location.
    for f in files.values():
        assert all(s["start"] >= 1 and s["end"] >= s["start"] for s in f.analysis["symbols"])
        assert all(c["line"] >= 1 for c in f.analysis["calls"])


@pytest.mark.parametrize("ext", [".java", ".kt", ".go", ".rs", ".cs", ".php", ".rb", ".swift", ".c", ".cpp"])
def test_broken_syntax_is_reported_not_raised(ext: str) -> None:
    path = f"broken{ext}"
    parser = parser_for(path)
    assert parser is not None
    prefix = "<?php " if ext == ".php" else ""  # without the tag PHP source is plain HTML text
    result = parser(path, prefix + "class { fn ( ;; @@ <<< \n func }")
    assert isinstance(result["symbols"], list)
    assert result["errors"]  # partial analysis is flagged


def test_registry_support_levels() -> None:
    levels = {s.key: s.level for s in REGISTRY}
    assert {k for k, v in levels.items() if v == "full"} == {"python", "notebook", "typescript", "javascript"}
    assert {k for k, v in levels.items() if v == "standard"} == {
        "java",
        "kotlin",
        "go",
        "rust",
        "csharp",
        "php",
        "ruby",
        "swift",
    }
    assert {k for k, v in levels.items() if v == "partial"} == {"c", "cpp"}
    assert support_for("src/app.min.js") is None and support_for("types.d.ts") is None
    assert support_for("a/b/Main.KT".lower()).key == "kotlin"


def test_external_packages_by_ecosystem() -> None:
    deps = analyse_dependencies({**load("go"), **{f"java/{k}": v for k, v in load("java").items()}}, [])
    ecosystems = {(p.ecosystem, p.name) for p in deps.external.values()}
    assert ("go", "github.com/gin-gonic/gin") in ecosystems
    assert ("maven", "org.springframework") in ecosystems
    gin = next(p for p in deps.external.values() if p.name == "github.com/gin-gonic/gin")
    assert gin.tech and gin.tech["name"] == "Gin"

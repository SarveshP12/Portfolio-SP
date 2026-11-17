"""Call-graph resolution: direct, imported, aliased, module attributes, constructors, class methods,
inheritance/overrides, decorators, callbacks — and explicit unresolved records for dynamic calls."""

from __future__ import annotations

import pytest

from app.intelligence.architecture_analysis_service import build_graph
from app.intelligence.call_graph import ResolvedCall
from app.intelligence.code_analysis_service import AnalysedFile
from app.intelligence.dependency_analysis_service import analyse_dependencies
from app.intelligence.parsers.registry import support_for

PY = {
    "pkg/__init__.py": "",
    "pkg/util.py": "def helper(x):\n    return x\n\n\ndef other():\n    return 1\n",
    "pkg/shapes.py": (
        "class Shape:\n"
        "    def area(self):\n"
        "        return 0\n"
        "\n"
        "    def describe(self):\n"
        "        return self.area()\n"
        "\n"
        "\n"
        "class Square(Shape):\n"
        "    def __init__(self, s):\n"
        "        self.s = s\n"
        "\n"
        "    def area(self):\n"
        "        return self.s * self.s\n"
        "\n"
        "    def grow(self):\n"
        "        return super().area()\n"
    ),
    "pkg/main.py": (
        "from pkg.util import helper\n"
        "from pkg.util import other as alias_other\n"
        "from pkg import util\n"
        "from pkg.shapes import Square\n"
        "\n"
        "\n"
        "def local():\n"
        "    return 1\n"
        "\n"
        "\n"
        "def deco(fn):\n"
        "    return fn\n"
        "\n"
        "\n"
        "@deco\n"
        "def run(name):\n"
        "    local()\n"  # 17 direct
        "    helper(1)\n"  # 18 imported
        "    alias_other()\n"  # 19 alias
        "    util.helper(2)\n"  # 20 module attribute (submodule import)
        "    sq = Square(3)\n"  # 21 constructor
        "    sq.area()\n"  # 22 method via inferred type
        "    sq.describe()\n"  # 23 inherited method
        "    list(map(helper, [1]))\n"  # 24 callback (builtins skipped)
        "    getattr(util, name)()\n"  # 25 reflection → unresolved
        "    {'a': local}[name]()\n"  # 26 handler table → unresolved
        "    unknown_thing.go()\n"  # 27 unknown receiver → unresolved
    ),
}


def _sites(sources: dict[str, str]) -> list[ResolvedCall]:
    files = {}
    for p, s in sources.items():
        sup = support_for(p)
        assert sup is not None, p
        files[p] = AnalysedFile(p, "x" * 40, "source", sup.language, len(s), sup.parser(p, s), reused=False)
    return build_graph(files, analyse_dependencies(files, []), 10_000).call_sites


@pytest.fixture(scope="module")
def py_sites() -> list[ResolvedCall]:
    return _sites(PY)


def at(sites: list[ResolvedCall], path: str, line: int) -> list[ResolvedCall]:
    return [s for s in sites if s.path == path and s.line == line]


def one(sites, path, line) -> ResolvedCall:
    hits = [s for s in at(sites, path, line) if s.resolution != "override_dispatch"]
    assert len(hits) == 1, [(s.expression, s.resolution) for s in at(sites, path, line)]
    return hits[0]


@pytest.mark.parametrize(
    ("line", "callee", "resolution", "confidence"),
    [
        (17, "sym:pkg/main.py#local", "same_file", "high"),
        (18, "sym:pkg/util.py#helper", "import", "high"),
        (19, "sym:pkg/util.py#other", "import", "high"),
        (20, "sym:pkg/util.py#helper", "module_attribute", "high"),
        (21, "sym:pkg/shapes.py#Square.__init__", "constructor", "high"),
        (22, "sym:pkg/shapes.py#Square.area", "type_inferred", "medium"),
        (23, "sym:pkg/shapes.py#Shape.describe", "type_inferred", "medium"),
        (24, "sym:pkg/util.py#helper", "callback", "medium"),
    ],
)
def test_resolved_python_calls(py_sites, line, callee, resolution, confidence):
    s = one(py_sites, "pkg/main.py", line)
    assert (s.callee_key, s.resolution, s.confidence) == (callee, resolution, confidence)
    assert s.caller_key == "sym:pkg/main.py#run" and s.reason is None


def test_inherited_method_is_labelled_with_defining_class(py_sites):
    assert one(py_sites, "pkg/main.py", 23).callee_symbol == "Shape.describe"


def test_decorator_is_resolved(py_sites):
    deco = [s for s in py_sites if s.resolution == "decorator"]
    assert [(s.callee_key, s.confidence) for s in deco] == [("sym:pkg/main.py#deco", "high")]


def test_self_call_and_override_dispatch(py_sites):
    sites = at(py_sites, "pkg/shapes.py", 6)
    by_res = {s.resolution: s for s in sites}
    assert by_res["self_method"].callee_key == "sym:pkg/shapes.py#Shape.area"
    assert by_res["self_method"].confidence == "high"
    # Shape.describe → self.area() may reach Square.area at runtime: recorded at medium confidence.
    assert by_res["override_dispatch"].callee_key == "sym:pkg/shapes.py#Square.area"
    assert by_res["override_dispatch"].confidence == "medium"


def test_super_call(py_sites):
    s = one(py_sites, "pkg/shapes.py", 17)
    assert (s.callee_key, s.resolution, s.confidence) == ("sym:pkg/shapes.py#Shape.area", "super_method", "high")


@pytest.mark.parametrize(
    ("line", "reason"),
    [
        (25, "getattr"),
        (26, "subscripted lookup"),
        (27, "no statically known type"),
    ],
)
def test_dynamic_calls_are_explicitly_unresolved(py_sites, line, reason):
    s = one(py_sites, "pkg/main.py", line)
    assert s.confidence == "unresolved" and s.callee_key is None and reason in (s.reason or "")


def test_no_invented_edges(py_sites):
    """Every resolved edge points at a symbol that exists; builtins are never recorded."""
    keys = {
        f"sym:{p}#{q}"
        for p, q in [
            ("pkg/main.py", "local"),
            ("pkg/main.py", "deco"),
            ("pkg/main.py", "run"),
            ("pkg/util.py", "helper"),
            ("pkg/util.py", "other"),
            ("pkg/shapes.py", "Shape.area"),
            ("pkg/shapes.py", "Shape.describe"),
            ("pkg/shapes.py", "Square.__init__"),
            ("pkg/shapes.py", "Square.area"),
            ("pkg/shapes.py", "Square.grow"),
        ]
    }
    for s in py_sites:
        assert s.confidence == "unresolved" or s.callee_key in keys, s
    assert not any(s.expression in ("list", "map", "print") for s in py_sites)


def test_typescript_imports_aliases_and_classes():
    sites = _sites(
        {
            "src/math.ts": "export function add(a: number, b: number) { return a + b }\n"
            "export class Counter { inc() { return add(1, 1) } }\n",
            "src/app.ts": "import { add as plus, Counter } from './math'\n"
            "export function main(name: string) {\n"
            "  plus(1, 2)\n"
            "  const c = new Counter()\n"
            "  c.inc()\n"
            "  ;(window as any)[name]()\n"
            "}\n",
        }
    )
    got = {(s.line, s.resolution, s.confidence, s.callee_key) for s in sites if s.path == "src/app.ts"}
    assert (3, "import", "high", "sym:src/math.ts#add") in got
    assert any(line == 4 and res == "constructor" and conf == "high" for line, res, conf, _ in got)
    assert (5, "type_inferred", "medium", "sym:src/math.ts#Counter.inc") in got
    assert any(line == 6 and conf == "unresolved" for line, _, conf, _ in got)

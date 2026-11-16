"""Python static analysis with the standard-library `ast` module.

ast.parse only builds a syntax tree — it never imports or runs the module.
Detects imports, HTTP routes (FastAPI, Flask, Django), and entry points.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field

HTTP_METHODS = {"get", "post", "put", "patch", "delete", "head", "options", "websocket", "api_route"}


@dataclass
class Route:
    framework: str
    method: str
    path: str
    handler: str
    file: str
    line: int


@dataclass
class EntryPoint:
    kind: str
    file: str
    detail: str
    line: int | None = None


@dataclass
class PythonFileAnalysis:
    path: str
    imports: set[str] = field(default_factory=set)
    routes: list[Route] = field(default_factory=list)
    entry_points: list[EntryPoint] = field(default_factory=list)
    error: str | None = None


def _str(node: ast.AST | None) -> str | None:
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def _call_name(func: ast.AST) -> str | None:
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return None


def _kw(call: ast.Call, name: str) -> ast.AST | None:
    return next((k.value for k in call.keywords if k.arg == name), None)


def analyse_python(path: str, source: str) -> PythonFileAnalysis:
    result = PythonFileAnalysis(path)
    try:
        tree = ast.parse(source, filename=path)
    except (SyntaxError, ValueError, RecursionError, MemoryError) as exc:
        result.error = f"{type(exc).__name__}"
        return result

    # router variable -> (framework, prefix)
    routers: dict[str, tuple[str, str]] = {}

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            result.imports.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            result.imports.add(node.module.split(".")[0])
        elif isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
            ctor = _call_name(node.value.func)
            framework = {"FastAPI": "FastAPI", "APIRouter": "FastAPI", "Flask": "Flask", "Blueprint": "Flask"}.get(
                ctor or ""
            )
            if framework:
                prefix = _str(_kw(node.value, "prefix")) or _str(_kw(node.value, "url_prefix")) or ""
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        routers[target.id] = (framework, prefix)
                if ctor in ("FastAPI", "Flask"):
                    result.entry_points.append(
                        EntryPoint(f"{framework} application", path, f"{ctor}() instance", node.lineno)
                    )

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for dec in node.decorator_list:
                if not (isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute)):
                    continue
                owner = dec.func.value
                owner_name = owner.id if isinstance(owner, ast.Name) else None
                attr = dec.func.attr
                route_path = _str(dec.args[0]) if dec.args else _str(_kw(dec, "path")) or _str(_kw(dec, "rule"))
                if route_path is None:
                    continue
                framework, prefix = routers.get(owner_name or "", ("", ""))
                if attr in HTTP_METHODS and (framework or owner_name in ("app", "router", "api")):
                    result.routes.append(
                        Route(framework or "FastAPI", attr.upper(), prefix + route_path, node.name, path, node.lineno)
                    )
                elif attr == "route":
                    methods_node = _kw(dec, "methods")
                    methods = [m for m in (_str(e) for e in getattr(methods_node, "elts", [])) if m] or ["GET"]
                    for method in methods:
                        result.routes.append(
                            Route(
                                framework or "Flask", method.upper(), prefix + route_path, node.name, path, node.lineno
                            )
                        )
        elif isinstance(node, ast.Call):
            name = _call_name(node.func)
            if name in ("path", "re_path") and path.endswith("urls.py") and node.args:
                route_path = _str(node.args[0])
                if route_path is not None:
                    view = ast.unparse(node.args[1])[:120] if len(node.args) > 1 else "?"
                    result.routes.append(Route("Django", "ANY", "/" + route_path.lstrip("^"), view, path, node.lineno))
            elif (
                name == "run"
                and isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "uvicorn"
            ):
                app_target = _str(node.args[0]) if node.args else None
                result.entry_points.append(
                    EntryPoint("ASGI server", path, f"uvicorn.run({app_target or '…'})", node.lineno)
                )
        elif isinstance(node, ast.If):
            test = node.test
            if (
                isinstance(test, ast.Compare)
                and isinstance(test.left, ast.Name)
                and test.left.id == "__name__"
                and any(_str(c) == "__main__" for c in test.comparators)
            ):
                result.entry_points.append(EntryPoint("script", path, 'if __name__ == "__main__"', node.lineno))
    if path.endswith("__main__.py"):
        result.entry_points.append(EntryPoint("package main", path, "python -m <package>"))
    if path.endswith("manage.py") and "django" in result.imports:
        result.entry_points.append(EntryPoint("Django management", path, "manage.py"))
    return result

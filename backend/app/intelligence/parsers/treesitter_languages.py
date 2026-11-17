"""Tree-sitter extractors for Java, Kotlin, Go, Rust, C#, PHP, Ruby, Swift, C and C++.

Each language has its own handlers (`on_<node_type>`) because their syntax
trees differ substantially; they all emit the shared FileAnalysis shape (see
common.py) so the dependency, call-graph and documentation stages need no
language-specific code. Only syntax trees are built — nothing is executed.

Route detection covers the most common framework in each ecosystem; anything
not recognised is simply not reported as a route (never guessed).
"""

from __future__ import annotations

import importlib
import re
from functools import lru_cache
from typing import Any

from tree_sitter import Language, Node, Parser

from app.intelligence.parsers.common import ENV_NAME, cap, first_line, new_analysis

MAX_DEPTH = 400
HTTP_VERBS = ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS")


@lru_cache(maxsize=16)
def _parser(module: str, func: str) -> Parser:
    mod = importlib.import_module(module)
    return Parser(Language(getattr(mod, func)()))


class TSExtractor:
    language = ""
    module = ""
    func = "language"
    env_patterns: tuple[re.Pattern[str], ...] = ()
    framework_imports: tuple[tuple[str, str], ...] = ()  # (import prefix, framework)
    comment_types = ("comment", "line_comment", "block_comment")

    def __init__(self, path: str, source: str) -> None:
        self.path = path
        self.source = source
        self.src = source.encode("utf-8", "replace")
        self.out = new_analysis(self.language, f"tree-sitter-{self.module.removeprefix('tree_sitter_')}")
        self.scope: list[str] = []
        self.class_depths: list[int] = []

    # -- infrastructure ----------------------------------------------------------
    def run(self) -> dict[str, Any]:
        self.out["lines"] = self.source.count("\n") + 1
        try:
            tree = _parser(self.module, self.func).parse(self.src)
        except Exception as exc:  # noqa: BLE001 - recorded, never raised
            self.out["errors"].append(f"tree-sitter failed: {type(exc).__name__}")
            return self.out
        if tree.root_node.has_error:
            self.out["errors"].append("syntax errors present; analysis may be partial")
        self.visit(tree.root_node, 0)
        self.scan_env()
        self.post()
        return cap(self.out)

    def visit(self, node: Node, depth: int) -> None:
        if depth > MAX_DEPTH:
            return
        handler = getattr(self, f"on_{node.type}", None)
        pushed = handler(node) if handler is not None else None
        is_class = False
        if isinstance(pushed, tuple):
            pushed, is_class = pushed
        if pushed:
            self.scope.append(pushed)
            if is_class:
                self.class_depths.append(len(self.scope))
        for child in node.children:
            self.visit(child, depth + 1)
        if pushed:
            if is_class:
                self.class_depths.pop()
            self.scope.pop()

    def post(self) -> None:
        pass

    def text(self, node: Node | None, limit: int = 200) -> str:
        if node is None:
            return ""
        return self.src[node.start_byte : node.end_byte].decode("utf-8", "replace")[:limit]

    @staticmethod
    def line(node: Node) -> int:
        return node.start_point[0] + 1

    @staticmethod
    def field(node: Node, name: str) -> Node | None:
        return node.child_by_field_name(name)

    @staticmethod
    def child_of_type(node: Node, *types: str) -> Node | None:
        return next((c for c in node.children if c.type in types), None)

    @property
    def qual(self) -> str:
        return ".".join(self.scope) or "<module>"

    def class_scope(self) -> str | None:
        return ".".join(self.scope[: self.class_depths[-1]]) if self.class_depths else None

    def in_class(self) -> bool:
        return bool(self.class_depths) and self.class_depths[-1] == len(self.scope)

    def doc_for(self, node: Node) -> str | None:
        prev = node.prev_named_sibling
        lines: list[str] = []
        while (
            prev is not None
            and prev.type in self.comment_types
            and prev.end_point[0] >= node.start_point[0] - 1 - len(lines)
        ):
            lines.insert(0, self.text(prev, 600))
            prev = prev.prev_named_sibling
        if not lines:
            return None
        cleaned = re.sub(r"^\s*(/\*\*?|\*/|\*|///?|#|<summary>|</summary>)\s?", "", "\n".join(lines), flags=re.M)
        cleaned = re.sub(r"</?summary>|\*/", "", cleaned)
        return first_line(cleaned)

    def add_symbol(
        self,
        kind: str,
        name: str,
        node: Node,
        *,
        bases: list[str] | None = None,
        decorators: list[str] | None = None,
        params: list[str] | None = None,
        exported: bool = True,
        doc_node: Node | None = None,
    ) -> None:
        if not name:
            return
        self.out["symbols"].append(
            {
                "kind": kind,
                "name": name,
                "qualname": ".".join([*self.scope, name]),
                "start": self.line(node),
                "end": node.end_point[0] + 1,
                "doc": self.doc_for(doc_node or node),
                "bases": bases or [],
                "decorators": decorators or [],
                "params": params or [],
                "exported": exported,
            }
        )

    def add_import(
        self,
        module: str,
        node: Node,
        names: list[str] | None = None,
        aliases: list[tuple[str, str | None]] | None = None,
    ) -> None:
        module = module.strip()
        if not module:
            return
        self.out["imports"].append({"module": module, "names": names or [], "line": self.line(node), "level": 0})
        for local, name in aliases or []:
            if local:
                self.out["aliases"].append(
                    {"local": local, "module": module, "name": name, "level": 0, "line": self.line(node)}
                )
        for prefix, framework in self.framework_imports:
            if module.startswith(prefix):
                self.add_framework(framework, node)

    def add_framework(self, name: str, node: Node) -> None:
        if not any(f["name"] == name for f in self.out["frameworks"]):
            self.out["frameworks"].append({"name": name, "line": self.line(node)})

    def add_call(
        self,
        node: Node,
        callee: str,
        *,
        receiver: str | None = None,
        name: str | None = None,
        kind: str = "call",
        dynamic: str | None = None,
    ) -> None:
        record: dict[str, Any] = {
            "caller": self.qual,
            "callee": callee[:160],
            "line": self.line(node),
            "kind": kind,
            "class_scope": self.class_scope(),
        }
        if receiver is not None:
            record["receiver"] = receiver[:160]
        if name:
            record["name"] = name[:120]
        if dynamic:
            record["dynamic"] = dynamic
        self.out["calls"].append(record)

    def add_var_type(
        self, var: str, type_text: str, node: Node, scope: str | None = None, source: str = "declaration"
    ) -> None:
        type_text = re.sub(r"<.*", "", type_text.strip().lstrip("&*").strip())  # drop generics / references
        if var and type_text and type_text not in ("var", "val", "let", "auto", "_"):
            self.out["var_types"].append(
                {
                    "scope": scope or self.qual,
                    "var": var,
                    "type": type_text[:120],
                    "line": self.line(node),
                    "source": source,
                }
            )

    def add_endpoint(self, method: str, path: str, handler: str, framework: str, node: Node) -> None:
        self.out["endpoints"].append(
            {
                "method": method.upper(),
                "path": path[:200] or "/",
                "handler": handler[:120],
                "framework": framework,
                "line": self.line(node),
            }
        )

    def add_test(self, name: str, node: Node) -> None:
        self.out["tests"].append({"name": name[:120], "line": self.line(node)})

    def scan_env(self) -> None:
        """Environment-variable NAMES only, via language-specific accessor patterns."""
        seen: set[tuple[str, int]] = set()
        for pattern in self.env_patterns:
            for m in pattern.finditer(self.source):
                name = m.group(1)
                line = self.source.count("\n", 0, m.start()) + 1
                if ENV_NAME.match(name) and (name, line) not in seen:
                    seen.add((name, line))
                    self.out["env_vars"].append({"name": name, "line": line})

    @staticmethod
    def join_path(prefix: str, path: str) -> str:
        if not prefix:
            return path if path.startswith("/") else "/" + path
        return "/" + "/".join(p.strip("/") for p in (prefix, path) if p.strip("/"))

    def string_text(self, node: Node | None) -> str | None:
        """Literal string content, or None if the node is not a plain string literal."""
        if node is None:
            return None
        raw = self.text(node, 400).strip()
        if len(raw) >= 2 and raw[0] in "\"'`" and raw[-1] == raw[0]:
            return raw[1:-1]
        if raw.startswith('@"') and raw.endswith('"'):
            return raw[2:-1]
        return None


# ---------------------------------------------------------------------------
# Java
# ---------------------------------------------------------------------------

SPRING_MAPPINGS = {
    "GetMapping": "GET",
    "PostMapping": "POST",
    "PutMapping": "PUT",
    "DeleteMapping": "DELETE",
    "PatchMapping": "PATCH",
    "RequestMapping": "ANY",
}
JAXRS_VERBS = {"GET", "POST", "PUT", "DELETE", "PATCH"}


class JavaExtractor(TSExtractor):
    language = "Java"
    module = "tree_sitter_java"
    env_patterns = (re.compile(r'System\.getenv\(\s*"([A-Za-z0-9_]+)"'),)
    framework_imports = (
        ("org.springframework", "Spring"),
        ("jakarta.ws.rs", "JAX-RS"),
        ("javax.ws.rs", "JAX-RS"),
        ("io.micronaut", "Micronaut"),
        ("io.quarkus", "Quarkus"),
        ("org.junit", "JUnit"),
    )

    def __init__(self, path: str, source: str) -> None:
        super().__init__(path, source)
        self.class_prefix: list[str] = []

    def annotations(self, node: Node) -> list[tuple[str, str | None]]:
        mods = self.child_of_type(node, "modifiers")
        out = []
        for a in mods.children if mods is not None else []:
            if a.type in ("annotation", "marker_annotation"):
                name = self.text(self.field(a, "name")).rsplit(".", 1)[-1]
                arg = None
                args = self.field(a, "arguments")
                if args is not None:
                    for c in args.named_children:
                        target = self.field(c, "value") if c.type == "element_value_pair" else c
                        key = self.text(self.field(c, "key")) if c.type == "element_value_pair" else "value"
                        if key in ("value", "path") and arg is None:
                            arg = self.string_text(target) or (
                                self.string_text(target.named_children[0])
                                if target is not None and target.named_children
                                else None
                            )
                out.append((name, arg))
        return out

    def on_package_declaration(self, node: Node) -> None:
        self.out["namespace"] = self.text(node).removeprefix("package").strip().rstrip(";").strip()

    def on_import_declaration(self, node: Node) -> None:
        target = self.text(node).removeprefix("import").strip().rstrip(";").removeprefix("static ").strip()
        last = target.rsplit(".", 1)[-1]
        self.add_import(target, node, [] if last == "*" else [last], [] if last == "*" else [(last, last)])

    def _type_decl(self, node: Node) -> tuple[str, bool]:
        name = self.text(self.field(node, "name"))
        bases = []
        sup = self.field(node, "superclass")
        if sup is not None:
            bases.append(self.text(sup).removeprefix("extends").strip())
        interfaces = self.field(node, "interfaces") or self.child_of_type(node, "super_interfaces")
        if interfaces is not None:
            bases += [self.text(t) for t in (self.child_of_type(interfaces, "type_list") or interfaces).named_children]
        anns = self.annotations(node)
        prefix = next((arg for n, arg in anns if n in ("RequestMapping", "Path") and arg), "")
        self.class_prefix.append(prefix or "")
        if any(n in ("RestController", "Controller") for n, _ in anns):
            self.add_framework("Spring", node)
        self.add_symbol("class", name, node, bases=bases, decorators=[n for n, _ in anns])
        return name, True

    on_class_declaration = _type_decl
    on_interface_declaration = _type_decl
    on_enum_declaration = _type_decl
    on_record_declaration = _type_decl

    def post_class(self) -> None:
        if self.class_prefix:
            self.class_prefix.pop()

    def _method(self, node: Node) -> str:
        name = self.text(self.field(node, "name")) or "<init>"
        params = []
        fps = self.field(node, "parameters")
        for p in fps.named_children if fps is not None else []:
            pname = self.text(self.field(p, "name"))
            if pname:
                params.append(pname)
                self.add_var_type(
                    pname, self.text(self.field(p, "type")), p, scope=".".join([*self.scope, name]), source="parameter"
                )
        anns = self.annotations(node)
        self.add_symbol(
            "method" if self.in_class() else "function", name, node, params=params, decorators=[n for n, _ in anns]
        )
        prefix = self.class_prefix[-1] if self.class_prefix else ""
        for ann, arg in anns:
            verb = SPRING_MAPPINGS.get(ann) or (ann if ann in JAXRS_VERBS else None)
            if verb:
                path = arg if ann in SPRING_MAPPINGS else next((a for n, a in anns if n == "Path" and a), "")
                self.add_endpoint(
                    verb,
                    self.join_path(prefix, path or ""),
                    name,
                    "Spring" if ann in SPRING_MAPPINGS else "JAX-RS",
                    node,
                )
            if ann in ("Test", "ParameterizedTest"):
                self.add_test(".".join([*self.scope, name]), node)
        return name

    on_method_declaration = _method
    on_constructor_declaration = _method

    def on_field_declaration(self, node: Node) -> None:
        cls = self.class_scope()
        for d in node.named_children:
            if d.type == "variable_declarator":
                self.add_var_type(
                    f"this.{self.text(self.field(d, 'name'))}",
                    self.text(self.field(node, "type")),
                    d,
                    scope=cls,
                    source="field",
                )

    def on_local_variable_declaration(self, node: Node) -> None:
        for d in node.named_children:
            if d.type == "variable_declarator":
                self.add_var_type(self.text(self.field(d, "name")), self.text(self.field(node, "type")), d)

    def on_method_invocation(self, node: Node) -> None:
        name = self.text(self.field(node, "name"))
        obj = self.field(node, "object")
        receiver = self.text(obj) if obj is not None else None
        dynamic = (
            "method called on the result of another call"
            if obj is not None and obj.type == "method_invocation"
            else None
        )
        if name in ("invoke",) and receiver and "Method" in receiver:
            dynamic = "reflection (Method.invoke)"
        self.add_call(node, f"{receiver}.{name}" if receiver else name, receiver=receiver, name=name, dynamic=dynamic)

    def on_object_creation_expression(self, node: Node) -> None:
        t = self.text(self.field(node, "type"))
        self.add_call(node, t, name=re.sub(r"<.*", "", t).rsplit(".", 1)[-1], kind="new")

    def visit(self, node: Node, depth: int) -> None:
        super().visit(node, depth)
        if node.type in ("class_declaration", "interface_declaration", "enum_declaration", "record_declaration"):
            self.post_class()


# ---------------------------------------------------------------------------
# Kotlin
# ---------------------------------------------------------------------------


class KotlinExtractor(TSExtractor):
    language = "Kotlin"
    module = "tree_sitter_kotlin"
    env_patterns = (re.compile(r'System\.getenv\(\s*"([A-Za-z0-9_]+)"'),)
    framework_imports = (
        ("io.ktor", "Ktor"),
        ("org.springframework", "Spring"),
        ("org.junit", "JUnit"),
        ("androidx.", "Android Jetpack"),
        ("android.", "Android"),
    )

    def on_package_header(self, node: Node) -> None:
        self.out["namespace"] = self.text(node).removeprefix("package").strip()

    def on_import(self, node: Node) -> None:
        qid = self.child_of_type(node, "qualified_identifier")
        target = self.text(qid) if qid is not None else self.text(node).removeprefix("import").strip()
        alias_node = next((c for c in node.named_children if c.type == "identifier"), None)
        last = target.rsplit(".", 1)[-1]
        local = self.text(alias_node) if alias_node is not None else last
        wildcard = self.text(node).rstrip().endswith("*")
        self.add_import(
            target + (".*" if wildcard else ""), node, [] if wildcard else [local], [] if wildcard else [(local, last)]
        )

    def _class(self, node: Node) -> tuple[str, bool]:
        name = self.text(self.field(node, "name") or self.child_of_type(node, "identifier", "type_identifier"))
        bases = []
        spec = self.child_of_type(node, "delegation_specifiers")
        for d in spec.named_children if spec is not None else []:
            ut = d.named_children[0] if d.named_children else d
            if ut.type == "constructor_invocation":
                ut = ut.named_children[0]
            bases.append(self.text(ut))
        self.add_symbol("class", name, node, bases=bases)
        # Primary-constructor properties: `class X(private val repo: Repo)`
        ctor = self.child_of_type(node, "primary_constructor")
        params = self.child_of_type(ctor, "class_parameters") if ctor is not None else None
        for p in params.named_children if params is not None else []:
            ident = self.child_of_type(p, "identifier")
            typ = self.child_of_type(p, "user_type", "nullable_type")
            if ident is not None and typ is not None:
                self.add_var_type(
                    f"this.{self.text(ident)}", self.text(typ), p, scope=".".join([*self.scope, name]), source="field"
                )
                self.add_var_type(
                    self.text(ident), self.text(typ), p, scope=".".join([*self.scope, name]), source="field"
                )
        return name, True

    on_class_declaration = _class
    on_object_declaration = _class

    def on_function_declaration(self, node: Node) -> str:
        name = self.text(self.field(node, "name") or self.child_of_type(node, "identifier"))
        anns = [self.text(a).lstrip("@").split("(")[0] for a in self._annotations(node)]
        params = []
        fvp = self.child_of_type(node, "function_value_parameters")
        for p in fvp.named_children if fvp is not None else []:
            ident = self.child_of_type(p, "identifier")
            typ = self.child_of_type(p, "user_type", "nullable_type")
            if ident is not None:
                params.append(self.text(ident))
                if typ is not None:
                    self.add_var_type(
                        self.text(ident), self.text(typ), p, scope=".".join([*self.scope, name]), source="parameter"
                    )
        self.add_symbol("method" if self.in_class() else "function", name, node, params=params, decorators=anns)
        for ann in self._annotations(node):
            a = self.text(ann).lstrip("@")
            m = re.match(r"(Get|Post|Put|Delete|Patch|Request)Mapping(?:\(\s*\"([^\"]*)\")?", a)
            if m:
                verb = "ANY" if m.group(1) == "Request" else m.group(1).upper()
                self.add_endpoint(verb, self.join_path("", m.group(2) or ""), name, "Spring", node)
            if a.startswith("Test"):
                self.add_test(".".join([*self.scope, name]), node)
        return name

    def _annotations(self, node: Node) -> list[Node]:
        mods = self.child_of_type(node, "modifiers")
        return [a for a in (mods.named_children if mods is not None else []) if a.type == "annotation"]

    def on_property_declaration(self, node: Node) -> None:
        var = self.child_of_type(node, "variable_declaration")
        value = next((c for c in node.named_children if c.type == "call_expression"), None)
        if var is not None and value is not None and value.named_children:
            callee = value.named_children[0]
            if callee.type == "identifier" and self.text(callee)[:1].isupper():
                self.add_var_type(
                    self.text(self.child_of_type(var, "identifier")), self.text(callee), node, source="constructor"
                )

    def _kt_name(self, callee: Node) -> tuple[str, str | None]:
        if callee.type == "navigation_expression":
            parts = list(callee.named_children)
            return (self.text(parts[-1]).lstrip(".?") if len(parts) > 1 else ""), (self.text(parts[0]) if parts else "")
        return self.text(callee), None

    def on_call_expression(self, node: Node) -> None:
        callee = node.named_children[0] if node.named_children else None
        if callee is None:
            return
        if callee.type == "call_expression":
            # `get("/x") { … }`: a trailing lambda wraps the real call; check it for a Ktor route.
            if self.child_of_type(node, "annotated_lambda") is not None and callee.named_children:
                inner = callee.named_children[0]
                name, _ = self._kt_name(inner)
                args = self.child_of_type(callee, "value_arguments")
                first = args.named_children[0] if args is not None and args.named_children else None
                path = self.string_text(first.named_children[0]) if first is not None and first.named_children else None
                if name.upper() in HTTP_VERBS and path is not None:
                    self.add_endpoint(name.upper(), self.join_path("", path), "lambda", "Ktor", node)
            return
        if callee.type == "navigation_expression":
            name, receiver = self._kt_name(callee)
            parts = list(callee.named_children)
            dyn = (
                "method called on the result of another call" if parts and parts[0].type == "call_expression" else None
            )
            self.add_call(node, f"{receiver}.{name}", receiver=receiver, name=name, dynamic=dyn)
        elif callee.type == "identifier":
            name = self.text(callee)
            self.add_call(node, name, name=name, kind="call")
        else:
            self.add_call(node, self.text(callee), dynamic="callee is a computed expression")


# ---------------------------------------------------------------------------
# Go
# ---------------------------------------------------------------------------

GO_ROUTE_METHODS = {
    **{v: v for v in HTTP_VERBS},
    **{v.capitalize(): v for v in HTTP_VERBS},
    "HandleFunc": "ANY",
    "Handle": "ANY",
    "Any": "ANY",
}


class GoExtractor(TSExtractor):
    language = "Go"
    module = "tree_sitter_go"
    env_patterns = (re.compile(r'os\.(?:Getenv|LookupEnv)\(\s*"([A-Za-z0-9_]+)"'),)
    framework_imports = (
        ("github.com/gin-gonic/gin", "Gin"),
        ("github.com/labstack/echo", "Echo"),
        ("github.com/gofiber/fiber", "Fiber"),
        ("github.com/go-chi/chi", "chi"),
        ("github.com/gorilla/mux", "Gorilla mux"),
        ("net/http", "net/http"),
        ("google.golang.org/grpc", "gRPC"),
    )

    def on_package_clause(self, node: Node) -> None:
        self.out["namespace"] = self.text(node).removeprefix("package").strip()

    def on_import_spec(self, node: Node) -> None:
        path = (self.string_text(self.field(node, "path")) or "").strip()
        alias = self.text(self.field(node, "name")) or path.rsplit("/", 1)[-1]
        if alias.startswith("v") and alias[1:].isdigit() and "/" in path:  # module/v2 → package name before it
            alias = path.rsplit("/", 2)[-2]
        self.add_import(path, node, [alias], [(alias, None)] if alias not in ("_", ".") else [])

    def on_type_spec(self, node: Node) -> None:
        name = self.text(self.field(node, "name"))
        t = self.field(node, "type")
        if t is not None and t.type in ("struct_type", "interface_type"):
            bases = []
            if t.type == "struct_type":  # embedded fields act like inheritance
                fl = self.child_of_type(t, "field_declaration_list")
                for f in fl.named_children if fl is not None else []:
                    if f.type == "field_declaration" and self.field(f, "name") is None:
                        bases.append(self.text(self.field(f, "type")).lstrip("*"))
                    elif f.type == "field_declaration":
                        self.add_var_type(
                            f"this.{self.text(self.field(f, 'name'))}",
                            self.text(self.field(f, "type")),
                            f,
                            scope=name,
                            source="field",
                        )
            self.add_symbol("class", name, node, bases=bases, doc_node=node.parent or node)

    def on_function_declaration(self, node: Node) -> str:
        name = self.text(self.field(node, "name"))
        self.add_symbol("function", name, node, params=self._params(node, name))
        if name.startswith(("Test", "Benchmark")) and self.path.endswith("_test.go"):
            self.add_test(name, node)
        return name

    def on_method_declaration(self, node: Node) -> tuple[str, bool]:
        recv = self.field(node, "receiver")
        rtype = ""
        rname = ""
        for p in recv.named_children if recv is not None else []:
            rtype = self.text(self.field(p, "type")).lstrip("*")
            rname = self.text(self.field(p, "name"))
        name = self.text(self.field(node, "name"))
        # Methods are attached to their receiver type: qualname Type.method.
        self.scope.append(rtype or "?")
        self.class_depths.append(len(self.scope))
        self.add_symbol("method", name, node, params=self._params(node, name))
        if rname:
            self.add_var_type(rname, rtype, node, scope=f"{rtype}.{name}", source="receiver")
        self.class_depths.pop()
        self.scope.pop()
        return f"{rtype}.{name}" if rtype else name, False

    def _params(self, node: Node, qual: str) -> list[str]:
        out = []
        ps = self.field(node, "parameters")
        for p in ps.named_children if ps is not None else []:
            for ident in [c for c in p.children if c.type == "identifier"]:
                out.append(self.text(ident))
                self.add_var_type(
                    self.text(ident),
                    self.text(self.field(p, "type")),
                    p,
                    scope=".".join([*self.scope, qual]),
                    source="parameter",
                )
        return out

    def on_short_var_declaration(self, node: Node) -> None:
        left, right = self.field(node, "left"), self.field(node, "right")
        if left is None or right is None or not left.named_children or not right.named_children:
            return
        val = right.named_children[0]
        if val.type == "unary_expression":
            val = val.named_children[0] if val.named_children else val
        if val.type == "composite_literal":
            self.add_var_type(
                self.text(left.named_children[0]), self.text(self.field(val, "type")), node, source="constructor"
            )

    def on_call_expression(self, node: Node) -> None:
        fn = self.field(node, "function")
        if fn is None:
            return
        if fn.type == "selector_expression":
            receiver = self.text(self.field(fn, "operand"))
            name = self.text(self.field(fn, "field"))
            self.add_call(node, f"{receiver}.{name}", receiver=receiver, name=name)
            args = self.field(node, "arguments")
            named = args.named_children if args is not None else []
            path = self.string_text(named[0]) if named else None
            if name in GO_ROUTE_METHODS and path is not None and path.startswith("/"):
                handler = self.text(named[-1]) if len(named) > 1 else ""
                self.add_endpoint(GO_ROUTE_METHODS[name], path, handler, "Go HTTP", node)
            for a in named[1:]:
                if a.type in ("identifier", "selector_expression"):
                    self._callback(node, a)
        elif fn.type == "identifier":
            self.add_call(node, self.text(fn), name=self.text(fn))
        else:
            self.add_call(node, self.text(fn), dynamic="callee is a computed expression")

    def _callback(self, node: Node, arg: Node) -> None:
        if arg.type == "selector_expression":
            self.add_call(
                node,
                self.text(arg),
                receiver=self.text(self.field(arg, "operand")),
                name=self.text(self.field(arg, "field")),
                kind="callback",
            )
        else:
            self.add_call(node, self.text(arg), name=self.text(arg), kind="callback")


# ---------------------------------------------------------------------------
# Rust
# ---------------------------------------------------------------------------

ACTIX_ATTRS = {"get", "post", "put", "patch", "delete", "head"}


class RustExtractor(TSExtractor):
    language = "Rust"
    module = "tree_sitter_rust"
    env_patterns = (re.compile(r'env::var(?:_os)?\(\s*"([A-Za-z0-9_]+)"'), re.compile(r'env!\(\s*"([A-Za-z0-9_]+)"'))
    framework_imports = (
        ("actix_web", "Actix Web"),
        ("axum", "Axum"),
        ("rocket", "Rocket"),
        ("warp", "warp"),
        ("tokio", "Tokio"),
        ("tonic", "tonic"),
    )

    def __init__(self, path: str, source: str) -> None:
        super().__init__(path, source)
        self.impl_type: list[str] = []

    def on_mod_item(self, node: Node) -> None:
        if self.child_of_type(node, "declaration_list") is None:  # `mod foo;` → foo.rs / foo/mod.rs
            name = self.text(self.field(node, "name"))
            self.add_import(f"mod:{name}", node, [name], [(name, None)])

    def on_use_declaration(self, node: Node) -> None:
        arg = self.field(node, "argument")
        for path, local in self._expand_use(arg, ""):
            last = path.rsplit("::", 1)[-1]
            self.add_import(path, node, [local], [(local, last if last != local or "::" in path else None)])

    def _expand_use(self, node: Node | None, prefix: str) -> list[tuple[str, str]]:
        if node is None:
            return []
        if node.type == "scoped_use_list":
            base = self.text(self.field(node, "path"))
            return self._expand_use(self.field(node, "list"), f"{prefix}{base}::")
        if node.type == "use_list":
            out = []
            for c in node.named_children:
                out += self._expand_use(c, prefix)
            return out
        if node.type == "use_as_clause":
            path = self.text(self.field(node, "path"))
            return [(prefix + path, self.text(self.field(node, "alias")))]
        if node.type == "use_wildcard":
            return [(prefix + self.text(node).rstrip("*").rstrip(":") + "::*", "*")]
        path = self.text(node)
        return [(prefix + path, path.rsplit("::", 1)[-1])]

    def _attrs(self, node: Node) -> list[str]:
        out: list[str] = []
        prev = node.prev_named_sibling
        while prev is not None and prev.type in ("attribute_item", "line_comment", "block_comment"):
            if prev.type == "attribute_item":
                out.insert(0, self.text(prev).strip("#[]"))
            prev = prev.prev_named_sibling
        return out

    def on_struct_item(self, node: Node) -> None:
        name = self.text(self.field(node, "name"))
        self.add_symbol("class", name, node, decorators=self._attrs(node))
        body = self.field(node, "body")
        for f in body.named_children if body is not None else []:
            if f.type == "field_declaration":
                self.add_var_type(
                    f"this.{self.text(self.field(f, 'name'))}",
                    self.text(self.field(f, "type")),
                    f,
                    scope=name,
                    source="field",
                )

    on_enum_item = on_struct_item

    def on_trait_item(self, node: Node) -> tuple[str, bool]:
        name = self.text(self.field(node, "name"))
        self.add_symbol("class", name, node, decorators=self._attrs(node))
        return name, True

    def on_impl_item(self, node: Node) -> tuple[str, bool]:
        t = re.sub(r"<.*", "", self.text(self.field(node, "type")))
        trait = self.text(self.field(node, "trait"))
        if trait:
            # `impl Trait for Type` — record the trait as a base of the type.
            self.out["implements"] = [
                *self.out.get("implements", []),
                {"type": t, "trait": trait, "line": self.line(node)},
            ]
        return t, True

    def on_function_item(self, node: Node) -> str:
        name = self.text(self.field(node, "name"))
        attrs = self._attrs(node)
        params = []
        ps = self.field(node, "parameters")
        for p in ps.named_children if ps is not None else []:
            if p.type == "parameter":
                pn = self.text(self.field(p, "pattern"))
                params.append(pn)
                self.add_var_type(
                    pn, self.text(self.field(p, "type")), p, scope=".".join([*self.scope, name]), source="parameter"
                )
        self.add_symbol("method" if self.in_class() else "function", name, node, params=params, decorators=attrs)
        for a in attrs:
            m = re.match(r"(?:actix_web::)?(get|post|put|patch|delete|head)\(\s*\"([^\"]*)\"", a)
            if m and m.group(1) in ACTIX_ATTRS:
                self.add_endpoint(m.group(1).upper(), m.group(2), name, "Actix Web", node)
            if a in ("test", "tokio::test") or a.startswith("test"):
                self.add_test(".".join([*self.scope, name]), node)
        return name

    def on_let_declaration(self, node: Node) -> None:
        pattern = self.text(self.field(node, "pattern"))
        typ = self.field(node, "type")
        value = self.field(node, "value")
        if typ is not None:
            self.add_var_type(pattern, self.text(typ), node)
        elif value is not None and value.type == "call_expression":
            fn = self.field(value, "function")
            if fn is not None and fn.type == "scoped_identifier":
                owner = self.text(self.field(fn, "path"))
                if owner[:1].isupper():  # Type::new(...) / Type::from_x(...)
                    self.add_var_type(pattern, owner, node, source="constructor")
        elif value is not None and value.type == "struct_expression":
            self.add_var_type(pattern, self.text(self.field(value, "name")), node, source="constructor")

    def on_call_expression(self, node: Node) -> None:
        fn = self.field(node, "function")
        if fn is None:
            return
        args = self.field(node, "arguments")
        named = args.named_children if args is not None else []
        if fn.type == "scoped_identifier":
            owner, name = self.text(self.field(fn, "path")), self.text(self.field(fn, "name"))
            self.add_call(
                node,
                f"{owner}::{name}",
                receiver=owner,
                name=name,
                kind="new" if name == "new" and owner[:1].isupper() else "call",
            )
        elif fn.type == "field_expression":
            recv = self.field(fn, "value")
            name = self.text(self.field(fn, "field"))
            dyn = (
                "method called on the result of another call"
                if recv is not None and recv.type == "call_expression"
                else None
            )
            self.add_call(node, self.text(fn), receiver=self.text(recv), name=name, dynamic=dyn)
            if name == "route" and named:  # axum: .route("/x", get(handler))
                path = self.string_text(named[0])
                for h in named[1:]:
                    if h.type == "call_expression" and path:
                        verb = self.text(self.field(h, "function"))
                        if verb.upper() in HTTP_VERBS:
                            inner = self.field(h, "arguments")
                            handler = (
                                self.text(inner.named_children[0]) if inner is not None and inner.named_children else ""
                            )
                            self.add_endpoint(verb.upper(), path, handler, "Axum", node)
        elif fn.type == "identifier":
            self.add_call(node, self.text(fn), name=self.text(fn))
        else:
            self.add_call(node, self.text(fn), dynamic="callee is a computed expression")
        for a in named:
            if a.type == "identifier" and self.text(a)[:1].islower():
                self.add_call(node, self.text(a), name=self.text(a), kind="callback")

    def on_struct_expression(self, node: Node) -> None:
        name = self.text(self.field(node, "name"))
        self.add_call(node, name, name=name.rsplit("::", 1)[-1], kind="new")


# ---------------------------------------------------------------------------
# C#
# ---------------------------------------------------------------------------

ASPNET_ATTRS = {"HttpGet": "GET", "HttpPost": "POST", "HttpPut": "PUT", "HttpDelete": "DELETE", "HttpPatch": "PATCH"}


class CSharpExtractor(TSExtractor):
    language = "C#"
    module = "tree_sitter_c_sharp"
    env_patterns = (
        re.compile(r'Environment\.GetEnvironmentVariable\(\s*"([A-Za-z0-9_]+)"'),
        re.compile(r'Configuration\[\s*"([A-Z0-9_]+)"\s*\]'),
    )
    framework_imports = (
        ("Microsoft.AspNetCore", "ASP.NET Core"),
        ("Microsoft.EntityFrameworkCore", "Entity Framework Core"),
        ("Xunit", "xUnit"),
        ("NUnit", "NUnit"),
        ("UnityEngine", "Unity"),
    )

    def __init__(self, path: str, source: str) -> None:
        super().__init__(path, source)
        self.route_prefix: list[str] = []
        self.namespaces: list[str] = []

    def attrs(self, node: Node) -> list[tuple[str, str | None]]:
        out = []
        for al in [c for c in node.children if c.type == "attribute_list"]:
            for a in al.named_children:
                if a.type == "attribute":
                    name = self.text(self.field(a, "name")).rsplit(".", 1)[-1]
                    args = self.child_of_type(a, "attribute_argument_list")
                    arg = None
                    if args is not None and args.named_children:
                        first = args.named_children[0]
                        arg = self.string_text(first.named_children[0] if first.named_children else first)
                    out.append((name, arg))
        return out

    def on_using_directive(self, node: Node) -> None:
        target = self.text(node).removeprefix("using").removeprefix(" static").strip().rstrip(";").strip()
        if "=" in target:
            local, real = (x.strip() for x in target.split("=", 1))
            self.add_import(real, node, [local], [(local, real.rsplit(".", 1)[-1])])
        else:
            self.add_import(target, node, [], [])

    def _namespace(self, node: Node) -> None:
        name = self.text(self.field(node, "name"))
        self.out["namespace"] = name
        self.namespaces.append(name)

    on_namespace_declaration = _namespace
    on_file_scoped_namespace_declaration = _namespace

    def _type(self, node: Node) -> tuple[str, bool]:
        name = self.text(self.field(node, "name"))
        bases = []
        bl = self.child_of_type(node, "base_list")
        for b in bl.named_children if bl is not None else []:
            bases.append(re.sub(r"<.*", "", self.text(b)))
        attrs = self.attrs(node)
        prefix = next((arg for n, arg in attrs if n == "Route" and arg), "") or ""
        self.route_prefix.append(prefix.replace("[controller]", name.removesuffix("Controller").lower()))
        self.add_symbol("class", name, node, bases=bases, decorators=[n for n, _ in attrs])
        return name, True

    on_class_declaration = _type
    on_interface_declaration = _type
    on_struct_declaration = _type
    on_record_declaration = _type

    def visit(self, node: Node, depth: int) -> None:
        super().visit(node, depth)
        is_type = node.type in (
            "class_declaration",
            "interface_declaration",
            "struct_declaration",
            "record_declaration",
        )
        if is_type and self.route_prefix:
            self.route_prefix.pop()

    def _method(self, node: Node) -> str:
        name = self.text(self.field(node, "name"))
        params = []
        pl = self.field(node, "parameters")
        for p in pl.named_children if pl is not None else []:
            pn = self.text(self.field(p, "name"))
            if pn:
                params.append(pn)
                self.add_var_type(
                    pn, self.text(self.field(p, "type")), p, scope=".".join([*self.scope, name]), source="parameter"
                )
        attrs = self.attrs(node)
        self.add_symbol("method", name, node, params=params, decorators=[n for n, _ in attrs])
        prefix = self.route_prefix[-1] if self.route_prefix else ""
        for a, arg in attrs:
            if a in ASPNET_ATTRS:
                path = next((x for n, x in attrs if n == "Route" and x), None) or arg or ""
                self.add_endpoint(ASPNET_ATTRS[a], self.join_path(prefix, path), name, "ASP.NET Core", node)
            if a in ("Fact", "Theory", "Test", "TestMethod", "TestCase"):
                self.add_test(".".join([*self.scope, name]), node)
        return name

    on_method_declaration = _method
    on_constructor_declaration = _method

    def on_field_declaration(self, node: Node) -> None:
        vd = self.child_of_type(node, "variable_declaration")
        if vd is None:
            return
        t = self.text(self.field(vd, "type"))
        for d in vd.named_children:
            if d.type == "variable_declarator":
                self.add_var_type(
                    f"this.{self.text(self.field(d, 'name'))}", t, d, scope=self.class_scope(), source="field"
                )
                self.add_var_type(self.text(self.field(d, "name")), t, d, scope=self.class_scope(), source="field")

    def on_variable_declaration(self, node: Node) -> None:
        if node.parent is not None and node.parent.type == "field_declaration":
            return
        t = self.text(self.field(node, "type"))
        for d in node.named_children:
            if d.type == "variable_declarator":
                init = next((c for c in d.named_children if c.type == "object_creation_expression"), None)
                if t == "var" and init is not None:
                    self.add_var_type(
                        self.text(self.field(d, "name")), self.text(self.field(init, "type")), d, source="constructor"
                    )
                elif t != "var":
                    self.add_var_type(self.text(self.field(d, "name")), t, d)

    def on_invocation_expression(self, node: Node) -> None:
        fn = self.field(node, "function")
        if fn is None:
            return
        if fn.type == "member_access_expression":
            recv = self.field(fn, "expression")
            name = self.text(self.field(fn, "name"))
            self.add_call(
                node,
                self.text(fn),
                receiver=self.text(recv),
                name=name,
                dynamic="method called on the result of another call"
                if recv is not None and recv.type == "invocation_expression"
                else None,
            )
            args = self.field(node, "arguments")
            named = args.named_children if args is not None else []
            if name.startswith("Map") and name[3:].upper() in HTTP_VERBS and named:
                first = named[0].named_children[0] if named[0].named_children else named[0]
                path = self.string_text(first)
                if path is not None:
                    self.add_endpoint(name[3:].upper(), path, "lambda", "ASP.NET Core minimal API", node)
        elif fn.type in ("identifier", "generic_name"):
            self.add_call(node, self.text(fn), name=self.text(fn).split("<")[0])
        else:
            self.add_call(node, self.text(fn), dynamic="callee is a computed expression")

    def on_object_creation_expression(self, node: Node) -> None:
        t = self.text(self.field(node, "type"))
        self.add_call(node, t, name=re.sub(r"<.*", "", t).rsplit(".", 1)[-1], kind="new")


# ---------------------------------------------------------------------------
# PHP
# ---------------------------------------------------------------------------


class PhpExtractor(TSExtractor):
    language = "PHP"
    module = "tree_sitter_php"
    func = "language_php"
    env_patterns = (
        re.compile(r"getenv\(\s*['\"]([A-Za-z0-9_]+)['\"]"),
        re.compile(r"\benv\(\s*['\"]([A-Z0-9_]+)['\"]"),
        re.compile(r"\$_ENV\[\s*['\"]([A-Za-z0-9_]+)['\"]"),
    )
    framework_imports = (
        ("Illuminate\\", "Laravel"),
        ("Symfony\\", "Symfony"),
        ("Slim\\", "Slim"),
        ("PHPUnit\\", "PHPUnit"),
    )

    def on_namespace_definition(self, node: Node) -> None:
        self.out["namespace"] = self.text(self.field(node, "name"))

    def on_namespace_use_clause(self, node: Node) -> None:
        qn = self.child_of_type(node, "qualified_name", "name")
        target = self.text(qn).lstrip("\\")
        alias = self.field(node, "alias")
        local = self.text(alias) if alias is not None else target.rsplit("\\", 1)[-1]
        self.add_import(target, node, [local], [(local, target.rsplit("\\", 1)[-1])])

    def _type(self, node: Node) -> tuple[str, bool]:
        name = self.text(self.field(node, "name"))
        bases = []
        for clause in node.children:
            if clause.type in ("base_clause", "class_interface_clause"):
                bases += [self.text(n).lstrip("\\") for n in clause.named_children]
        self.add_symbol("class", name, node, bases=bases)
        return name, True

    on_class_declaration = _type
    on_interface_declaration = _type
    on_trait_declaration = _type

    def _function(self, node: Node) -> str:
        name = self.text(self.field(node, "name"))
        params = []
        ps = self.field(node, "parameters")
        for p in ps.named_children if ps is not None else []:
            pn = self.text(self.field(p, "name")).lstrip("$")
            if pn:
                params.append(pn)
                if self.field(p, "type") is not None:
                    self.add_var_type(
                        pn,
                        self.text(self.field(p, "type")).lstrip("?\\"),
                        p,
                        scope=".".join([*self.scope, name]),
                        source="parameter",
                    )
        self.add_symbol("method" if self.in_class() else "function", name, node, params=params)
        if name.startswith("test") and self.in_class():
            self.add_test(".".join([*self.scope, name]), node)
        return name

    on_function_definition = _function
    on_method_declaration = _function

    def on_assignment_expression(self, node: Node) -> None:
        left, right = self.field(node, "left"), self.field(node, "right")
        if left is not None and right is not None and right.type == "object_creation_expression":
            cls = self.child_of_type(right, "name", "qualified_name")
            self.add_var_type(self.text(left).lstrip("$"), self.text(cls).lstrip("\\"), node, source="constructor")

    def on_function_call_expression(self, node: Node) -> None:
        fn = self.field(node, "function")
        self.add_call(
            node,
            self.text(fn),
            name=self.text(fn).rsplit("\\", 1)[-1],
            dynamic=None if fn is not None and fn.type in ("name", "qualified_name") else "variable function call",
        )

    def on_member_call_expression(self, node: Node) -> None:
        obj = self.text(self.field(node, "object")).lstrip("$")
        name = self.text(self.field(node, "name"))
        self.add_call(node, f"{obj}->{name}", receiver="this" if obj == "this" else obj, name=name)

    def on_scoped_call_expression(self, node: Node) -> None:
        scope = self.text(self.field(node, "scope")).lstrip("\\")
        name = self.text(self.field(node, "name"))
        self.add_call(node, f"{scope}::{name}", receiver=scope, name=name)
        if scope == "Route" and name.upper() in (*HTTP_VERBS, "ANY", "MATCH"):
            args = self.field(node, "arguments")
            named = args.named_children if args is not None else []
            first = named[0].named_children[0] if named and named[0].named_children else None
            path = self.string_text(first)
            if path is not None:
                handler = self.text(named[1]) if len(named) > 1 else ""
                self.add_endpoint(name.upper(), path, handler, "Laravel", node)
                self.add_framework("Laravel", node)

    def on_object_creation_expression(self, node: Node) -> None:
        cls = self.child_of_type(node, "name", "qualified_name")
        if cls is not None:
            self.add_call(node, self.text(cls), name=self.text(cls).rsplit("\\", 1)[-1], kind="new")


# ---------------------------------------------------------------------------
# Ruby
# ---------------------------------------------------------------------------


class RubyExtractor(TSExtractor):
    language = "Ruby"
    module = "tree_sitter_ruby"
    env_patterns = (
        re.compile(r"ENV\[\s*['\"]([A-Za-z0-9_]+)['\"]\s*\]"),
        re.compile(r"ENV\.fetch\(\s*['\"]([A-Za-z0-9_]+)['\"]"),
    )
    framework_imports = (
        ("sinatra", "Sinatra"),
        ("rails", "Ruby on Rails"),
        ("rspec", "RSpec"),
        ("minitest", "Minitest"),
    )

    def _class(self, node: Node) -> tuple[str, bool]:
        name = self.text(self.field(node, "name"))
        sup = self.field(node, "superclass")
        bases = [self.text(sup).lstrip("<").strip()] if sup is not None else []
        self.add_symbol("class", name, node, bases=bases)
        if any(b.startswith("Sinatra") for b in bases):
            self.add_framework("Sinatra", node)
        if any(b.startswith(("ApplicationController", "ActionController")) for b in bases):
            self.add_framework("Ruby on Rails", node)
        return name, True

    on_class = _class
    on_module = _class

    def on_method(self, node: Node) -> str:
        name = self.text(self.field(node, "name"))
        ps = self.field(node, "parameters")
        params = [self.text(p) for p in ps.named_children] if ps is not None else []
        self.add_symbol("method" if self.in_class() else "function", name, node, params=params)
        if name.startswith("test_"):
            self.add_test(".".join([*self.scope, name]), node)
        return name

    def on_singleton_method(self, node: Node) -> str:
        name = self.text(self.field(node, "name"))
        self.add_symbol("method", name, node)
        return name

    def on_assignment(self, node: Node) -> None:
        left, right = self.field(node, "left"), self.field(node, "right")
        if right is not None and right.type == "call" and self.text(self.field(right, "method")) == "new":
            recv = self.field(right, "receiver")
            if recv is not None and recv.type in ("constant", "scope_resolution"):
                var = self.text(left)
                scope = self.class_scope() if var.startswith("@") else None
                self.add_var_type(
                    var.replace("@", "this.", 1) if var.startswith("@") else var,
                    self.text(recv),
                    node,
                    scope=scope,
                    source="constructor",
                )

    def on_call(self, node: Node) -> None:
        method = self.text(self.field(node, "method"))
        recv = self.field(node, "receiver")
        args = self.field(node, "arguments")
        named = args.named_children if args is not None else []
        first = self.string_text(named[0]) if named else None
        if first is None and named and named[0].type == "string":
            content = self.child_of_type(named[0], "string_content")
            first = self.text(content) if content is not None else None
        if recv is None and method in ("require", "require_relative", "load") and first:
            local = first.rsplit("/", 1)[-1]
            self.add_import(("relative:" if method == "require_relative" else "") + first, node, [local], [])
            return
        if recv is None and method in ("get", "post", "put", "patch", "delete") and first and first.startswith("/"):
            self.add_endpoint(method.upper(), first, "block", "Sinatra/Rails", node)
        if recv is None and method in ("it", "test", "specify") and first:
            self.add_test(first, node)
        if recv is not None:
            rtext = self.text(recv)
            if method == "new" and recv.type in ("constant", "scope_resolution"):
                self.add_call(node, rtext, name=rtext.rsplit("::", 1)[-1], kind="new")
            else:
                dyn = "method called on the result of another call" if recv.type == "call" else None
                if method in ("send", "public_send", "__send__"):
                    dyn = "Object#send dynamic dispatch"
                self.add_call(
                    node, f"{rtext}.{method}", receiver="this" if rtext == "self" else rtext, name=method, dynamic=dyn
                )
        elif method:
            self.add_call(node, method, name=method)


# ---------------------------------------------------------------------------
# Swift
# ---------------------------------------------------------------------------


class SwiftExtractor(TSExtractor):
    language = "Swift"
    module = "tree_sitter_swift"
    env_patterns = (
        re.compile(r'environment\[\s*"([A-Za-z0-9_]+)"\s*\]'),
        re.compile(r'Environment\.get\(\s*"([A-Za-z0-9_]+)"'),
    )
    framework_imports = (
        ("Vapor", "Vapor"),
        ("SwiftUI", "SwiftUI"),
        ("UIKit", "UIKit"),
        ("XCTest", "XCTest"),
        ("Combine", "Combine"),
    )

    def on_import_declaration(self, node: Node) -> None:
        target = self.text(node).removeprefix("import").strip()
        self.add_import(target, node, [target], [])

    def _type(self, node: Node) -> tuple[str, bool]:
        name = self.text(self.field(node, "name"))
        bases = [
            self.text(i.named_children[0])
            for i in node.children
            if i.type == "inheritance_specifier" and i.named_children
        ]
        kind = self.text(self.field(node, "declaration_kind")) or "class"
        self.add_symbol("class", name, node, bases=bases, decorators=[kind])
        return name, True

    on_class_declaration = _type
    on_protocol_declaration = _type

    def on_function_declaration(self, node: Node) -> str:
        name = self.text(self.field(node, "name"))
        params = []
        for p in [c for c in node.children if c.type == "parameter"]:
            pn = self.text(self.field(p, "name"))
            params.append(pn)
            if self.field(p, "type") is not None:
                self.add_var_type(
                    pn, self.text(self.field(p, "type")), p, scope=".".join([*self.scope, name]), source="parameter"
                )
        self.add_symbol("method" if self.in_class() else "function", name, node, params=params)
        if name.startswith("test") and self.in_class():
            self.add_test(".".join([*self.scope, name]), node)
        return name

    def on_init_declaration(self, node: Node) -> str:
        self.add_symbol("method", "init", node)
        return "init"

    def on_property_declaration(self, node: Node) -> None:
        pattern = self.field(node, "name")
        value = self.field(node, "value")
        var = self.text(pattern)
        if value is not None and value.type == "call_expression" and value.named_children:
            callee = value.named_children[0]
            if callee.type == "simple_identifier" and self.text(callee)[:1].isupper():
                self.add_var_type(var, self.text(callee), node, source="constructor")
        typ = self.child_of_type(node, "type_annotation")
        if typ is not None and typ.named_children:
            scope = self.class_scope() if self.in_class() else None
            self.add_var_type(f"this.{var}" if scope else var, self.text(typ.named_children[0]), node, scope=scope)

    def on_call_expression(self, node: Node) -> None:
        callee = node.named_children[0] if node.named_children else None
        if callee is None:
            return
        if callee.type == "navigation_expression":
            target = self.field(callee, "target")
            suffix = self.field(callee, "suffix")
            name = self.text(self.field(suffix, "suffix") if suffix is not None else None)
            recv = self.text(target)
            self.add_call(
                node,
                f"{recv}.{name}",
                receiver="this" if recv == "self" else recv,
                name=name,
                dynamic="method called on the result of another call"
                if target is not None and target.type == "call_expression"
                else None,
            )
            cs = self.child_of_type(node, "call_suffix")
            va = self.child_of_type(cs, "value_arguments") if cs is not None else None
            lam = self.child_of_type(cs, "lambda_literal") if cs is not None else None
            first = va.named_children[0] if va is not None and va.named_children else None
            value = self.field(first, "value") if first is not None else None
            path = None
            if value is not None and value.type == "line_string_literal":
                path = self.text(self.field(value, "text"))
            if (
                name.upper() in HTTP_VERBS
                and path is not None
                and (lam is not None or (va is not None and len(va.named_children) > 1))
            ):
                self.add_endpoint(name.upper(), self.join_path("", path), "closure", "Vapor", node)
        elif callee.type == "simple_identifier":
            name = self.text(callee)
            self.add_call(node, name, name=name, kind="new" if name[:1].isupper() else "call")
        else:
            self.add_call(node, self.text(callee), dynamic="callee is a computed expression")


# ---------------------------------------------------------------------------
# C and C++
# ---------------------------------------------------------------------------


class CExtractor(TSExtractor):
    language = "C"
    module = "tree_sitter_c"
    env_patterns = (re.compile(r'getenv\(\s*"([A-Za-z0-9_]+)"'),)

    def on_preproc_include(self, node: Node) -> None:
        path = self.field(node, "path")
        raw = self.text(path)
        local = raw.startswith('"')
        target = raw.strip('"<>')
        self.add_import(("include:" if local else "system:") + target, node, [target.rsplit("/", 1)[-1]], [])

    def _declarator_name(self, decl: Node | None) -> str:
        while decl is not None and decl.type not in (
            "identifier",
            "field_identifier",
            "qualified_identifier",
            "destructor_name",
            "operator_name",
        ):
            decl = self.field(decl, "declarator")
        return self.text(decl)

    def on_function_definition(self, node: Node) -> tuple[str, bool] | str:
        name = self._declarator_name(self.field(node, "declarator"))
        if "::" in name:  # C++ out-of-line method: Type::method
            owner, meth = name.rsplit("::", 1)
            self.scope.append(owner)
            self.class_depths.append(len(self.scope))
            self.add_symbol("method", meth, node)
            self.class_depths.pop()
            self.scope.pop()
            return f"{owner}.{meth}", False
        self.add_symbol("method" if self.in_class() else "function", name, node)
        return name

    def on_struct_specifier(self, node: Node) -> None:
        if self.field(node, "body") is not None:
            self.add_symbol("class", self.text(self.field(node, "name")), node, decorators=["struct"])

    def on_declaration(self, node: Node) -> None:
        t = self.text(self.field(node, "type"))
        d = self.field(node, "declarator")
        if d is not None and d.type == "init_declarator":
            self.add_var_type(self._declarator_name(self.field(d, "declarator")), t, node)

    def on_call_expression(self, node: Node) -> None:
        fn = self.field(node, "function")
        if fn is None:
            return
        if fn.type == "field_expression":
            arg = self.field(fn, "argument")
            name = self.text(self.field(fn, "field"))
            self.add_call(
                node,
                self.text(fn),
                receiver=self.text(arg),
                name=name,
                dynamic="call through a function pointer field" if self.language == "C" else None,
            )
        elif fn.type == "qualified_identifier":
            text = self.text(fn)
            owner, name = text.rsplit("::", 1) if "::" in text else ("", text)
            self.add_call(node, text, receiver=owner or None, name=name)
        elif fn.type == "identifier":
            self.add_call(node, self.text(fn), name=self.text(fn))
        else:
            self.add_call(node, self.text(fn), dynamic="call through a function pointer or computed callee")

    def post(self) -> None:
        for m in re.finditer(r"^\s*(TEST(?:_F|_P)?)\(\s*(\w+)\s*,\s*(\w+)", self.source, re.M):
            self.out["tests"].append(
                {"name": f"{m.group(2)}.{m.group(3)}", "line": self.source.count("\n", 0, m.start()) + 1}
            )


class CppExtractor(CExtractor):
    language = "C++"
    module = "tree_sitter_cpp"
    env_patterns = (re.compile(r'getenv\(\s*"([A-Za-z0-9_]+)"'),)

    def on_namespace_definition(self, node: Node) -> str:
        return self.text(self.field(node, "name")) or "<anonymous>"

    def on_class_specifier(self, node: Node) -> tuple[str, bool] | None:
        if self.field(node, "body") is None:
            return None
        name = self.text(self.field(node, "name"))
        bases = []
        bc = self.child_of_type(node, "base_class_clause")
        for b in bc.named_children if bc is not None else []:
            if b.type in ("type_identifier", "qualified_identifier", "template_type"):
                bases.append(self.text(b))
        self.add_symbol("class", name, node, bases=bases)
        return name, True

    def on_struct_specifier(self, node: Node) -> tuple[str, bool] | None:  # type: ignore[override]
        if self.field(node, "body") is None:
            return None
        name = self.text(self.field(node, "name"))
        self.add_symbol("class", name, node, decorators=["struct"])
        return name, True

    def on_field_declaration(self, node: Node) -> None:
        d = self.field(node, "declarator")
        if d is not None and d.type == "function_declarator":
            name = self._declarator_name(d)
            self.add_symbol("method", name, node)
        elif d is not None and self.class_scope():
            self.add_var_type(
                f"this.{self._declarator_name(d)}",
                self.text(self.field(node, "type")),
                node,
                scope=self.class_scope(),
                source="field",
            )

    def on_new_expression(self, node: Node) -> None:
        t = self.text(self.field(node, "type"))
        self.add_call(node, t, name=t.rsplit("::", 1)[-1], kind="new")


EXTRACTORS: dict[str, type[TSExtractor]] = {
    "java": JavaExtractor,
    "kotlin": KotlinExtractor,
    "go": GoExtractor,
    "rust": RustExtractor,
    "csharp": CSharpExtractor,
    "php": PhpExtractor,
    "ruby": RubyExtractor,
    "swift": SwiftExtractor,
    "c": CExtractor,
    "cpp": CppExtractor,
}


def make_parser(key: str):  # noqa: ANN201 - returns (path, source) -> FileAnalysis
    cls = EXTRACTORS[key]

    def parse(path: str, source: str) -> dict[str, Any]:
        return cls(path, source).run()

    parse.__name__ = f"parse_{key}"
    return parse

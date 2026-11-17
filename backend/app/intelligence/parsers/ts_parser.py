"""JavaScript / TypeScript / JSX / TSX analysis with Tree-sitter (syntax trees only; nothing is executed)."""

from __future__ import annotations

import re
from functools import lru_cache
from posixpath import basename
from typing import Any

from tree_sitter import Language, Node, Parser

from app.intelligence.parsers.common import (
    AUTH_MODULE_PREFIXES,
    AUTH_MODULES,
    BACKGROUND_MODULES,
    ENV_NAME,
    HTTP_METHODS,
    ML_FRAMEWORKS,
    cap,
    first_line,
    host_of,
    new_analysis,
)

MAX_DEPTH = 300
NEXT_ROUTE_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}
SERVER_OBJECTS = {"app", "router", "server", "api", "fastify", "route", "routes", "hono"}
FUNCTION_VALUES = {"arrow_function", "function_expression", "function", "generator_function"}
CLASS_NODES = {"class_declaration", "abstract_class_declaration", "class"}
FUNCTION_NODES = {"function_declaration", "generator_function_declaration"}
DB_COLLECTION_FUNCS = {"from", "table", "collection"}
DB_READ = {
    "select",
    "get",
    "getDocs",
    "getDoc",
    "onSnapshot",
    "find",
    "findOne",
    "findMany",
    "findUnique",
    "findFirst",
    "count",
    "aggregate",
    "where",
    "query",
}
DB_WRITE = {
    "insert",
    "update",
    "delete",
    "upsert",
    "add",
    "set",
    "addDoc",
    "setDoc",
    "updateDoc",
    "deleteDoc",
    "create",
    "createMany",
    "updateMany",
    "deleteMany",
    "save",
    "insertOne",
    "insertMany",
    "updateOne",
    "deleteOne",
    "remove",
}
HTTP_CALLS = {"fetch", "axios", "ky", "got", "request", "$fetch", "ofetch"}


@lru_cache(maxsize=4)
def _parser(kind: str) -> Parser:
    import tree_sitter_javascript as tsjs
    import tree_sitter_typescript as tsts

    lang = {
        "ts": tsts.language_typescript,
        "tsx": tsts.language_tsx,
        "js": tsjs.language,
    }[kind]()
    return Parser(Language(lang))


def _grammar_for(path: str) -> str:
    lower = path.lower()
    if lower.endswith((".ts", ".mts", ".cts")):
        return "ts"
    if lower.endswith(".tsx"):
        return "tsx"
    return "js"  # .js .jsx .mjs .cjs — the JS grammar includes JSX


def _language(path: str) -> str:
    return "TypeScript" if path.lower().endswith((".ts", ".tsx", ".mts", ".cts")) else "JavaScript"


class _Walker:
    def __init__(self, path: str, src: bytes, out: dict[str, Any]) -> None:
        self.path = path
        self.src = src
        self.out = out
        self.scope: list[str] = []
        self.is_jsx_file = path.lower().endswith((".tsx", ".jsx"))
        self.imported: set[str] = set()
        self.class_depth = 0

    def text(self, node: Node | None, limit: int = 160) -> str:
        if node is None:
            return ""
        return self.src[node.start_byte : node.end_byte].decode("utf-8", "replace")[:limit]

    def string_value(self, node: Node | None) -> str | None:
        if node is None:
            return None
        if node.type == "string":
            return "".join(self.text(c, 2000) for c in node.children if c.type == "string_fragment")
        if node.type == "template_string" and not any(c.type == "template_substitution" for c in node.children):
            return self.text(node, 2000).strip("`")
        if node.type == "template_string":  # keep the literal prefix, e.g. `https://api.x.com/${id}`
            first = next((c for c in node.children if c.type == "string_fragment"), None)
            return self.text(first, 2000) if first else None
        return None

    @property
    def qual(self) -> str:
        return ".".join(self.scope) or "<module>"

    def line(self, node: Node) -> int:
        return node.start_point[0] + 1

    def marker(self, kind: str, detail: str, node: Node) -> None:
        self.out["markers"].append({"kind": kind, "detail": detail[:160], "line": self.line(node), "symbol": self.qual})

    def add_import(self, module: str, names: list[str], node: Node) -> None:
        self.out["imports"].append({"module": module, "names": names[:30], "line": self.line(node), "level": 0})
        self.imported.update(names)
        if module in AUTH_MODULES or module.startswith(AUTH_MODULE_PREFIXES):
            self.marker("auth", f"imports {module}", node)
        top = module.split("/")[0] if not module.startswith("@") else "/".join(module.split("/")[:2])
        if top in BACKGROUND_MODULES:
            self.marker("background_task", f"imports {module}", node)
        if top in ML_FRAMEWORKS:
            self.marker("ml_framework", f"imports {module}", node)

    def add_symbol(
        self,
        kind: str,
        name: str,
        node: Node,
        exported: bool,
        bases: list[str] | None = None,
        params: list[str] | None = None,
        decl: Node | None = None,
    ) -> None:
        if kind == "function" and self.is_jsx_file and name[:1].isupper() and not name.isupper():
            kind = "component"
        self.out["symbols"].append(
            {
                "kind": kind,
                "name": name,
                "qualname": ".".join([*self.scope, name]),
                "start": self.line(node),
                "end": node.end_point[0] + 1,
                "doc": self.leading_comment(decl or node),
                "bases": bases or [],
                "decorators": [],
                "params": params or [],
                "exported": exported,
            }
        )

    def leading_comment(self, node: Node) -> str | None:
        prev = node.prev_named_sibling
        if prev is None and node.parent is not None and node.parent.type == "export_statement":
            prev = node.parent.prev_named_sibling
        if prev is not None and prev.type == "comment" and prev.end_point[0] >= node.start_point[0] - 1:
            raw = self.text(prev, 600)
            cleaned = re.sub(r"^/\*\*?|\*/$|^\s*\*\s?|^//\s?", "", raw, flags=re.M).strip()
            return first_line(cleaned)
        return None

    def params(self, fn: Node) -> list[str]:
        p = fn.child_by_field_name("parameters") or fn.child_by_field_name("parameter")
        if p is None:
            return []
        names = []
        for c in p.named_children:
            target = c.child_by_field_name("pattern") or c
            names.append(self.text(target, 40))
        return names[:12]

    # -- main walk ---------------------------------------------------------------
    def walk(self, node: Node, depth: int = 0, exported: bool = False) -> None:
        if depth > MAX_DEPTH:
            return
        t = node.type
        pushed = False
        prev_class_depth = self.class_depth

        if t == "export_statement":
            exported = True
            if any(c.type == "default" for c in node.children):
                decl = node.child_by_field_name("declaration")
                target = decl.child_by_field_name("name") if decl is not None else None
                if target is None:
                    target = next((c for c in node.named_children if c.type == "identifier"), None)
                if target is not None:
                    self.out["default_export"] = self.text(target, 120)
        elif t == "import_statement":
            src = self.string_value(node.child_by_field_name("source"))
            if src:
                names = []
                clause = next((c for c in node.named_children if c.type == "import_clause"), None)
                if clause:
                    for c in clause.named_children:
                        if c.type == "identifier":
                            names.append(self.text(c))
                            self.alias(self.text(c), src, "default", node)
                        elif c.type == "named_imports":
                            for spec in c.named_children:
                                orig = spec.child_by_field_name("name")
                                alias = spec.child_by_field_name("alias") or orig
                                names.append(self.text(alias))
                                self.alias(self.text(alias), src, self.text(orig), node)
                        elif c.type == "namespace_import":
                            local = self.text(c.named_children[-1]) if c.named_children else "*"
                            names.append(local)
                            self.alias(local, src, None, node)
                self.add_import(src, names, node)
        elif t in FUNCTION_NODES:
            name = self.text(node.child_by_field_name("name"))
            if name:
                self.add_symbol("function", name, node, exported, params=self.params(node))
                self.route_handler_file(name, node, exported)
                self.scope.append(name)
                pushed = True
        elif t in CLASS_NODES and node.is_named:
            name = self.text(node.child_by_field_name("name")) or "<anonymous>"
            bases = []
            heritage = next((c for c in node.children if c.type == "class_heritage"), None)
            if heritage is not None:
                for clause in heritage.named_children:
                    if clause.type == "extends_clause":
                        bases.append(self.text(clause.child_by_field_name("value"), 80))
                    elif heritage.children and heritage.children[0].type == "extends":  # JS grammar
                        bases.append(self.text(clause, 80))
            self.add_symbol("class", name, node, exported, bases=bases)
            self.scope.append(name)
            pushed = True
            prev_class_depth = self.class_depth
            self.class_depth = len(self.scope)
        elif t == "method_definition":
            name = self.text(node.child_by_field_name("name"))
            self.add_symbol("method", name, node, exported=False, params=self.params(node))
            self.scope.append(name)
            pushed = True
        elif t == "variable_declarator":
            value = node.child_by_field_name("value")
            name_node = node.child_by_field_name("name")
            if value is not None and name_node is not None and name_node.type == "identifier":
                name = self.text(name_node)
                if value.type in FUNCTION_VALUES:
                    decl = node.parent if node.parent is not None else node
                    self.add_symbol("function", name, value, exported, params=self.params(value), decl=decl)
                    self.route_handler_file(name, node, exported)
                    self.scope.append(name)
                    self.walk_children(value, depth, exported=False)
                    self.scope.pop()
                    return
                if value.type == "new_expression":
                    ctor = self.text(value.child_by_field_name("constructor"), 120)
                    self.out["var_types"].append(
                        {
                            "scope": self.qual,
                            "var": name,
                            "type": ctor,
                            "line": self.line(node),
                            "source": "constructor",
                        }
                    )
                if value.type == "call_expression":
                    callee = self.text(value.child_by_field_name("function"), 80)
                    if callee == "require":
                        src = self.string_value(self.first_arg(value))
                        if src:
                            self.add_import(src, [name], node)
                            self.alias(name, src, None, node)
                    if callee.endswith("model") and "mongoose" in callee:
                        model = self.string_value(self.first_arg(value))
                        if model:
                            self.out["entities"].append(
                                {
                                    "name": model,
                                    "table": model.lower(),
                                    "kind": "mongoose",
                                    "fields": [],
                                    "start": self.line(node),
                                    "end": node.end_point[0] + 1,
                                }
                            )
        elif t == "call_expression":
            self.call(node)
        elif t == "new_expression":
            ctor_node = node.child_by_field_name("constructor")
            self.out["calls"].append(
                {
                    "caller": self.qual,
                    "callee": self.text(ctor_node, 120),
                    "line": self.line(node),
                    "kind": "new",
                    "name": self.text(ctor_node, 120).rsplit(".", 1)[-1],
                    "class_scope": self.class_scope(),
                }
            )
        elif t == "public_field_definition" or t == "field_definition":
            fname = self.text(node.child_by_field_name("name") or node.child_by_field_name("property"), 80)
            fval = node.child_by_field_name("value")
            cls = self.class_scope()
            if cls and fname and fval is not None and fval.type == "new_expression":
                self.out["var_types"].append(
                    {
                        "scope": cls,
                        "var": f"this.{fname}",
                        "type": self.text(fval.child_by_field_name("constructor"), 120),
                        "line": self.line(node),
                        "source": "constructor",
                    }
                )
        elif t == "member_expression":
            self.env_member(node)
        elif t == "subscript_expression":
            obj = self.text(node.child_by_field_name("object"), 40)
            if obj in ("process.env", "import.meta.env"):
                key = self.string_value(node.child_by_field_name("index"))
                if key and ENV_NAME.match(key):
                    self.out["env_vars"].append({"name": key, "line": self.line(node)})

        self.walk_children(node, depth, exported if t == "export_statement" else False)
        if pushed:
            self.scope.pop()
        if t in CLASS_NODES and node.is_named:
            self.class_depth = prev_class_depth

    def walk_children(self, node: Node, depth: int, exported: bool) -> None:
        for child in node.children:
            self.walk(child, depth + 1, exported)

    def first_arg(self, call: Node) -> Node | None:
        args = call.child_by_field_name("arguments")
        return args.named_children[0] if args is not None and args.named_children else None

    def env_member(self, node: Node) -> None:
        obj = self.text(node.child_by_field_name("object"), 40)
        if obj in ("process.env", "import.meta.env", "Deno.env"):
            key = self.text(node.child_by_field_name("property"), 80)
            if ENV_NAME.match(key):
                self.out["env_vars"].append({"name": key, "line": self.line(node)})

    def alias(self, local: str, module: str, name: str | None, node: Node) -> None:
        if local:
            self.out["aliases"].append(
                {"local": local, "module": module, "name": name, "level": 0, "line": self.line(node)}
            )

    def class_scope(self) -> str | None:
        return ".".join(self.scope[: self.class_depth]) if self.class_depth else None

    def call(self, node: Node) -> None:
        fn_node = node.child_by_field_name("function")
        fn = self.text(fn_node, 100)
        line = self.line(node)
        record: dict[str, Any] = {
            "caller": self.qual,
            "callee": fn,
            "line": line,
            "kind": "call",
            "class_scope": self.class_scope(),
        }
        if fn_node is not None and fn_node.type == "member_expression":
            obj = fn_node.child_by_field_name("object")
            record["receiver"] = self.text(obj, 100)
            record["name"] = self.text(fn_node.child_by_field_name("property"), 80)
            if obj is not None and obj.type in ("call_expression", "await_expression"):
                record["dynamic"] = "method called on the result of another call"
            if record["name"] in ("call", "apply", "bind"):
                record["dynamic"] = f"Function.prototype.{record['name']} indirection"
        elif fn_node is not None and fn_node.type == "identifier":
            record["name"] = fn
        elif fn_node is not None and fn_node.type == "subscript_expression":
            record["dynamic"] = "call through a computed property lookup"
        else:
            record["dynamic"] = "callee is a computed expression"
        self.out["calls"].append(record)
        args = node.child_by_field_name("arguments")
        for a in args.named_children if args is not None else []:
            if a.type in ("identifier", "member_expression"):
                cb: dict[str, Any] = {
                    "caller": self.qual,
                    "callee": self.text(a, 100),
                    "line": line,
                    "kind": "callback",
                    "via": fn,
                    "class_scope": self.class_scope(),
                }
                if a.type == "member_expression":
                    cb["receiver"] = self.text(a.child_by_field_name("object"), 100)
                    cb["name"] = self.text(a.child_by_field_name("property"), 80)
                else:
                    cb["name"] = cb["callee"]
                self.out["calls"].append(cb)
        arg0 = self.first_arg(node)
        last = fn.rsplit(".", 1)[-1]

        if fn in HTTP_CALLS or fn.split(".")[0] in ("axios", "ky", "got", "http", "https"):
            host = host_of(self.string_value(arg0) or "")
            if host:
                self.out["external"].append({"target": host, "via": fn, "line": line})

        if fn_node is not None and fn_node.type == "member_expression":
            obj_node = fn_node.child_by_field_name("object")
            obj_name = self.text(obj_node, 60)
            method = self.text(fn_node.child_by_field_name("property"), 40)
            # Express / Fastify / Hono style routes: app.get("/path", handler)
            if obj_name in SERVER_OBJECTS and method in (*HTTP_METHODS, "all") and arg0 is not None:
                path = self.string_value(arg0)
                if path and path.startswith("/"):
                    args = node.child_by_field_name("arguments")
                    has_handler = args is not None and args.named_child_count > 1
                    handler = self.text(args.named_children[-1], 60) if args is not None and has_handler else ""
                    self.out["endpoints"].append(
                        {
                            "method": method.upper(),
                            "path": path[:200],
                            "handler": handler.split("\n")[0],
                            "framework": "Node.js HTTP",
                            "line": line,
                        }
                    )
            # Chained data access: supabase.from("t").select(), db.collection("t").add(), .table("t").insert()
            if obj_node is not None and obj_node.type == "call_expression" and method in DB_READ | DB_WRITE:
                inner_fn = self.text(obj_node.child_by_field_name("function"), 80)
                inner_last = inner_fn.rsplit(".", 1)[-1]
                target = self.string_value(self.first_arg(obj_node))
                if inner_last in DB_COLLECTION_FUNCS and target:
                    self.out["data_access"].append(
                        {
                            "op": "write" if method in DB_WRITE else "read",
                            "target": target,
                            "via": f"{inner_fn}().{method}",
                            "line": line,
                            "caller": self.qual,
                        }
                    )
            # Prisma: prisma.user.findMany()
            parts = fn.split(".")
            if len(parts) == 3 and parts[0] in ("prisma", "db", "client") and parts[2] in DB_READ | DB_WRITE:
                self.out["data_access"].append(
                    {
                        "op": "write" if parts[2] in DB_WRITE else "read",
                        "target": parts[1],
                        "via": fn,
                        "line": line,
                        "caller": self.qual,
                    }
                )
        # Firestore modular API: addDoc(collection(db, "t"), …), getDocs(query(collection(db, "t")))
        if fn in DB_READ | DB_WRITE and arg0 is not None:
            target = self.collection_target(arg0)
            if target:
                self.out["data_access"].append(
                    {
                        "op": "write" if fn in DB_WRITE else "read",
                        "target": target,
                        "via": fn,
                        "line": line,
                        "caller": self.qual,
                    }
                )
        if last in ("schedule", "cron") or fn in ("cron.schedule", "new CronJob"):
            self.marker("background_task", fn, node)
        if fn in ("describe", "it", "test") and arg0 is not None:
            name = self.string_value(arg0)
            if name:
                self.out["tests"].append({"name": name[:120], "line": line})

    def collection_target(self, node: Node, depth: int = 0) -> str | None:
        if depth > 4 or node.type != "call_expression":
            return None
        fn = self.text(node.child_by_field_name("function"), 40)
        args = node.child_by_field_name("arguments")
        named = args.named_children if args is not None else []
        if fn in ("collection", "doc") and len(named) >= 2:
            return self.string_value(named[1])
        if fn in ("query",) and named:
            return self.collection_target(named[0], depth + 1)
        return None

    def route_handler_file(self, name: str, node: Node, exported: bool) -> None:
        """Next.js App Router: exported GET/POST/... in app/**/route.(ts|js)."""
        if not exported or name not in NEXT_ROUTE_METHODS:
            return
        m = re.match(r"^(?:.*/)?(?:src/)?app/(.*/)?route\.[cm]?[jt]sx?$", self.path)
        if not m:
            return
        segs = [
            s for s in (m.group(1) or "").strip("/").split("/") if s and not (s.startswith("(") and s.endswith(")"))
        ]
        self.out["endpoints"].append(
            {
                "method": name,
                "path": "/" + "/".join(s for s in segs if not s.startswith("@")),
                "handler": name,
                "framework": "Next.js",
                "line": self.line(node),
            }
        )


def parse_typescript(path: str, source: str) -> dict[str, Any]:
    out = new_analysis(_language(path), f"tree-sitter-{_grammar_for(path)}")
    src = source.encode("utf-8", "replace")
    out["lines"] = source.count("\n") + 1
    try:
        tree = _parser(_grammar_for(path)).parse(src)
    except Exception as exc:  # noqa: BLE001 - grammar/runtime failure is recorded, not raised
        out["errors"].append(f"tree-sitter failed: {type(exc).__name__}")
        return out
    if tree.root_node.has_error:
        out["errors"].append("syntax errors present; analysis may be partial")
    walker = _Walker(path, src, out)
    walker.walk(tree.root_node)
    # Next.js Pages Router API routes (file convention).
    m = re.match(r"^(?:.*/)?(?:src/)?pages/api/(.+)\.[cm]?[jt]sx?$", path)
    if m:
        out["endpoints"].append(
            {
                "method": "ANY",
                "path": "/api/" + re.sub(r"/?index$", "", m.group(1)),
                "handler": "default export",
                "framework": "Next.js",
                "line": 1,
            }
        )
    if basename(path).startswith("middleware.") and any(m["kind"] == "auth" for m in out["markers"]):
        out["markers"].append(
            {"kind": "auth", "detail": "Next.js middleware with auth imports", "line": 1, "symbol": "<module>"}
        )
    return cap(out)

"""Call-graph resolution with explicit confidence.

Every call expression the parsers recorded is resolved to a symbol node, an
external package, or marked unresolved with a reason. Nothing is guessed:

  high        statically resolved — same-file definition, an imported symbol
              (honouring aliases), a module attribute, `self`/`this` methods,
              class/static methods, constructors of known classes, decorators
  medium      inferred from structural evidence — receiver type inferred from a
              constructor assignment/annotation/declaration, inherited methods,
              same-package lookups, unique-name matches in languages without
              namespace-aware imports, callbacks passed as arguments, possible
              override targets of a dynamically dispatched method
  unresolved  insufficient evidence — computed callees, getattr/reflection,
              unknown receivers; stored with the reason so they are visible

Standard-library/built-in calls are counted but not stored as call sites.
"""

from __future__ import annotations

import builtins
import re
from collections import defaultdict
from dataclasses import dataclass
from posixpath import dirname
from typing import Any

from app.intelligence.code_analysis_service import AnalysedFile
from app.intelligence.dependency_analysis_service import STDLIB, DependencyReport

ANALYSIS_VERSION = 2

PY_BUILTINS = set(dir(builtins))
JS_GLOBALS = {
    "console",
    "Math",
    "JSON",
    "Object",
    "Array",
    "String",
    "Number",
    "Boolean",
    "Promise",
    "Date",
    "RegExp",
    "Error",
    "Map",
    "Set",
    "Symbol",
    "parseInt",
    "parseFloat",
    "setTimeout",
    "setInterval",
    "clearTimeout",
    "clearInterval",
    "fetch",
    "require",
    "isNaN",
    "encodeURIComponent",
    "decodeURIComponent",
    "structuredClone",
    "queueMicrotask",
    "Reflect",
    "Proxy",
    "URL",
    "URLSearchParams",
    "Buffer",
    "process",
    "window",
    "document",
    "Intl",
    "BigInt",
    "useState",
    "useEffect",
    "useMemo",
    "useCallback",
    "useRef",
    "useContext",
    "useReducer",
}
LANG_BUILTINS = {
    "go": {
        "len",
        "cap",
        "append",
        "make",
        "new",
        "panic",
        "recover",
        "print",
        "println",
        "copy",
        "delete",
        "close",
        "min",
        "max",
        "clear",
    },
    "c": {
        "printf",
        "fprintf",
        "sprintf",
        "snprintf",
        "malloc",
        "calloc",
        "realloc",
        "free",
        "strlen",
        "strcpy",
        "strncpy",
        "strcat",
        "strncat",
        "strcmp",
        "strncmp",
        "memcpy",
        "memset",
        "memmove",
        "getenv",
        "exit",
        "puts",
        "fputs",
        "fopen",
        "fclose",
        "fread",
        "fwrite",
        "assert",
        "sizeof",
        "abs",
        "atoi",
    },
    "kotlin": {
        "println",
        "print",
        "listOf",
        "mutableListOf",
        "mapOf",
        "mutableMapOf",
        "setOf",
        "mutableSetOf",
        "require",
        "check",
        "error",
        "lazy",
        "repeat",
        "run",
        "let",
        "apply",
        "also",
        "with",
        "arrayOf",
    },
    "swift": {"print", "fatalError", "precondition", "assert", "min", "max", "abs", "zip", "stride"},
    "rust": {"Some", "None", "Ok", "Err", "Box", "Vec", "String", "drop"},
    "php": {
        "json_encode",
        "json_decode",
        "count",
        "array_map",
        "array_filter",
        "array_keys",
        "isset",
        "empty",
        "strlen",
        "sprintf",
        "explode",
        "implode",
        "in_array",
        "getenv",
        "env",
        "is_null",
        "intval",
        "trim",
    },
    "ruby": {
        "puts",
        "print",
        "p",
        "require",
        "require_relative",
        "raise",
        "attr_accessor",
        "attr_reader",
        "include",
        "extend",
        "lambda",
        "proc",
        "loop",
        "format",
        "params",
        "request",
        "get",
        "post",
        "put",
        "patch",
        "delete",
        "it",
        "describe",
        "expect",
    },
    "java": set(),
    "csharp": {"nameof", "typeof"},
}
CTOR_NAMES = {"__init__", "constructor", "init", "initialize", "new"}


@dataclass
class ResolvedCall:
    caller_key: str
    caller_symbol: str
    callee_key: str | None
    callee_symbol: str | None
    expression: str
    path: str
    line: int | None
    resolution: str
    confidence: str
    reason: str | None = None


def _lang(parser: str) -> str:
    if parser.startswith("python"):
        return "python"
    if parser in ("tree-sitter-ts", "tree-sitter-tsx", "tree-sitter-js"):
        return "js"
    lang = parser.removeprefix("tree-sitter-")
    return {"c_sharp": "csharp"}.get(lang, lang)


def _clean_type(t: str) -> str:
    t = re.sub(r"<.*|\[.*|\?|&|\*", "", t or "").strip()
    t = t.split("|")[0].strip()  # Optional unions: take the first
    for prefix in ("Optional[", "Mapped["):
        if t.startswith(prefix):
            t = t[len(prefix) :].rstrip("]")
    return re.split(r"::|\.|\\", t)[-1] if t else ""


class Resolver:
    def __init__(
        self,
        files: dict[str, AnalysedFile],
        deps: DependencyReport,
        sym_by_file: dict[str, dict[str, str]],
        node_kind: dict[str, str],
    ) -> None:
        self.files = files
        self.sym = sym_by_file
        self.kind = node_kind
        self.lang = {p: _lang(f.analysis.get("parser", "")) for p, f in files.items()}
        self.imports: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for d in deps.internal:
            self.imports[d["source"]].append(d)
        self.external_mods: dict[str, set[str]] = defaultdict(set)
        for pkg in deps.external.values():
            for path in pkg.files:
                self.external_mods[path].add(pkg.name)
        self.aliases: dict[str, dict[str, dict[str, Any]]] = {
            p: {a["local"]: a for a in f.analysis.get("aliases", [])} for p, f in files.items()
        }
        self.var_types: dict[str, dict[tuple[str, str], str]] = {}
        for p, f in files.items():
            vt: dict[tuple[str, str], str] = {}
            for v in f.analysis.get("var_types", []):
                vt.setdefault((v["scope"], v["var"]), v["type"])
            self.var_types[p] = vt
        # Classes: path -> qualname -> {name, key, methods, bases}
        self.classes: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
        self.class_by_name: dict[str, list[tuple[str, str]]] = defaultdict(list)
        self.funcs_by_name: dict[str, list[str]] = defaultdict(list)
        for p, f in files.items():
            for s in f.analysis.get("symbols", []):
                key = self.sym[p].get(s["qualname"])
                if not key:
                    continue
                if s["kind"] == "class":
                    self.classes[p][s["qualname"]] = {
                        "name": s["name"],
                        "key": key,
                        "methods": {},
                        "bases": s.get("bases") or [],
                    }
                    self.class_by_name[s["name"]].append((p, s["qualname"]))
                elif s["kind"] in ("function", "component"):
                    self.funcs_by_name[s["name"]].append(key)
            for s in f.analysis.get("symbols", []):
                if s["kind"] == "method" and "." in s["qualname"]:
                    owner = s["qualname"].rsplit(".", 1)[0]
                    cls = self.classes[p].get(owner)
                    if cls is not None and self.sym[p].get(s["qualname"]):
                        cls["methods"][s["name"]] = self.sym[p][s["qualname"]]
                        self.funcs_by_name[s["name"]].append(self.sym[p][s["qualname"]])
            for impl in f.analysis.get("implements", []):  # Rust `impl Trait for Type`
                cls = self.classes[p].get(impl["type"])
                if cls is not None:
                    cls["bases"].append(impl["trait"])
        # Rust/Go: methods attach to types declared in another impl block/file of the same package.
        self.subclasses: dict[str, list[str]] = defaultdict(list)  # class key -> subclass keys
        self.base_keys: dict[str, list[tuple[str, str]]] = {}  # class key -> [(base key, confidence)]
        for p, by_q in self.classes.items():
            for cls in by_q.values():
                resolved = []
                for b in cls["bases"]:
                    hit = self.find_class(p, b)
                    if hit:
                        resolved.append((hit[0]["key"], hit[1]))
                        self.subclasses[hit[0]["key"]].append(cls["key"])
                self.base_keys[cls["key"]] = resolved
        self.class_info = {c["key"]: c for by_q in self.classes.values() for c in by_q.values()}
        self.builtin_calls = 0

    # -- lookups ---------------------------------------------------------------
    def related_files(self, path: str) -> list[str]:
        """Files whose top-level names are visible without a qualified import."""
        lang = self.lang[path]
        same_dir = [p for p in self.files if dirname(p) == dirname(path) and p != path and self.lang[p] == lang]
        if lang in ("go", "java", "kotlin", "swift", "csharp"):
            ns = self.files[path].analysis.get("namespace")
            same_ns = [
                p
                for p, f in self.files.items()
                if p != path and ns and f.analysis.get("namespace") == ns and self.lang[p] == lang
            ]
            return list(dict.fromkeys(same_dir + same_ns))
        if lang in ("c", "cpp"):
            out = []
            for d in self.imports.get(path, []):
                out.append(d["target"])
                stem = d["target"].rsplit(".", 1)[0]
                out += [p for p in self.files if p.rsplit(".", 1)[0] == stem and p != d["target"]]
            return list(dict.fromkeys(out))
        return []

    def imported_files(self, path: str, local: str | None = None) -> list[str]:
        out = []
        alias = self.aliases[path].get(local) if local else None
        for d in self.imports.get(path, []):
            if local is None or local in (d.get("names") or []) or (alias and d.get("module") == alias.get("module")):
                out.append(d["target"])
        return list(dict.fromkeys(out))

    def submodule_files(self, alias: dict[str, Any]) -> list[str]:
        """`from pkg import util` where `util` is a module (pkg/util.py or pkg/util/__init__.py)."""
        module, name = alias.get("module") or "", alias.get("name") or alias.get("local") or ""
        if not module or not name or name == "*":
            return []
        base = f"{module.strip('.').replace('.', '/')}/{name}" if module.strip(".") else name
        wanted = (f"{base}.py", f"{base}/__init__.py")
        return [p for p in self.files if p in wanted or p.endswith(tuple("/" + w for w in wanted))]

    @staticmethod
    def symbol_of(key: str) -> str:
        return key.split("#", 1)[1] if "#" in key else key

    def find_class(self, path: str, type_text: str) -> tuple[dict[str, Any], str] | None:
        name = _clean_type(type_text)
        if not name:
            return None
        for c in self.classes[path].values():
            if c["name"] == name:
                return c, "high"
        alias = self.aliases[path].get(name)
        real = (alias.get("name") or name) if alias else name
        if real == "default":
            real = name
        for t in self.imported_files(path, name):
            for c in self.classes.get(t, {}).values():
                if c["name"] in (real, name):
                    return c, "high"
            default = self.files[t].analysis.get("default_export") if t in self.files else None
            if default:
                for c in self.classes.get(t, {}).values():
                    if c["name"] == default:
                        return c, "high"
        for t in self.related_files(path):
            for c in self.classes.get(t, {}).values():
                if c["name"] == name:
                    return c, "medium"
        hits = self.class_by_name.get(name, [])
        if len(hits) == 1 and self.lang[path] not in ("python", "js"):
            p, q = hits[0]
            return self.classes[p][q], "medium"
        return None

    def method_in_hierarchy(self, cls_key: str, name: str, depth: int = 0) -> tuple[str, bool] | None:
        """(method key, inherited?)"""
        cls = self.class_info.get(cls_key)
        if cls is None or depth > 8:
            return None
        if name in cls["methods"]:
            return cls["methods"][name], depth > 0
        for base_key, _ in self.base_keys.get(cls_key, []):
            mhit = self.method_in_hierarchy(base_key, name, depth + 1)
            if mhit:
                return mhit[0], True
        return None

    def overrides(self, cls_key: str, name: str) -> list[str]:
        out = []
        for sub in self.subclasses.get(cls_key, []):
            info = self.class_info.get(sub)
            if info and name in info["methods"]:
                out.append(info["methods"][name])
            out += self.overrides(sub, name)
        return out

    def constructor(self, cls: dict[str, Any]) -> tuple[str, str]:
        for n in (*CTOR_NAMES, cls["name"]):
            if n in cls["methods"]:
                return cls["methods"][n], f"{cls['name']}.{n}"
        return cls["key"], cls["name"]

    def find_symbol_in(self, paths: list[str], name: str, prefer_default: bool = False) -> str | None:
        for t in paths:
            if t not in self.files:
                continue
            if prefer_default:
                default = self.files[t].analysis.get("default_export")
                if default and self.sym[t].get(default):
                    return self.sym[t][default]
            key = self.sym[t].get(name)
            if key and "." not in name:
                return key
        return None

    def is_builtin(self, path: str, name: str, receiver: str | None) -> bool:
        lang = self.lang[path]
        root = (receiver or name).split(".")[0].split("::")[0].split("->")[0]
        if lang == "python":
            if receiver is None and name in PY_BUILTINS:
                return True
            alias = self.aliases[path].get(root)
            if alias is None:
                return False
            mod = alias.get("module") or ""
            return mod.split(".")[0] in STDLIB and alias.get("level", 0) == 0
        if lang == "js":
            return root in JS_GLOBALS
        if lang in ("java", "kotlin") and root in (
            "System",
            "String",
            "Math",
            "Objects",
            "List",
            "Arrays",
            "Collections",
            "Integer",
            "Long",
            "Optional",
            "Thread",
        ):
            return True
        if lang == "rust" and root in ("std", "core", "String", "Vec", "Box", "Some", "Ok", "Err", "format"):
            return True
        if lang == "csharp" and root in ("Console", "Environment", "Math", "String", "Task", "Guid", "DateTime"):
            return True
        if (
            lang == "go"
            and receiver
            and root
            in (
                "fmt",
                "os",
                "strings",
                "strconv",
                "errors",
                "time",
                "log",
                "io",
                "context",
                "sync",
                "sort",
                "bytes",
                "math",
                "json",
            )
        ):
            return True
        if lang == "cpp" and root == "std":
            return True
        return name in LANG_BUILTINS.get(lang, set()) and receiver is None

    # -- resolution --------------------------------------------------------------
    def resolve(self, path: str, c: dict[str, Any]) -> ResolvedCall | None:
        caller_qual = c.get("caller") or "<module>"
        caller_key = self.sym[path].get(caller_qual) or f"file:{path}"
        expr = str(c.get("callee") or "")[:200]
        name = c.get("name")
        recv = c.get("receiver")
        kind = c.get("kind", "call")
        cls_scope = c.get("class_scope")
        line = c.get("line")
        lang = self.lang[path]

        def out(
            key: str | None, symbol: str | None, resolution: str, confidence: str, reason: str | None = None
        ) -> ResolvedCall:
            return ResolvedCall(caller_key, caller_qual, key, symbol, expr, path, line, resolution, confidence, reason)

        def unresolved(reason: str) -> ResolvedCall | None:
            if kind == "callback":
                return None  # an argument that is not a known function is just a value
            return out(None, None, "unresolved", "unresolved", reason)

        if c.get("dynamic"):
            return unresolved(c["dynamic"])
        if not name:
            return unresolved("callee could not be determined statically")
        if self.is_builtin(path, name, recv):
            if kind != "callback":
                self.builtin_calls += 1
            return None

        if kind == "new" and recv is None:
            hit = self.find_class(path, expr)
            if hit:
                key, sym = self.constructor(hit[0])
                return out(key, sym, "constructor", hit[1])
            return unresolved(f"class '{_clean_type(expr)}' is not defined in the repository")

        if recv is None:
            for q in (f"{caller_qual}.{name}", f"{cls_scope}.{name}" if cls_scope else None, name):
                if q and self.sym[path].get(q):
                    key = self.sym[path][q]
                    if self.kind.get(key) == "class":
                        ctor, sym = self.constructor(self.class_info[key])
                        return out(ctor, sym, "constructor", "high")
                    res = (
                        "self_method"
                        if cls_scope and q.startswith(f"{cls_scope}.")
                        else ("local" if q.startswith(f"{caller_qual}.") else "same_file")
                    )
                    return out(
                        key,
                        q,
                        "decorator" if kind == "decorator" else ("callback" if kind == "callback" else res),
                        "high" if kind != "callback" else "medium",
                    )
            alias = self.aliases[path].get(name)
            if alias is not None:
                targets = self.imported_files(path, name)
                real = alias.get("name") or name
                found = self.find_symbol_in(targets, real, prefer_default=real == "default")
                if found:
                    if self.kind.get(found) == "class":
                        ctor, sym = self.constructor(self.class_info[found])
                        return out(ctor, sym, "constructor", "high")
                    return out(
                        found,
                        f"{alias.get('module')}:{real}",
                        "callback" if kind == "callback" else ("decorator" if kind == "decorator" else "import"),
                        "medium" if kind == "callback" else "high",
                    )
                if not targets:
                    return out(None, f"{alias.get('module')}:{real}", "external_package", "high")
                return unresolved(f"'{real}' is imported from {alias.get('module')} but not found there")
            if cls_scope and lang in ("java", "kotlin", "csharp", "cpp", "swift", "php", "ruby"):
                cls_key = self.sym[path].get(cls_scope)
                mhit = self.method_in_hierarchy(cls_key, name) if cls_key else None
                if mhit:
                    return out(
                        mhit[0],
                        f"{cls_scope}.{name}",
                        "inherited_method" if mhit[1] else "self_method",
                        "medium" if mhit[1] else "high",
                    )
            related = self.related_files(path)
            found = self.find_symbol_in(related, name)
            if found:
                return out(found, name, "callback" if kind == "callback" else "same_package", "medium")
            if lang in ("c", "cpp", "go", "rust", "swift", "kotlin", "php", "ruby", "csharp", "java"):
                hits = self.funcs_by_name.get(name, [])
                if len(hits) == 1:
                    return out(hits[0], name, "unique_name", "medium")
            if lang == "python" and any(a.get("name") == "*" for a in self.aliases[path].values()):
                return unresolved(f"'{name}' may come from a star import")
            return unresolved(f"'{name}' is not defined in the repository or its imports")

        # Receiver present.
        if recv in ("self", "this", "$this", "@"):
            cls_key = self.sym[path].get(cls_scope) if cls_scope else None
            if not cls_key:
                return unresolved("self/this outside a known class")
            mhit = self.method_in_hierarchy(cls_key, name)
            if mhit:
                return out(
                    mhit[0],
                    f"{cls_scope}.{name}",
                    "inherited_method" if mhit[1] else "self_method",
                    "medium" if mhit[1] else ("medium" if kind == "callback" else "high"),
                )
            return unresolved(f"method '{name}' not found in {cls_scope} or its in-repository base classes")
        if recv in ("super()", "super", "base", "parent"):
            cls_key = self.sym[path].get(cls_scope) if cls_scope else None
            for base_key, _ in self.base_keys.get(cls_key or "", []):
                mhit = self.method_in_hierarchy(base_key, name)
                if mhit:
                    return out(mhit[0], f"super.{name}", "super_method", "high")
            return unresolved(f"'{name}' is not defined by an in-repository base class")

        root = recv.split(".")[0].split("::")[0]
        alias = self.aliases[path].get(root)
        if alias is not None and root == recv:
            targets = self.imported_files(path, root)
            if targets:
                found = self.find_symbol_in(targets, name)
                if found:
                    return out(found, f"{alias.get('module')}.{name}", "module_attribute", "high")
                hit = self.find_class(path, root)
                if hit:
                    m = self.method_in_hierarchy(hit[0]["key"], name)
                    if m:
                        return out(
                            m[0],
                            self.symbol_of(m[0]),
                            "inherited_method" if m[1] else "class_method",
                            "medium" if m[1] else hit[1],
                        )
                    if name in CTOR_NAMES:
                        key, sym = self.constructor(hit[0])
                        return out(key, sym, "constructor", hit[1])
                if lang == "python":
                    found = self.find_symbol_in(self.submodule_files(alias), name)
                    if found:
                        return out(found, f"{alias.get('module')}.{root}.{name}", "module_attribute", "high")
                return unresolved(f"'{name}' not found in module {alias.get('module')}")
            return out(None, f"{alias.get('module')}.{name}", "external_package", "high")

        cls_hit = self.find_class(path, recv) if recv[:1].isupper() or lang == "python" else None
        if cls_hit and _clean_type(recv) == recv.split("::")[-1].split(".")[-1]:
            cls = cls_hit[0]
            if name in CTOR_NAMES or (lang == "rust" and name in ("new", "default")):
                key, sym = self.constructor(cls)
                if key == cls["key"] and name in cls["methods"]:
                    key, sym = cls["methods"][name], f"{cls['name']}.{name}"
                return out(key, sym, "constructor", cls_hit[1])
            m = self.method_in_hierarchy(cls["key"], name)
            if m:
                return out(
                    m[0],
                    self.symbol_of(m[0]),
                    "inherited_method" if m[1] else "class_method",
                    "medium" if m[1] else cls_hit[1],
                )

        # Receiver is a variable: use an inferred type when one exists.
        var = recv.replace("self.", "this.", 1) if recv.startswith("self.") else recv
        type_text = (
            self.var_types[path].get((caller_qual, recv))
            or self.var_types[path].get((caller_qual, var))
            or (self.var_types[path].get((cls_scope, var)) if cls_scope else None)
            or (self.var_types[path].get((cls_scope, f"this.{recv}")) if cls_scope else None)
        )
        if type_text:
            hit = self.find_class(path, type_text)
            if hit:
                m = self.method_in_hierarchy(hit[0]["key"], name)
                if m:
                    # Inherited methods keep their defining class as the callee symbol.
                    return out(m[0], self.symbol_of(m[0]), "type_inferred", "medium")
                return unresolved(f"method '{name}' not found on inferred type {hit[0]['name']}")
            return unresolved(f"receiver type '{_clean_type(type_text)}' is not defined in the repository")
        if lang in ("go",) and root in {a for a in self.aliases[path]}:
            return out(None, f"{root}.{name}", "external_package", "high")
        return unresolved(f"receiver '{recv[:60]}' has no statically known type (dynamic dispatch)")


def resolve_calls(
    files: dict[str, AnalysedFile],
    deps: DependencyReport,
    sym_by_file: dict[str, dict[str, str]],
    node_kind: dict[str, str],
    max_sites: int = 200_000,
) -> tuple[list[ResolvedCall], dict[str, Any]]:
    resolver = Resolver(files, deps, sym_by_file, node_kind)
    sites: list[ResolvedCall] = []
    seen: set[tuple[str, str, int | None, str]] = set()
    truncated = 0
    for path, f in files.items():
        for c in f.analysis.get("calls", []):
            r = resolver.resolve(path, c)
            if r is None:
                continue
            dedupe = (r.caller_key, r.callee_key or r.expression, r.line, r.resolution)
            if dedupe in seen:
                continue
            seen.add(dedupe)
            if len(sites) >= max_sites:
                truncated += 1
                continue
            sites.append(r)
            # Dynamic dispatch: a call to a method that subclasses override may reach those overrides too.
            if (
                r.callee_key
                and r.resolution in ("self_method", "type_inferred", "class_method")
                and r.confidence != "unresolved"
            ):
                owner = r.callee_symbol.rsplit(".", 1)[0] if r.callee_symbol and "." in r.callee_symbol else None
                cls_key = next(
                    (k for k, info in resolver.class_info.items() if r.callee_key in info["methods"].values()), None
                )
                if cls_key and owner:
                    for ov in resolver.overrides(cls_key, (r.callee_symbol or "").rsplit(".", 1)[-1]):
                        sites.append(
                            ResolvedCall(
                                r.caller_key,
                                r.caller_symbol,
                                ov,
                                f"override of {r.callee_symbol}",
                                r.expression,
                                r.path,
                                r.line,
                                "override_dispatch",
                                "medium",
                            )
                        )
    stats: dict[str, Any] = defaultdict(int)
    for s in sites:
        stats[f"confidence_{s.confidence}"] += 1
        stats[f"resolution_{s.resolution}"] += 1
    stats["builtin_calls_skipped"] = resolver.builtin_calls
    stats["truncated"] = truncated
    stats["inheritance"] = [(k, v) for k, v in resolver.base_keys.items() if v]
    return sites, dict(stats)

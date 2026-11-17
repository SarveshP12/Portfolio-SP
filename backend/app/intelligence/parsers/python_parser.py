"""Python analysis with the standard-library `ast` module (never imports or runs code)."""

from __future__ import annotations

import ast
import json
from typing import Any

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

PARSER = "python-ast"
ORM_BASES = {"Base", "DeclarativeBase", "Model", "db.Model", "models.Model", "SQLModel", "Document", "BaseDocument"}
SCHEMA_BASES = {"BaseModel", "pydantic.BaseModel", "Schema", "TypedDict"}
SETTINGS_BASES = {"BaseSettings", "pydantic_settings.BaseSettings"}
NN_BASES = {
    "nn.Module",
    "torch.nn.Module",
    "Module",
    "tf.keras.Model",
    "keras.Model",
    "Model",
    "pl.LightningModule",
    "LightningModule",
}
FIELD_CALLS = {"Column", "mapped_column", "Field", "relationship", "ForeignKey"}
ROUTER_CTORS = {"FastAPI": "FastAPI", "APIRouter": "FastAPI", "Flask": "Flask", "Blueprint": "Flask"}
READ_METHODS = {
    "query",
    "get",
    "filter",
    "filter_by",
    "all",
    "first",
    "scalars",
    "scalar",
    "execute",
    "find",
    "find_one",
}
ORM_WRITE_FUNCS = {"insert", "update", "delete"}
ML_TRAIN_CALLS = {"fit", "train", "fit_transform", "partial_fit", "train_on_batch", "backward"}
ML_EVAL_CALLS = {
    "accuracy_score",
    "f1_score",
    "precision_score",
    "recall_score",
    "roc_auc_score",
    "mean_squared_error",
    "mean_absolute_error",
    "r2_score",
    "classification_report",
    "confusion_matrix",
    "evaluate",
    "log_loss",
}
ML_PREPROC_CALLS = {
    "StandardScaler",
    "MinMaxScaler",
    "RobustScaler",
    "LabelEncoder",
    "OneHotEncoder",
    "SimpleImputer",
    "train_test_split",
    "get_dummies",
    "fillna",
    "dropna",
    "Tokenizer",
    "AutoTokenizer",
    "PCA",
    "TfidfVectorizer",
    "CountVectorizer",
    "Normalizer",
    "PolynomialFeatures",
    "KFold",
    "StratifiedKFold",
    "resample",
}
ML_SAVE_CALLS = {"save", "save_model", "dump", "save_pretrained", "export"}
ML_INFER_CALLS = {"predict", "predict_proba", "inference", "generate", "forward"}
DATASET_READS = {
    "read_csv",
    "read_parquet",
    "read_json",
    "read_excel",
    "load_dataset",
    "loadtxt",
    "load",
    "ImageFolder",
}
HTTP_CLIENTS = {"requests", "httpx", "aiohttp", "urllib"}


def _name(node: ast.AST | None) -> str:
    if node is None:
        return ""
    try:
        return ast.unparse(node)[:120]
    except Exception:  # noqa: BLE001
        return ""


def _str(node: ast.AST | None) -> str | None:
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def _kw(call: ast.Call, name: str) -> ast.AST | None:
    return next((k.value for k in call.keywords if k.arg == name), None)


def _last(dotted: str) -> str:
    return dotted.rsplit(".", 1)[-1].split("(")[0]


class _Visitor(ast.NodeVisitor):
    def __init__(self, path: str, out: dict[str, Any]) -> None:
        self.path = path
        self.out = out
        self.scope: list[tuple[str, str]] = []  # (kind, name)
        self.routers: dict[str, tuple[str, str]] = {}
        self.import_modules: set[str] = set()

    # -- helpers ---------------------------------------------------------
    @property
    def qual(self) -> str:
        return ".".join(n for _, n in self.scope) or "<module>"

    def marker(self, kind: str, detail: str, line: int) -> None:
        self.out["markers"].append({"kind": kind, "detail": detail[:160], "line": line, "symbol": self.qual})

    # -- imports ---------------------------------------------------------
    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            self.out["imports"].append({"module": alias.name, "names": [], "line": node.lineno, "level": 0})
            # `import a.b` binds `a`; `import a.b as c` binds `c` to module a.b.
            local = alias.asname or alias.name.split(".")[0]
            target = alias.name if alias.asname else alias.name.split(".")[0]
            self.out["aliases"].append(
                {"local": local, "module": target, "name": None, "level": 0, "line": node.lineno}
            )
            self._import_markers(alias.name, node.lineno)
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        module = node.module or ""
        names = [a.name for a in node.names][:30]
        self.out["imports"].append({"module": module, "names": names, "line": node.lineno, "level": node.level})
        for alias in node.names[:60]:
            self.out["aliases"].append(
                {
                    "local": alias.asname or alias.name,
                    "module": module,
                    "name": alias.name,
                    "level": node.level,
                    "line": node.lineno,
                }
            )
        if node.level == 0 and module:
            self._import_markers(module, node.lineno)
            for n in names:
                self._import_markers(f"{module}.{n}", node.lineno)
        self.generic_visit(node)

    def _import_markers(self, module: str, line: int) -> None:
        top = module.split(".")[0]
        self.import_modules.add(top)
        if module in AUTH_MODULES or top in AUTH_MODULES or module.startswith(AUTH_MODULE_PREFIXES):
            self.marker("auth", f"imports {module}", line)
        if top in BACKGROUND_MODULES:
            self.marker("background_task", f"imports {module}", line)
        if top in ML_FRAMEWORKS:
            self.marker("ml_framework", f"imports {module}", line)

    # -- definitions -----------------------------------------------------
    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        bases = [_name(b) for b in node.bases]
        decorators = [_name(d) for d in node.decorator_list]
        qual = ".".join([*(n for _, n in self.scope), node.name])
        self.out["symbols"].append(
            {
                "kind": "class",
                "name": node.name,
                "qualname": qual,
                "start": node.lineno,
                "end": getattr(node, "end_lineno", node.lineno),
                "doc": first_line(ast.get_docstring(node)),
                "bases": bases,
                "decorators": decorators,
                "params": [],
                "exported": not node.name.startswith("_"),
            }
        )
        self._entity(node, bases)
        if any(b in NN_BASES or b.endswith(("nn.Module", "LightningModule")) for b in bases):
            layers = []
            for sub in ast.walk(node):
                if isinstance(sub, ast.Call):
                    fn = _name(sub.func)
                    if fn.startswith(("nn.", "layers.", "torch.nn.", "tf.keras.layers.", "keras.layers.")):
                        layers.append(fn)
            self.out["markers"].append(
                {
                    "kind": "ml_model",
                    "detail": f"{node.name}({', '.join(bases)}) layers: {', '.join(layers[:12]) or 'n/a'}",
                    "line": node.lineno,
                    "symbol": qual,
                }
            )
        self.scope.append(("class", node.name))
        self.generic_visit(node)
        self.scope.pop()

    def _entity(self, node: ast.ClassDef, bases: list[str]) -> None:
        table = None
        fields: list[dict[str, str]] = []
        sqlmodel_table = any(k.arg == "table" and getattr(k.value, "value", False) is True for k in node.keywords)
        for stmt in node.body:
            if isinstance(stmt, ast.Assign) and any(getattr(t, "id", None) == "__tablename__" for t in stmt.targets):
                table = _str(stmt.value)
            elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
                fields.append({"name": stmt.target.id, "type": _name(stmt.annotation)[:60]})
            elif isinstance(stmt, ast.Assign) and isinstance(stmt.value, ast.Call):
                fn = _last(_name(stmt.value.func))
                if fn in FIELD_CALLS or fn.endswith("Field"):
                    for t in stmt.targets:
                        if isinstance(t, ast.Name):
                            fields.append({"name": t.id, "type": fn})
        fields = [f for f in fields if not f["name"].startswith("__") and f["name"] != "model_config"][:40]
        kind = None
        if table or sqlmodel_table:
            kind = "orm"
        elif any(b in ORM_BASES or b.endswith(("models.Model", "db.Model")) for b in bases) and fields:
            kind = "django" if any(b.endswith("models.Model") for b in bases) else "orm"
        elif any(b in SETTINGS_BASES for b in bases):
            kind = "settings"
            for f in fields:
                self.out["env_vars"].append({"name": f["name"].upper(), "line": node.lineno, "inferred": True})
        elif any(b in SCHEMA_BASES for b in bases):
            kind = "schema"
        if kind:
            self.out["entities"].append(
                {
                    "name": node.name,
                    "table": table or (node.name.lower() if kind in ("orm", "django") else None),
                    "kind": kind,
                    "fields": fields,
                    "start": node.lineno,
                    "end": getattr(node, "end_lineno", node.lineno),
                }
            )

    def _function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        in_class = bool(self.scope) and self.scope[-1][0] == "class"
        qual = ".".join([*(n for _, n in self.scope), node.name])
        decorators = [_name(d) for d in node.decorator_list]
        params = [a.arg for a in node.args.args if a.arg not in ("self", "cls")][:12]
        self.out["symbols"].append(
            {
                "kind": "method" if in_class else "function",
                "name": node.name,
                "qualname": qual,
                "start": node.lineno,
                "end": getattr(node, "end_lineno", node.lineno),
                "doc": first_line(ast.get_docstring(node)),
                "bases": [],
                "decorators": decorators,
                "params": params,
                "exported": not node.name.startswith("_"),
                "async": isinstance(node, ast.AsyncFunctionDef),
            }
        )
        if node.name.startswith("test_") or (self.scope and self.scope[-1][1].startswith("Test")):
            self.out["tests"].append({"name": qual, "line": node.lineno})
        for dec in node.decorator_list:
            self._decorator(dec, node.name, node.lineno)
            # Applying a decorator calls it with the function at definition time.
            target = dec.func if isinstance(dec, ast.Call) else dec
            self._call_record(target, getattr(dec, "lineno", node.lineno), kind="decorator", caller=self.qual)
        for arg in [*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs]:
            if arg.annotation is not None and arg.arg not in ("self", "cls"):
                self.out["var_types"].append(
                    {
                        "scope": qual,
                        "var": arg.arg,
                        "type": _name(arg.annotation)[:120],
                        "line": node.lineno,
                        "source": "annotation",
                    }
                )
        for default in [*node.args.defaults, *node.args.kw_defaults]:
            if isinstance(default, ast.Call) and _last(_name(default.func)) in ("Depends", "Security"):
                dep = _name(default.args[0]) if default.args else ""
                if any(k in dep.lower() for k in ("current_user", "auth", "token", "principal", "admin", "permission")):
                    self.marker("auth", f"{node.name} depends on {dep}", node.lineno)
        self.scope.append(("function", node.name))
        self.generic_visit(node)
        self.scope.pop()

    visit_FunctionDef = _function
    visit_AsyncFunctionDef = _function

    def _decorator(self, dec: ast.AST, handler: str, line: int) -> None:
        text = _name(dec)
        last = _last(text)
        if last in ("login_required", "jwt_required", "permission_required", "requires_auth", "user_passes_test"):
            self.marker("auth", f"@{text} on {handler}", line)
        if last in ("task", "shared_task", "periodic_task", "cron", "scheduled_job", "job", "actor"):
            self.marker("background_task", f"@{text} on {handler}", line)
        if not (isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute)):
            return
        owner = _name(dec.func.value)
        attr = dec.func.attr
        route = _str(dec.args[0]) if dec.args else (_str(_kw(dec, "path")) or _str(_kw(dec, "rule")))
        if route is None:
            return
        framework, prefix = self.routers.get(owner, ("", ""))
        if attr in (*HTTP_METHODS, "websocket", "api_route") and (framework or owner in ("app", "router", "api", "bp")):
            self.out["endpoints"].append(
                {
                    "method": attr.upper(),
                    "path": (prefix + route)[:200],
                    "handler": handler,
                    "framework": framework or "FastAPI",
                    "line": line,
                }
            )
        elif attr == "route":
            methods_node = _kw(dec, "methods")
            methods = [m for m in (_str(e) for e in getattr(methods_node, "elts", [])) if m] or ["GET"]
            for m in methods:
                self.out["endpoints"].append(
                    {
                        "method": m.upper(),
                        "path": (prefix + route)[:200],
                        "handler": handler,
                        "framework": framework or "Flask",
                        "line": line,
                    }
                )

    # -- statements and expressions -------------------------------------------
    def visit_Assign(self, node: ast.Assign) -> None:
        if isinstance(node.value, ast.Call):
            ctor = _last(_name(node.value.func))
            if ctor in ROUTER_CTORS:
                prefix = _str(_kw(node.value, "prefix")) or _str(_kw(node.value, "url_prefix")) or ""
                for t in node.targets:
                    if isinstance(t, ast.Name):
                        self.routers[t.id] = (ROUTER_CTORS[ctor], prefix)
                if ctor in ("FastAPI", "Flask"):
                    self.marker("app_entry", f"{ctor}() application instance", node.lineno)
            if ctor == "Celery":
                self.marker("background_task", "Celery() application", node.lineno)
            # Local type inference: `x = Foo(...)` / `self.x = Foo(...)` (resolver checks Foo is a class).
            ctor_text = _name(node.value.func)
            for t in node.targets:
                if isinstance(t, ast.Name):
                    self.out["var_types"].append(
                        {
                            "scope": self.qual,
                            "var": t.id,
                            "type": ctor_text,
                            "line": node.lineno,
                            "source": "constructor",
                        }
                    )
                elif isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and t.value.id == "self":
                    cls = self._class_scope()
                    if cls:
                        self.out["var_types"].append(
                            {
                                "scope": cls,
                                "var": f"self.{t.attr}",
                                "type": ctor_text,
                                "line": node.lineno,
                                "source": "constructor",
                            }
                        )
        self.generic_visit(node)

    def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
        if isinstance(node.target, ast.Name):
            self.out["var_types"].append(
                {
                    "scope": self.qual,
                    "var": node.target.id,
                    "type": _name(node.annotation)[:120],
                    "line": node.lineno,
                    "source": "annotation",
                }
            )
        elif isinstance(node.target, ast.Attribute) and _name(node.target.value) == "self":
            cls = self._class_scope()
            if cls:
                self.out["var_types"].append(
                    {
                        "scope": cls,
                        "var": f"self.{node.target.attr}",
                        "type": _name(node.annotation)[:120],
                        "line": node.lineno,
                        "source": "annotation",
                    }
                )
        self.generic_visit(node)

    def _class_scope(self) -> str | None:
        """Qualified name of the innermost enclosing class, if any."""
        names = [n for _, n in self.scope]
        for i in range(len(self.scope) - 1, -1, -1):
            if self.scope[i][0] == "class":
                return ".".join(names[: i + 1])
        return None

    def _call_record(self, func: ast.AST, line: int, kind: str = "call", caller: str | None = None) -> None:
        text = _name(func)
        record: dict[str, Any] = {"caller": caller or self.qual, "callee": text, "line": line, "kind": kind}
        if isinstance(func, ast.Attribute):
            record["receiver"] = _name(func.value)
            record["name"] = func.attr
            if isinstance(func.value, ast.Call):
                inner = _name(func.value.func)
                if inner == "super":
                    record["receiver"] = "super()"
                else:
                    record["dynamic"] = "method called on the result of another call"
            elif isinstance(func.value, ast.Subscript):
                record["dynamic"] = "method called on a subscripted value"
        elif isinstance(func, ast.Name):
            record["name"] = func.id
        elif isinstance(func, ast.Call) and _name(func.func) == "getattr":
            record["dynamic"] = "getattr() dispatch"
        elif isinstance(func, ast.Subscript):
            record["dynamic"] = "call through a subscripted lookup (e.g. handler table)"
        elif isinstance(func, ast.Lambda):
            record["dynamic"] = "immediately invoked lambda"
        else:
            record["dynamic"] = "callee is a computed expression"
        record["class_scope"] = self._class_scope()
        self.out["calls"].append(record)

    def visit_If(self, node: ast.If) -> None:
        t = node.test
        if (
            isinstance(t, ast.Compare)
            and isinstance(t.left, ast.Name)
            and t.left.id == "__name__"
            and any(_str(c) == "__main__" for c in t.comparators)
        ):
            self.marker("app_entry", 'if __name__ == "__main__"', node.lineno)
        self.generic_visit(node)

    def visit_Subscript(self, node: ast.Subscript) -> None:
        if _name(node.value) in ("os.environ", "environ"):
            key = _str(node.slice)
            if key and ENV_NAME.match(key):
                self.out["env_vars"].append({"name": key, "line": node.lineno})
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        fn = _name(node.func)
        last = _last(fn)
        line = node.lineno
        self._call_record(node.func, line)
        # Functions passed as arguments are likely invoked by the callee (callbacks, handlers, tasks).
        for arg in [*node.args, *(k.value for k in node.keywords)]:
            if isinstance(arg, (ast.Name, ast.Attribute)) and not isinstance(getattr(arg, "ctx", None), ast.Store):
                rec = {
                    "caller": self.qual,
                    "callee": _name(arg),
                    "line": line,
                    "kind": "callback",
                    "via": fn,
                    "class_scope": self._class_scope(),
                }
                if isinstance(arg, ast.Attribute):
                    rec["receiver"], rec["name"] = _name(arg.value), arg.attr
                else:
                    rec["name"] = arg.id
                self.out["calls"].append(rec)

        # Environment variables (names only).
        if fn in ("os.getenv", "os.environ.get", "environ.get", "getenv", "env", "config") and node.args:
            key = _str(node.args[0])
            if key and ENV_NAME.match(key):
                self.out["env_vars"].append({"name": key, "line": line})

        # Outbound HTTP to literal URLs.
        root = fn.split(".")[0]
        if root in HTTP_CLIENTS or last in ("urlopen", "AsyncClient", "Client") or root in ("client", "session"):
            url = _str(node.args[0]) if node.args else _str(_kw(node, "url")) or _str(_kw(node, "base_url"))
            host = host_of(url or "")
            if host:
                self.out["external"].append({"target": host, "via": fn, "line": line})

        # Data access.
        arg0 = node.args[0] if node.args else None
        if last in ("query", "select") and arg0 is not None and isinstance(arg0, (ast.Name, ast.Attribute)):
            self.out["data_access"].append(
                {"op": "read", "target": _last(_name(arg0)), "via": fn, "line": line, "caller": self.qual}
            )
        elif (
            last in ORM_WRITE_FUNCS
            and arg0 is not None
            and isinstance(arg0, (ast.Name, ast.Attribute))
            and root in ("sqlalchemy", "insert", "update", "delete", "sa")
        ):
            self.out["data_access"].append(
                {"op": "write", "target": _last(_name(arg0)), "via": fn, "line": line, "caller": self.qual}
            )
        elif (
            last in ("add", "add_all", "merge", "bulk_save_objects")
            and arg0 is not None
            and isinstance(arg0, ast.Call)
            and root in ("session", "db", "self", "s", "sess")
        ):
            self.out["data_access"].append(
                {"op": "write", "target": _last(_name(arg0.func)), "via": fn, "line": line, "caller": self.qual}
            )
        elif ".objects." in fn:
            model = fn.split(".objects.")[0].split(".")[-1]
            op = (
                "write"
                if last in ("create", "update", "delete", "bulk_create", "get_or_create", "update_or_create")
                else "read"
            )
            self.out["data_access"].append({"op": op, "target": model, "via": fn, "line": line, "caller": self.qual})
        elif last in ("select", "insert", "update", "delete", "upsert") and isinstance(node.func, ast.Attribute):
            inner = node.func.value
            if (
                isinstance(inner, ast.Call)
                and _last(_name(inner.func)) in ("table", "from_", "collection")
                and inner.args
            ):
                target = _str(inner.args[0])
                if target:
                    op = "read" if last == "select" else "write"
                    self.out["data_access"].append(
                        {"op": op, "target": target, "via": fn, "line": line, "caller": self.qual}
                    )

        # Background tasks.
        if fn.endswith("add_task"):
            self.marker("background_task", f"{fn}({_name(arg0)})", line)
        if last in ("delay", "apply_async", "enqueue", "send_task"):
            self.marker("background_task", fn, line)
        if last in ("add_job", "every") and ("scheduler" in fn or "schedule" in fn):
            self.marker("background_task", fn, line)

        # ML signals (only meaningful where an ML framework is imported; filtered later).
        if last in ML_PREPROC_CALLS:
            self.marker("ml_preprocessing", fn, line)
        if last in ML_TRAIN_CALLS and isinstance(node.func, ast.Attribute):
            self.marker("ml_training", fn, line)
        if last in ML_EVAL_CALLS:
            self.marker("ml_evaluation", fn, line)
        if last in ML_INFER_CALLS and isinstance(node.func, ast.Attribute):
            self.marker("ml_inference", fn, line)
        if last in ML_SAVE_CALLS and root in ("torch", "joblib", "pickle", "model", "self", "tf", "keras"):
            self.marker("ml_artifact", fn, line)
        if last in ("DataLoader", "Dataset", "TensorDataset"):
            self.marker("ml_dataset", fn, line)
        if last in DATASET_READS and (
            root in ("pd", "pandas", "np", "numpy", "datasets", "torchvision")
            or last in ("read_csv", "read_parquet", "load_dataset", "ImageFolder")
        ):
            src = _str(arg0) if arg0 is not None else None
            self.marker("ml_dataset", f"{fn}({src!r})" if src else fn, line)
        if last in ("Adam", "SGD", "AdamW", "RMSprop") and ("optim" in fn or "optimizers" in fn):
            self.marker("ml_training", f"optimizer {fn}", line)
        self.generic_visit(node)


def _post(out: dict[str, Any], visitor: _Visitor) -> None:
    ml = bool(visitor.import_modules & ML_FRAMEWORKS) or bool(visitor.import_modules & {"pandas", "numpy", "datasets"})
    if not ml:
        out["markers"] = [m for m in out["markers"] if not m["kind"].startswith("ml_") or m["kind"] == "ml_model"]
    if not visitor.import_modules & {"torch", "tensorflow", "keras", "pytorch_lightning", "lightning"}:
        out["markers"] = [m for m in out["markers"] if m["kind"] != "ml_model"]


def parse_python(path: str, source: str) -> dict[str, Any]:
    out = new_analysis("Python", PARSER)
    out["lines"] = source.count("\n") + 1
    try:
        tree = ast.parse(source, filename=path)
    except (SyntaxError, ValueError, RecursionError, MemoryError) as exc:
        out["errors"].append(f"{type(exc).__name__}: could not parse")
        return out
    out["module_doc"] = first_line(ast.get_docstring(tree))
    visitor = _Visitor(path, out)
    try:
        visitor.visit(tree)
    except RecursionError:
        out["errors"].append("RecursionError: file too deeply nested; partial analysis")
    _post(out, visitor)
    return cap(out)


def parse_notebook(path: str, source: str) -> dict[str, Any]:
    """Analyse each code cell separately; every item records its cell index."""
    out = new_analysis("Jupyter Notebook", "python-ast-notebook")
    try:
        nb = json.loads(source)
    except ValueError:
        out["errors"].append("invalid notebook JSON")
        return out
    cells = nb.get("cells", []) if isinstance(nb, dict) else []
    total = 0
    for index, cell in enumerate(cells):
        if not isinstance(cell, dict) or cell.get("cell_type") != "code":
            continue
        src = cell.get("source", "")
        src = "".join(src) if isinstance(src, list) else str(src)
        # IPython magics / shell escapes are not Python; blank them to keep line numbers.
        src = "\n".join("" if ln.lstrip().startswith(("%", "!")) else ln for ln in src.splitlines())
        total += src.count("\n") + 1
        part = parse_python(path, src)
        if part["errors"]:
            out["errors"].append(f"cell {index}: {part['errors'][0]}")
        for key in (
            "symbols",
            "imports",
            "calls",
            "endpoints",
            "entities",
            "data_access",
            "env_vars",
            "external",
            "markers",
            "tests",
            "aliases",
            "var_types",
        ):
            for item in part[key]:
                item["cell"] = index
                out[key].append(item)
    out["lines"] = total
    return cap(out)

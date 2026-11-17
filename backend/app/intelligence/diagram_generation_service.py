"""diagram_generation_service — Mermaid diagrams derived from evidence facts.

Diagrams are deterministic renderings of facts already extracted from the
code (module imports, external services, data models, endpoints). Every
diagram claim cites the facts it was drawn from, so it carries the same
evidence and approval guarantees as text. Nothing is drawn that the facts do
not contain.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

from app.intelligence.evidence_extraction_service import Fact, FactSheet

MAX_MODULES = 14
MAX_ENTITIES = 14
MAX_ENDPOINTS = 12


def _id(text: str, prefix: str) -> str:
    return prefix + re.sub(r"[^A-Za-z0-9_]", "_", text)[:48]


def _label(text: str) -> str:
    return re.sub(r'["`<>{}|]', "", text)[:60] or "?"


def architecture_diagram(sheet: FactSheet) -> tuple[str, list[Fact]] | None:
    deps = sheet.topic("module_dependency")
    services = sheet.topic("external_service")
    if not deps and not services:
        return None
    weight: Counter[str] = Counter()
    for f in deps:
        weight[f.data["from_module"]] += f.data.get("imports", 1)
        weight[f.data["to_module"]] += f.data.get("imports", 1)
    for f in services:
        weight[(f.path or ".").rsplit("/", 1)[0] if f.path and "/" in f.path else "."] += 1
    modules = [m for m, _ in weight.most_common(MAX_MODULES)]
    lines = ["flowchart LR"]
    for m in modules:
        lines.append(f'  {_id(m, "m_")}["{_label(m + "/" if m != "." else "(root)")}"]')
    used: list[Fact] = []
    for f in deps:
        a, b = f.data["from_module"], f.data["to_module"]
        if a in modules and b in modules:
            lines.append(f"  {_id(a, 'm_')} -->|{f.data.get('imports', 1)}| {_id(b, 'm_')}")
            used.append(f)
    for f in services[:10]:
        svc = f.data.get("service", "service")
        mod = f.path.rsplit("/", 1)[0] if f.path and "/" in f.path else "."
        lines.append(f'  {_id(svc, "s_")}(("{_label(svc)}"))')
        if mod in modules:
            lines.append(f"  {_id(mod, 'm_')} -.-> {_id(svc, 's_')}")
        used.append(f)
    lines.append("  classDef ext fill:#22232e,stroke:#b69cff,color:#f5f4f8")
    for f in services[:10]:
        lines.append(f"  class {_id(f.data.get('service', 'service'), 's_')} ext")
    return "\n".join(lines), used


def database_diagram(sheet: FactSheet) -> tuple[str, list[Fact]] | None:
    entities = sheet.topic("entity")[:MAX_ENTITIES]
    if not entities:
        return None
    lines = ["erDiagram"]
    names = {(f.data.get("table") or f.data.get("name") or "").lower(): f for f in entities}
    for f in entities:
        ent = _id(f.data.get("table") or f.data.get("name") or "entity", "")
        fields = f.data.get("fields") or []
        lines.append(f"  {ent} {{")
        for fld in fields[:10]:
            ftype = re.sub(r"[^A-Za-z0-9_]", "_", str(fld.get("type") or "field"))[:24] or "field"
            lines.append(f"    {ftype} {re.sub(r'[^A-Za-z0-9_]', '_', str(fld.get('name')))[:30]}")
        if not fields:
            lines.append("    unknown fields_not_parsed")
        lines.append("  }")
    for f in entities:
        src = _id(f.data.get("table") or f.data.get("name") or "entity", "")
        for ref in re.findall(r"references ([\w, ]+)", f.text):
            for target in [r.strip().lower() for r in ref.split(",")]:
                if target in names:
                    lines.append(
                        f"  {_id(str(names[target].data.get('table') or names[target].data.get('name')), '')} "
                        f'||--o{{ {src} : "referenced by"'
                    )
    return "\n".join(lines), entities


def request_flow_diagram(sheet: FactSheet) -> tuple[str, list[Fact]] | None:
    endpoints = sheet.topic("endpoint")[:MAX_ENDPOINTS]
    if not endpoints:
        return None
    access = sheet.topic("data_access")
    lines = ["flowchart LR"]
    used: list[Fact] = list(endpoints)
    for i, f in enumerate(endpoints):
        ep = f"e{i}"
        handler = f.symbol or "handler"
        lines.append(f'  {ep}["{_label(f.data.get("method", "") + " " + str(f.data.get("route", "")))}"]')
        h_id = _id(f"{f.path}_{handler}", "h_")
        lines.append(f'  {h_id}("{_label(handler)}")')
        lines.append(f"  {ep} --> {h_id}")
        for a in access:
            if a.path == f.path and a.symbol and (a.symbol == handler or a.symbol.endswith("." + handler)):
                t = str(a.data.get("target"))
                lines.append(f'  {_id(t, "d_")}[("{_label(t)}")]')
                lines.append(f"  {h_id} -->|{a.data.get('op')}| {_id(t, 'd_')}")
                used.append(a)
    return "\n".join(lines), used


def build_diagrams(sheet: FactSheet) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for key, title, fn in (
        ("architecture", "Module dependencies and external services", architecture_diagram),
        ("database", "Data model", database_diagram),
        ("api_flow", "Request flow: endpoints → handlers → data", request_flow_diagram),
    ):
        result = fn(sheet)
        if result is not None:
            out.append({"subsection": key, "title": title, "mermaid": result[0], "facts": result[1]})
        else:
            out.append({"subsection": key, "title": title, "mermaid": None, "facts": []})
    return out

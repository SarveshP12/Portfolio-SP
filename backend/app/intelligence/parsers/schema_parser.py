"""Schema-only parsers: SQL DDL, Prisma schema, and env templates (variable names only)."""

from __future__ import annotations

import re
from typing import Any

from app.intelligence.parsers.common import ENV_NAME, cap, new_analysis

_CREATE_TABLE = re.compile(
    r"create\s+table\s+(?:if\s+not\s+exists\s+)?(?:\"?[\w]+\"?\.)?\"?([A-Za-z_][\w]*)\"?\s*\(", re.I
)
_REFERENCES = re.compile(r"references\s+(?:\"?[\w]+\"?\.)?\"?([A-Za-z_][\w]*)\"?", re.I)
_PRISMA_MODEL = re.compile(r"^\s*model\s+(\w+)\s*\{", re.M)
_SQL_KEYWORDS = {"constraint", "primary", "foreign", "unique", "check", "index", "key", "exclude", "like"}


def _line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def _matching_paren(text: str, start: int) -> int:
    depth = 0
    for i in range(start, min(len(text), start + 200_000)):
        ch = text[i]
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return i
    return len(text) - 1


def parse_sql(path: str, source: str) -> dict[str, Any]:
    out = new_analysis("SQL", "sql-ddl")
    out["lines"] = source.count("\n") + 1
    for m in _CREATE_TABLE.finditer(source):
        end = _matching_paren(source, m.end() - 1)
        body = source[m.end() : end]
        fields = []
        for raw in re.split(r",\s*\n", body):
            line = raw.strip()
            if not line or line.split()[0].lower().strip('"') in _SQL_KEYWORDS:
                continue
            parts = line.split()
            if len(parts) >= 2:
                fields.append({"name": parts[0].strip('"'), "type": parts[1].rstrip(",")[:40]})
        refs = sorted({r.group(1) for r in _REFERENCES.finditer(body)})
        out["entities"].append(
            {
                "name": m.group(1),
                "table": m.group(1),
                "kind": "sql",
                "fields": fields[:40],
                "start": _line_of(source, m.start()),
                "end": _line_of(source, end),
                "references": refs,
            }
        )
    return cap(out)


def parse_prisma(path: str, source: str) -> dict[str, Any]:
    out = new_analysis("Prisma", "prisma-schema")
    out["lines"] = source.count("\n") + 1
    for m in _PRISMA_MODEL.finditer(source):
        end = source.find("}", m.end())
        body = source[m.end() : end if end != -1 else len(source)]
        fields, refs = [], []
        for raw in body.splitlines():
            parts = raw.strip().split()
            if len(parts) >= 2 and not parts[0].startswith(("@@", "//")):
                fields.append({"name": parts[0], "type": parts[1]})
                if "@relation" in raw:
                    refs.append(parts[1].rstrip("?[]"))
        out["entities"].append(
            {
                "name": m.group(1),
                "table": m.group(1),
                "kind": "prisma",
                "fields": fields[:40],
                "start": _line_of(source, m.start()),
                "end": _line_of(source, end if end != -1 else len(source)),
                "references": sorted(set(refs)),
            }
        )
    return cap(out)


def parse_env_template(path: str, source: str) -> dict[str, Any]:
    """Only variable NAMES are recorded; values (even example values) are never kept."""
    out = new_analysis("dotenv", "env-template")
    out["lines"] = source.count("\n") + 1
    for i, raw in enumerate(source.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        name = line.removeprefix("export ").split("=", 1)[0].strip()
        if ENV_NAME.match(name):
            out["env_vars"].append({"name": name, "line": i, "template": True})
    return cap(out)

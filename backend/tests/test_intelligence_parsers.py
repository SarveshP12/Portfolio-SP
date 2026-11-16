"""Static parsers: Tree-sitter (JS/TS), Python AST, notebooks, schema and config files."""

from __future__ import annotations

import json

from app.intelligence.dependency_analysis_service import js_package, service_for_host
from app.intelligence.parsers.config_parser import parse_package_json, parse_workflow
from app.intelligence.parsers.python_parser import parse_notebook, parse_python
from app.intelligence.parsers.schema_parser import parse_env_template, parse_prisma, parse_sql
from app.intelligence.parsers.ts_parser import parse_typescript

TS = """import { createClient } from "@supabase/supabase-js";
import express from "express";
const app = express();
/** Fetches users. */
export async function GET(req) {
  await supabase.from("users").select("*");
  await fetch("https://api.stripe.com/v1/charges");
  return process.env.STRIPE_KEY;
}
app.post("/api/items", createItem);
export default function Dashboard() { return <div/> }
class Repo extends BaseRepo { save() { return prisma.user.create({}) } }
await addDoc(collection(db, "orders"), {});
"""


def _by(items, key):
    return {i[key] for i in items}


def test_tree_sitter_symbols_routes_and_data_access():
    a = parse_typescript("src/app/api/users/route.tsx", TS)
    kinds = {(s["name"], s["kind"]) for s in a["symbols"]}
    assert ("GET", "function") in kinds  # route handler, not a React component
    assert ("Dashboard", "component") in kinds
    assert ("Repo", "class") in kinds and ("save", "method") in kinds
    assert next(s for s in a["symbols"] if s["name"] == "Repo")["bases"] == ["BaseRepo"]
    assert next(s for s in a["symbols"] if s["name"] == "GET")["doc"] == "Fetches users."
    assert {(e["method"], e["path"]) for e in a["endpoints"]} == {("GET", "/api/users"), ("POST", "/api/items")}
    assert {(d["op"], d["target"]) for d in a["data_access"]} == {
        ("read", "users"),
        ("write", "user"),
        ("write", "orders"),
    }
    assert _by(a["env_vars"], "name") == {"STRIPE_KEY"}
    assert _by(a["external"], "target") == {"api.stripe.com"}
    assert _by(a["imports"], "module") == {"@supabase/supabase-js", "express"}
    assert not a["errors"]


def test_tree_sitter_tolerates_broken_input():
    a = parse_typescript("src/x.ts", "export function (\n{{{")
    assert a["errors"]  # recorded, not raised


def test_python_models_routes_auth_and_ml():
    src = '''"""API."""
import os
import torch.nn as nn
from fastapi import APIRouter, Depends
router = APIRouter(prefix="/v1")
class Item(Base):
    __tablename__ = "items"
    id: Mapped[int]
class Net(nn.Module):
    def __init__(self):
        self.fc = nn.Linear(4, 2)
@router.get("/items")
def list_items(user=Depends(get_current_user)):
    os.getenv("API_KEY")
    return session.query(Item).all()
'''
    a = parse_python("app/api.py", src)
    assert a["module_doc"] == "API."
    assert a["endpoints"][0]["path"] == "/v1/items"
    assert a["entities"][0]["table"] == "items"
    assert {"auth", "ml_model"} <= _by(a["markers"], "kind")
    assert _by(a["env_vars"], "name") == {"API_KEY"}
    assert a["data_access"][0] == {
        "op": "read",
        "target": "Item",
        "via": "session.query",
        "line": 15,
        "caller": "list_items",
    }


def test_notebook_cells():
    nb = json.dumps(
        {
            "cells": [
                {
                    "cell_type": "code",
                    "source": ["%pip install x\n", "import pandas as pd\n", "df = pd.read_csv('d.csv')\n"],
                },
                {"cell_type": "code", "source": "from sklearn.metrics import f1_score\nf1_score(a, b)\n"},
            ]
        }
    )
    a = parse_notebook("n.ipynb", nb)
    kinds = {(m["kind"], m["cell"]) for m in a["markers"]}
    assert ("ml_dataset", 0) in kinds and ("ml_evaluation", 1) in kinds


def test_sql_prisma_and_env_names_only():
    sql = parse_sql(
        "m.sql",
        "create table if not exists public.orders (\n id bigint primary key,\n"
        " user_id bigint references users(id),\n constraint c check (id > 0)\n);",
    )
    e = sql["entities"][0]
    assert (e["table"], [f["name"] for f in e["fields"]], e["references"]) == ("orders", ["id", "user_id"], ["users"])
    prisma = parse_prisma("schema.prisma", "model Post {\n id Int @id\n author User @relation(fields: [a])\n}\n")
    assert prisma["entities"][0]["references"] == ["User"]
    env = parse_env_template(".env.example", "A_KEY=supersecret\n# c\nexport DB_URL=postgres://u:p@h/x\n")
    assert [v["name"] for v in env["env_vars"]] == ["A_KEY", "DB_URL"]
    assert "supersecret" not in json.dumps(env) and "postgres" not in json.dumps(env)


def test_config_parsers_have_line_numbers():
    pkg = parse_package_json("package.json", '{\n  "scripts": {\n    "dev": "next dev",\n    "test": "jest"\n  }\n}')
    assert {(c["name"], c["line"]) for c in pkg["config"]} == {("dev", 3), ("test", 4)}
    wf = parse_workflow(
        ".github/workflows/ci.yml", "name: CI\non:\n  push:\njobs:\n  test:\n    steps:\n      - run: npm test\n"
    )
    assert {(c["kind"], c["value"], c["line"]) for c in wf["config"]} >= {
        ("workflow_name", "CI", 1),
        ("trigger", "push", 3),
        ("job", "test", 5),
        ("run", "npm test", 7),
    }


def test_package_and_service_mapping():
    assert js_package("@scope/pkg/sub") == "@scope/pkg"
    assert js_package("lodash/fp") == "lodash"
    assert js_package("node:fs") is None and js_package("./x") is None
    assert service_for_host("abc.supabase.co") == "Supabase"
    assert service_for_host("example.org") == "example.org"

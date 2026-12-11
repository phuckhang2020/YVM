"""docs/openapi.json is the contract the web and iOS clients are built from.

The test compares a summary (paths, methods, parameters, schema fields) rather than the raw
file, so a FastAPI upgrade that only changes formatting does not break CI.
"""

import json

from app.export_openapi import OPENAPI_PATH
from app.main import create_app


def contract(spec: dict) -> dict:
    ops = {}
    for path, methods in spec["paths"].items():
        for method, op in methods.items():
            ops[f"{method.upper()} {path}"] = {
                "params": sorted(p["name"] for p in op.get("parameters", [])),
                "body": json.dumps(op.get("requestBody", {}).get("content", {}), sort_keys=True),
                "responses": sorted(op.get("responses", {})),
            }
    schemas = {
        name: {"fields": sorted(s.get("properties", {})), "required": sorted(s.get("required", []))}
        for name, s in spec.get("components", {}).get("schemas", {}).items()
    }
    return {"ops": ops, "schemas": schemas}


def test_committed_openapi_matches_code():
    assert OPENAPI_PATH.is_file(), "Run: python -m app.export_openapi"
    committed = json.loads(OPENAPI_PATH.read_text(encoding="utf-8"))
    assert contract(committed) == contract(create_app().openapi()), (
        "docs/openapi.json is out of date. Run: python -m app.export_openapi and commit it."
    )

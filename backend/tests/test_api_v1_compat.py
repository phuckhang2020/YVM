"""API v1 is frozen: installed iOS apps depend on it.

docs/api-v1.json is the v1 baseline. Compared with it, the current API may ADD endpoints,
optional parameters, optional request fields and response fields, but must not:
- remove or rename an endpoint or an HTTP method,
- remove a parameter, or add a new required parameter,
- remove a field from a response schema, or add a new required field to a request schema,
- change a field's basic type.

If a breaking change is truly needed, make it a new endpoint (or /api/v2) instead.
"""

import json
from pathlib import Path

from app.main import create_app

BASELINE = Path(__file__).resolve().parents[2] / "docs" / "api-v1.json"


def _ops(spec):
    for path, methods in spec["paths"].items():
        for method, op in methods.items():
            yield f"{method.upper()} {path}", op


def _schema_type(prop: dict) -> str:
    if "$ref" in prop:
        return prop["$ref"]
    if "anyOf" in prop:
        return "|".join(sorted(_schema_type(p) for p in prop["anyOf"]))
    if prop.get("type") == "array":
        return "array<" + _schema_type(prop.get("items", {})) + ">"
    return str(prop.get("type", "any"))


def test_api_v1_not_broken():
    old = json.loads(BASELINE.read_text(encoding="utf-8"))
    new = create_app().openapi()
    problems: list[str] = []

    new_ops = dict(_ops(new))
    for key, old_op in _ops(old):
        op = new_ops.get(key)
        if op is None:
            problems.append(f"endpoint removed: {key}")
            continue
        old_params = {p["name"] for p in old_op.get("parameters", [])}
        new_params = {p["name"]: p for p in op.get("parameters", [])}
        for name in old_params - set(new_params):
            problems.append(f"{key}: parameter removed: {name}")
        for name, p in new_params.items():
            if name not in old_params and p.get("required"):
                problems.append(f"{key}: new required parameter: {name}")

    old_schemas = old["components"]["schemas"]
    new_schemas = new["components"]["schemas"]
    for name, old_s in old_schemas.items():
        if name not in new_schemas:
            problems.append(f"schema removed: {name}")
            continue
        new_s = new_schemas[name]
        old_props, new_props = old_s.get("properties", {}), new_s.get("properties", {})
        for field, prop in old_props.items():
            if field not in new_props:
                problems.append(f"{name}.{field} removed")
            elif _schema_type(prop) != _schema_type(new_props[field]):
                problems.append(f"{name}.{field} type changed: {_schema_type(prop)} -> {_schema_type(new_props[field])}")
        for field in set(new_s.get("required", [])) - set(old_s.get("required", [])):
            if field not in old_props:
                problems.append(f"{name}.{field} is a new required field")

    assert not problems, "API v1 broken:\n" + "\n".join(problems)


def test_baseline_detects_a_removed_field(monkeypatch):
    """Guard the guard: removing a response field must fail the check."""
    import app.main as main_mod

    real = main_mod.create_app

    def broken_app():
        app = real()
        spec = app.openapi()
        spec["components"]["schemas"]["VideoCard"]["properties"].pop("thumb_url")
        app.openapi_schema = spec
        return app

    monkeypatch.setattr("tests.test_api_v1_compat.create_app", broken_app)
    try:
        test_api_v1_not_broken()
    except AssertionError as e:
        assert "VideoCard.thumb_url removed" in str(e)
    else:
        raise AssertionError("compat check did not notice the removed field")

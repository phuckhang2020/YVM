"""Write the API contract to docs/openapi.json.

    python -m app.export_openapi

Run this after changing any endpoint or schema, and commit the result.
tests/test_openapi.py fails if the committed file is out of date.
"""

import json
from pathlib import Path

OPENAPI_PATH = Path(__file__).resolve().parents[2] / "docs" / "openapi.json"


def render() -> str:
    from app.main import create_app

    return json.dumps(create_app().openapi(), indent=2, ensure_ascii=False, sort_keys=True) + "\n"


if __name__ == "__main__":
    OPENAPI_PATH.write_text(render(), encoding="utf-8")
    print(f"Wrote {OPENAPI_PATH}")

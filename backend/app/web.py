"""Serve the built React app (web/dist) from the same port as the API.

/assets/* are static files; any other path that is not the API or the API docs returns
index.html so the browser router can handle it (e.g. /watch/12 after a page reload).
"""

import mimetypes
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

RESERVED_PREFIXES = ("api/", "docs", "redoc", "openapi.json")
mimetypes.add_type("application/manifest+json", ".webmanifest")


def mount_web(app: FastAPI, web_dir: Path) -> bool:
    index = web_dir / "index.html"
    if not index.is_file():
        return False
    assets = web_dir / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="web-assets")
    root = web_dir.resolve()

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith(RESERVED_PREFIXES):
            raise HTTPException(status_code=404)
        candidate = (root / path).resolve()
        if path and candidate.is_file() and candidate.is_relative_to(root):
            return FileResponse(candidate)  # favicon.svg, manifest, ...
        return FileResponse(index, headers={"Cache-Control": "no-cache"})

    return True

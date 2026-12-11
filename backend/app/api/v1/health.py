from fastapi import APIRouter
from pydantic import BaseModel

from app import __version__
from app.db import current_revision


class DatabaseHealth(BaseModel):
    ok: bool
    revision: str | None
    error: str | None = None


class HealthResponse(BaseModel):
    status: str
    app_version: str
    yt_dlp_version: str | None
    database: DatabaseHealth


router = APIRouter(tags=["system"])


def _yt_dlp_version() -> str | None:
    try:
        from yt_dlp.version import __version__ as v

        return v
    except Exception:  # noqa: BLE001
        return None


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    try:
        rev = current_revision()
        db = DatabaseHealth(ok=rev is not None, revision=rev, error=None if rev else "no schema, run migrations")
    except Exception as exc:  # noqa: BLE001
        db = DatabaseHealth(ok=False, revision=None, error=str(exc))
    return HealthResponse(
        status="ok" if db.ok else "degraded",
        app_version=__version__,
        yt_dlp_version=_yt_dlp_version(),
        database=db,
    )

import shutil
import subprocess
from functools import lru_cache

from fastapi import APIRouter
from pydantic import BaseModel

from app import __version__
from app.api.deps import DbSession
from app.db import current_revision
from app.schemas import PublicConfig
from app.models.settings import ADMIN_PASSWORD_LENGTH
from app.services import app_settings


class DatabaseHealth(BaseModel):
    ok: bool
    revision: str | None
    error: str | None = None


class ToolsHealth(BaseModel):
    """What the downloader needs: ffmpeg (merge MP4), deno + yt-dlp-ejs (YouTube JS challenges)."""

    ffmpeg: bool
    deno: str | None
    yt_dlp_ejs: str | None


class HealthResponse(BaseModel):
    status: str
    app_version: str
    yt_dlp_version: str | None
    database: DatabaseHealth
    tools: ToolsHealth


router = APIRouter(tags=["system"])


def _yt_dlp_version() -> str | None:
    try:
        from yt_dlp.version import __version__ as v

        return v
    except Exception:  # noqa: BLE001
        return None


@lru_cache(maxsize=1)
def tools_health() -> ToolsHealth:
    deno = None
    if shutil.which("deno"):
        try:
            out = subprocess.run(["deno", "--version"], capture_output=True, text=True, timeout=10).stdout
            deno = out.split()[1] if out else "?"
        except Exception:  # noqa: BLE001
            deno = "?"
    try:
        from importlib.metadata import version

        ejs = version("yt-dlp-ejs")
    except Exception:  # noqa: BLE001
        ejs = None
    return ToolsHealth(ffmpeg=shutil.which("ffmpeg") is not None, deno=deno, yt_dlp_ejs=ejs)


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
        tools=tools_health(),
    )


@router.get("/config", response_model=PublicConfig, summary="Language and time zone for all clients (no login)")
def public_config(session: DbSession) -> PublicConfig:
    return PublicConfig(
        language=app_settings.language(session),
        timezone=app_settings.timezone_name(session),
        app_version=__version__,
        admin_password_length=_int_or_none(app_settings.get_value(session, ADMIN_PASSWORD_LENGTH)),
    )


def _int_or_none(value: str | None) -> int | None:
    return int(value) if value and value.isdigit() else None

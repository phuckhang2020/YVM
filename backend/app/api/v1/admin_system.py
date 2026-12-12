import shutil

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import func, select

from app import __version__
from app.api.deps import AdminDep, DbSession
from app.api.v1.health import _yt_dlp_version
from app.config import get_settings
from datetime import datetime

from app.models import ChannelItem, DownloadJob, ItemStatus, JobStatus, Video
from app.models.settings import (
    ADMIN_PASSWORD_HASH,
    ADMIN_PASSWORD_LENGTH,
    DEFAULT_QUALITY,
    LANGUAGE,
    MIN_FREE_GB,
    TIMEZONE,
    YTDLP_AUTO_UPDATE,
    YTDLP_LAST_CHECK,
    YTDLP_LAST_RESULT,
    YTDLP_LATEST,
    YTDLP_UPDATE_REQUESTED,
)
from app.schemas import JobCounts, PasswordChange, SettingsOut, SettingsPatch, SystemOut, YtDlpOut, YtDlpPatch
from app.services import app_settings, ytdlp_update
from app.services.security import hash_secret, login_throttle, verify_secret

router = APIRouter(prefix="/admin", tags=["admin: system"])

GB = 1024**3


@router.get("/system", response_model=SystemOut)
def system(_: AdminDep, session: DbSession):
    usage = shutil.disk_usage(get_settings().media_dir)
    counts = dict(session.execute(select(DownloadJob.status, func.count()).group_by(DownloadJob.status)).all())
    return SystemOut(
        app_version=__version__,
        yt_dlp_version=_yt_dlp_version(),
        disk_total_gb=round(usage.total / GB, 1),
        disk_free_gb=round(usage.free / GB, 1),
        min_free_gb=app_settings.min_free_gb(session),
        video_count=session.scalar(select(func.count(Video.id))) or 0,
        library_size_bytes=session.scalar(select(func.coalesce(func.sum(Video.filesize), 0))) or 0,
        jobs=JobCounts(
            queued=counts.get(JobStatus.QUEUED, 0),
            running=counts.get(JobStatus.RUNNING, 0),
            failed=counts.get(JobStatus.FAILED, 0),
        ),
        pending_channel_items=session.scalar(
            select(func.count(ChannelItem.id)).where(ChannelItem.status == ItemStatus.PENDING)
        )
        or 0,
    )


def _ytdlp_out(session) -> YtDlpOut:
    last = app_settings.get_value(session, YTDLP_LAST_CHECK)
    try:
        last_at = datetime.fromisoformat(last) if last else None
    except ValueError:
        last_at = None
    return YtDlpOut(
        loaded_version=ytdlp_update.loaded_version(),
        installed_version=ytdlp_update.installed_marker(),
        latest_version=app_settings.get_value(session, YTDLP_LATEST),
        auto_update=ytdlp_update.auto_update_enabled(session),
        last_check_at=last_at,
        last_result=app_settings.get_value(session, YTDLP_LAST_RESULT),
        update_requested=app_settings.get_value(session, YTDLP_UPDATE_REQUESTED) == "1",
    )


@router.get("/yt-dlp", response_model=YtDlpOut, summary="yt-dlp version and automatic update status")
def ytdlp_status(_: AdminDep, session: DbSession):
    return _ytdlp_out(session)


@router.patch("/yt-dlp", response_model=YtDlpOut)
def ytdlp_settings(body: YtDlpPatch, _: AdminDep, session: DbSession):
    app_settings.set_value(session, YTDLP_AUTO_UPDATE, "1" if body.auto_update else "0")
    session.commit()
    return _ytdlp_out(session)


@router.post("/yt-dlp/update", response_model=YtDlpOut, status_code=status.HTTP_202_ACCEPTED,
             summary="Ask the worker to check for a new yt-dlp now")
def ytdlp_update_now(_: AdminDep, session: DbSession):
    app_settings.set_value(session, YTDLP_UPDATE_REQUESTED, "1")
    session.commit()
    return _ytdlp_out(session)


def _settings_out(session) -> SettingsOut:
    return SettingsOut(
        default_quality=app_settings.default_quality(session),
        min_free_gb=app_settings.min_free_gb(session),
        allowed_qualities=list(app_settings.ALLOWED_QUALITIES),
        language=app_settings.language(session),
        allowed_languages=list(app_settings.ALLOWED_LANGUAGES),
        timezone=app_settings.timezone_name(session),
    )


@router.get("/settings", response_model=SettingsOut)
def get_app_settings(_: AdminDep, session: DbSession):
    return _settings_out(session)


@router.patch("/settings", response_model=SettingsOut)
def update_app_settings(body: SettingsPatch, _: AdminDep, session: DbSession):
    if body.default_quality is not None:
        app_settings.set_value(session, DEFAULT_QUALITY, str(body.default_quality))
    if body.min_free_gb is not None:
        app_settings.set_value(session, MIN_FREE_GB, str(body.min_free_gb))
    if body.language is not None:
        app_settings.set_value(session, LANGUAGE, body.language)
    if body.timezone is not None:
        if not app_settings.is_valid_timezone(body.timezone):
            raise HTTPException(422, detail={"code": "invalid_timezone"})
        app_settings.set_value(session, TIMEZONE, body.timezone)
    session.commit()
    return _settings_out(session)


@router.post("/password", status_code=status.HTTP_204_NO_CONTENT, summary="Change admin password (logs out other devices)")
def change_password(body: PasswordChange, _: AdminDep, session: DbSession):
    stored = app_settings.get_value(session, ADMIN_PASSWORD_HASH)
    if not stored or not verify_secret(stored, body.current_password):
        login_throttle.record_failure("admin")
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="invalid_password")
    app_settings.set_value(session, ADMIN_PASSWORD_HASH, hash_secret(body.new_password))
    app_settings.set_value(session, ADMIN_PASSWORD_LENGTH, str(len(body.new_password)))
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)

import shutil

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import func, select

from app import __version__
from app.api.deps import AdminDep, DbSession
from app.api.v1.health import _yt_dlp_version
from app.config import get_settings
from app.models import DownloadJob, JobStatus, Video
from app.models.settings import ADMIN_PASSWORD_HASH, DEFAULT_QUALITY, LANGUAGE, MIN_FREE_GB, TIMEZONE
from app.schemas import JobCounts, PasswordChange, SettingsOut, SettingsPatch, SystemOut
from app.services import app_settings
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
    )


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
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)

"""Read and write the key/value settings table with typed helpers."""

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import AppSetting
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.models.settings import DEFAULT_QUALITY, LANGUAGE, MIN_FREE_GB, TIMEZONE

ALLOWED_QUALITIES = (360, 480, 720, 1080)
ALLOWED_LANGUAGES = ("vi", "en")
DEFAULT_LANGUAGE = "vi"
DEFAULT_TIMEZONE = "Asia/Ho_Chi_Minh"


def get_value(session: Session, key: str) -> str | None:
    row = session.get(AppSetting, key)
    return row.value if row else None


def set_value(session: Session, key: str, value: str) -> None:
    row = session.get(AppSetting, key)
    if row:
        row.value = value
    else:
        session.add(AppSetting(key=key, value=value))


def get_int(session: Session, key: str, default: int) -> int:
    raw = get_value(session, key)
    try:
        return int(raw) if raw is not None else default
    except ValueError:
        return default


def default_quality(session: Session) -> int:
    return get_int(session, DEFAULT_QUALITY, get_settings().default_quality)


def min_free_gb(session: Session) -> int:
    return get_int(session, MIN_FREE_GB, get_settings().min_free_gb)


def language(session: Session) -> str:
    value = get_value(session, LANGUAGE)
    return value if value in ALLOWED_LANGUAGES else DEFAULT_LANGUAGE


def is_valid_timezone(name: str) -> bool:
    try:
        ZoneInfo(name)
        return True
    except (ZoneInfoNotFoundError, ValueError):
        return False


def timezone_name(session: Session) -> str:
    value = get_value(session, TIMEZONE)
    return value if value and is_valid_timezone(value) else DEFAULT_TIMEZONE


def timezone(session: Session) -> ZoneInfo:
    return ZoneInfo(timezone_name(session))

"""Read and write the key/value settings table with typed helpers."""

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import AppSetting
from app.models.settings import DEFAULT_QUALITY, MIN_FREE_GB

ALLOWED_QUALITIES = (360, 480, 720, 1080)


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

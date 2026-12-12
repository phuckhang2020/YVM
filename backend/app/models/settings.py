from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

# Known keys
ADMIN_PASSWORD_HASH = "admin_password_hash"
DEFAULT_QUALITY = "default_quality"
MIN_FREE_GB = "min_free_gb"
LANGUAGE = "language"
TIMEZONE = "timezone"
ADMIN_PASSWORD_LENGTH = "admin_password_length"
YTDLP_AUTO_UPDATE = "ytdlp_auto_update"
YTDLP_LAST_CHECK = "ytdlp_last_check"
YTDLP_LAST_RESULT = "ytdlp_last_result"
YTDLP_LATEST = "ytdlp_latest"
YTDLP_UPDATE_REQUESTED = "ytdlp_update_requested"


class AppSetting(Base):
    """Key/value settings editable from the admin Settings page."""

    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[str] = mapped_column(Text)

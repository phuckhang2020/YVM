from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

# Known keys
ADMIN_PASSWORD_HASH = "admin_password_hash"
DEFAULT_QUALITY = "default_quality"
MIN_FREE_GB = "min_free_gb"
LANGUAGE = "language"
TIMEZONE = "timezone"


class AppSetting(Base):
    """Key/value settings editable from the admin Settings page."""

    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[str] = mapped_column(Text)

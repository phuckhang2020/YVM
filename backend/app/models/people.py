from datetime import date, datetime

from sqlalchemy import Boolean, Column, Date, ForeignKey, Integer, String, Table
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UTCDateTime, utcnow
from app.models.catalog import Category

profile_categories = Table(
    "profile_categories",
    Base.metadata,
    Column("profile_id", ForeignKey("profiles.id", ondelete="CASCADE"), primary_key=True),
    Column("category_id", ForeignKey("categories.id", ondelete="CASCADE"), primary_key=True),
)


class Profile(Base):
    """A family member's profile (parent or child).

    all_categories=True: sees every category, including ones created later (adults).
    Otherwise: sees only videos in the categories assigned below (children).
    """

    __tablename__ = "profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    avatar: Mapped[str | None] = mapped_column(String(100))
    pin_hash: Mapped[str | None] = mapped_column(String(200))
    # Shown as that many dots on the PIN pad (None for PINs set before this was stored, learned at next sign-in).
    pin_length: Mapped[int | None] = mapped_column(Integer)
    all_categories: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    autoplay_next: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    # Screen time: minutes per day (None = no limit) and an allowed window "HH:MM"-"HH:MM" (both or neither).
    limit_weekday_min: Mapped[int | None] = mapped_column(Integer)
    limit_weekend_min: Mapped[int | None] = mapped_column(Integer)
    allowed_start: Mapped[str | None] = mapped_column(String(5))
    allowed_end: Mapped[str | None] = mapped_column(String(5))
    # May save videos on the iPhone to watch without a connection.
    allow_offline: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)

    categories: Mapped[list[Category]] = relationship(secondary=profile_categories)


class WatchProgress(Base):
    __tablename__ = "watch_progress"

    profile_id: Mapped[int] = mapped_column(
        ForeignKey("profiles.id", ondelete="CASCADE"), primary_key=True
    )
    video_id: Mapped[int] = mapped_column(
        ForeignKey("videos.id", ondelete="CASCADE"), primary_key=True
    )
    position_sec: Mapped[int] = mapped_column(Integer, default=0)
    completed: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow, index=True)


class WatchTime(Base):
    """Seconds watched per profile per local day (time zone from Settings), plus minutes a parent added."""

    __tablename__ = "watch_time"

    profile_id: Mapped[int] = mapped_column(ForeignKey("profiles.id", ondelete="CASCADE"), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    seconds: Mapped[int] = mapped_column(Integer, default=0)
    bonus_min: Mapped[int] = mapped_column(Integer, default=0)

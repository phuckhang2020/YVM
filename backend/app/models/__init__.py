"""All database models. Import from here so Alembic sees every table."""

from app.models.base import Base
from app.models.catalog import Category, Video, VideoStatus, video_categories
from app.models.jobs import DownloadJob, JobStatus
from app.models.people import Profile, WatchProgress, profile_categories
from app.models.settings import AppSetting

__all__ = [
    "AppSetting",
    "Base",
    "Category",
    "DownloadJob",
    "JobStatus",
    "Profile",
    "Video",
    "VideoStatus",
    "WatchProgress",
    "profile_categories",
    "video_categories",
]

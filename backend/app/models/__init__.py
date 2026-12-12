"""All database models. Import from here so Alembic sees every table."""

from app.models.base import Base
from app.models.catalog import Category, Playlist, PlaylistVideo, Video, VideoStatus, playlist_profiles, video_categories
from app.models.channels import Channel, ChannelItem, ItemStatus
from app.models.jobs import DownloadJob, JobStatus
from app.models.people import Profile, WatchProgress, WatchTime, profile_categories
from app.models.settings import AppSetting

__all__ = [
    "AppSetting",
    "Base",
    "Category",
    "Channel",
    "ChannelItem",
    "DownloadJob",
    "ItemStatus",
    "JobStatus",
    "Playlist",
    "PlaylistVideo",
    "Profile",
    "Video",
    "VideoStatus",
    "WatchProgress",
    "WatchTime",
    "playlist_profiles",
    "profile_categories",
    "video_categories",
]

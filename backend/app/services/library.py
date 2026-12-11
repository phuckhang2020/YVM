"""The one place that decides which videos a child's profile may see.

A video is visible to a profile when ALL of these hold:
- video.hidden is False
- video.status is READY
- the video is in at least one category assigned to the profile
Web and iOS both go through these functions.
"""

from __future__ import annotations

import shutil

from sqlalchemy import Select, and_, func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Video, VideoStatus, profile_categories, video_categories
from app.services.text import normalize_search

API_PREFIX = "/api/v1"


def visible_video_ids(profile_id: int) -> Select:
    return (
        select(video_categories.c.video_id)
        .join(profile_categories, profile_categories.c.category_id == video_categories.c.category_id)
        .where(profile_categories.c.profile_id == profile_id)
    )


def _visible_conditions(profile_id: int):
    return (
        Video.hidden.is_(False),
        Video.status == VideoStatus.READY,
        Video.id.in_(visible_video_ids(profile_id)),
    )


def visible_videos(profile_id: int) -> Select:
    return select(Video).where(*_visible_conditions(profile_id))


def visible_ids(profile_id: int) -> Select:
    """Ids of every video the profile may see (use inside IN (...))."""
    return select(Video.id).where(*_visible_conditions(profile_id))


def get_visible_video(session: Session, profile_id: int, video_id: int) -> Video | None:
    return session.scalar(visible_videos(profile_id).where(Video.id == video_id))


def apply_search(stmt: Select, q: str | None) -> Select:
    """Every word must appear in title or channel (diacritics ignored)."""
    words = normalize_search(q).split() if q else []
    conditions = []
    for w in words:
        escaped = w.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        conditions.append(Video.search_text.like(f"%{escaped}%", escape="\\"))
    return stmt.where(and_(*conditions)) if conditions else stmt


def apply_category(stmt: Select, category_id: int | None) -> Select:
    if category_id is None:
        return stmt
    return stmt.where(
        Video.id.in_(select(video_categories.c.video_id).where(video_categories.c.category_id == category_id))
    )


def paginate(session: Session, stmt: Select, page: int, page_size: int) -> tuple[list, int]:
    total = session.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    items = list(session.scalars(stmt.limit(page_size).offset((page - 1) * page_size)))
    return items, total


def video_dir(video: Video):
    return get_settings().videos_dir / video.youtube_id


def video_file(video: Video):
    return video_dir(video) / "video.mp4"


def thumb_file(video: Video):
    return video_dir(video) / "thumb.jpg"


def stream_url(video_id: int, media_token: str) -> str:
    return f"{API_PREFIX}/media/{video_id}/video?t={media_token}"


def thumb_url(video_id: int, media_token: str) -> str:
    return f"{API_PREFIX}/media/{video_id}/thumb?t={media_token}"


def delete_video_files(video: Video) -> None:
    folder = video_dir(video)
    if folder.exists():
        shutil.rmtree(folder)

"""Turn models into API responses (shared by the kid and admin routers)."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Category, Profile, Video, WatchProgress, video_categories
from app.schemas import AdminProfile, AdminVideo, CategoryOut, CategoryWithCount, VideoCard, VideoDetail
from app.services.library import stream_url, thumb_url


def progress_map(session: Session, profile_id: int, video_ids: list[int]) -> dict[int, WatchProgress]:
    if not video_ids:
        return {}
    rows = session.scalars(
        select(WatchProgress).where(WatchProgress.profile_id == profile_id, WatchProgress.video_id.in_(video_ids))
    )
    return {r.video_id: r for r in rows}


def video_card(video: Video, token: str, progress: WatchProgress | None = None) -> VideoCard:
    return VideoCard(
        id=video.id,
        title=video.title,
        channel_name=video.channel_name,
        duration_sec=video.duration_sec,
        added_at=video.added_at,
        thumb_url=thumb_url(video.id, token),
        position_sec=progress.position_sec if progress else None,
        completed=progress.completed if progress else False,
    )


def video_detail(video: Video, token: str, progress: WatchProgress | None, categories: list[Category]) -> VideoDetail:
    card = video_card(video, token, progress)
    return VideoDetail(
        **card.model_dump(),
        description=video.description,
        upload_date=video.upload_date,
        width=video.width,
        height=video.height,
        stream_url=stream_url(video.id, token),
        categories=[CategoryOut.model_validate(c) for c in sorted(categories, key=lambda c: (c.sort_order, c.name))],
    )


def admin_video(video: Video, token: str) -> AdminVideo:
    return AdminVideo(
        id=video.id,
        youtube_id=video.youtube_id,
        title=video.title,
        channel_name=video.channel_name,
        duration_sec=video.duration_sec,
        upload_date=video.upload_date,
        added_at=video.added_at,
        width=video.width,
        height=video.height,
        filesize=video.filesize,
        status=video.status,
        hidden=video.hidden,
        categories=[CategoryOut.model_validate(c) for c in sorted(video.categories, key=lambda c: (c.sort_order, c.name))],
        thumb_url=thumb_url(video.id, token),
        stream_url=stream_url(video.id, token),
    )


def categories_with_counts(session: Session, categories: list[Category], visible_ids=None) -> list[CategoryWithCount]:
    """visible_ids: optional select of video ids to count (kid view); None counts all videos."""
    if not categories:
        return []
    stmt = (
        select(video_categories.c.category_id, func.count())
        .where(video_categories.c.category_id.in_([c.id for c in categories]))
        .group_by(video_categories.c.category_id)
    )
    if visible_ids is not None:
        stmt = stmt.where(video_categories.c.video_id.in_(visible_ids))
    counts = dict(session.execute(stmt).all())
    return [
        CategoryWithCount(**CategoryOut.model_validate(c).model_dump(), video_count=counts.get(c.id, 0))
        for c in sorted(categories, key=lambda c: (c.sort_order, c.name))
    ]


def admin_profile(p: Profile, session: Session | None = None) -> AdminProfile:
    from app.models import playlist_profiles
    from app.services import screen_time

    extra = {}
    if session is not None:
        st = screen_time.status(session, p)
        extra = {
            "today_used_sec": st.used_sec,
            "today_limit_sec": st.limit_sec,
            "today_bonus_min": st.bonus_min,
            "playlist_ids": sorted(
                session.scalars(select(playlist_profiles.c.playlist_id).where(playlist_profiles.c.profile_id == p.id))
            ),
        }
    return AdminProfile(**extra,
        id=p.id,
        name=p.name,
        avatar=p.avatar,
        has_pin=p.pin_hash is not None,
        all_categories=p.all_categories,
        autoplay_next=p.autoplay_next,
        category_ids=sorted(c.id for c in p.categories),
        created_at=p.created_at,
        limit_weekday_min=p.limit_weekday_min,
        limit_weekend_min=p.limit_weekend_min,
        allowed_start=p.allowed_start,
        allowed_end=p.allowed_end,
        allow_offline=p.allow_offline,
    )

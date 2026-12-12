"""The one place that decides which videos a profile may see.

A video is visible to a profile when ALL of these hold:
- video.hidden is False
- video.status is READY
- the profile has all_categories=True, OR the video is in at least one category assigned to it,
  OR the video is in a playlist assigned to it AND has no category at all
  (a category that is switched off for the profile hides its videos everywhere, playlists included)
Web and iOS both go through these functions.
"""

from __future__ import annotations

import random
import shutil

from sqlalchemy import Select, and_, func, or_, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import (
    Category,
    Playlist,
    PlaylistVideo,
    Profile,
    Video,
    VideoStatus,
    playlist_profiles,
    profile_categories,
    video_categories,
)
from app.services.text import normalize_search

API_PREFIX = "/api/v1"
VIDEO_ORDER = (Video.added_at.desc(), Video.id.desc())


def _assigned_video_ids(profile_id: int) -> Select:
    return (
        select(video_categories.c.video_id)
        .join(profile_categories, profile_categories.c.category_id == video_categories.c.category_id)
        .where(profile_categories.c.profile_id == profile_id)
    )


def _playlist_video_ids(profile_id: int) -> Select:
    return (
        select(PlaylistVideo.video_id)
        .join(playlist_profiles, playlist_profiles.c.playlist_id == PlaylistVideo.playlist_id)
        .where(playlist_profiles.c.profile_id == profile_id)
    )


def _visible_conditions(profile: Profile):
    conds = [Video.hidden.is_(False), Video.status == VideoStatus.READY]
    if not profile.all_categories:
        uncategorized_in_playlist = and_(
            Video.id.in_(_playlist_video_ids(profile.id)),
            Video.id.not_in(select(video_categories.c.video_id)),
        )
        conds.append(or_(Video.id.in_(_assigned_video_ids(profile.id)), uncategorized_in_playlist))
    return conds


def visible_videos(profile: Profile) -> Select:
    return select(Video).where(*_visible_conditions(profile))


def visible_ids(profile: Profile) -> Select:
    """Ids of every video the profile may see (use inside IN (...))."""
    return select(Video.id).where(*_visible_conditions(profile))


def get_visible_video(session: Session, profile: Profile, video_id: int) -> Video | None:
    return session.scalar(visible_videos(profile).where(Video.id == video_id))


def allowed_categories(session: Session, profile: Profile) -> list[Category]:
    if profile.all_categories:
        cats = list(session.scalars(select(Category)))
    else:
        cats = list(profile.categories)
    return sorted(cats, key=lambda c: (c.sort_order, c.name))


def next_video(session: Session, profile: Profile, current: Video, category_id: int | None) -> Video | None:
    """The video after `current` in the same list the profile sees (newest first).

    The list is the given category (if the profile may see it and the video is in it),
    otherwise the video's first visible category. Returns None at the end: no wrap-around,
    so autoplay always stops.
    """
    allowed = {c.id for c in allowed_categories(session, profile)}
    video_cats = [c for c in sorted(current.categories, key=lambda c: (c.sort_order, c.name)) if c.id in allowed]
    if category_id is None or category_id not in {c.id for c in video_cats}:
        category_id = video_cats[0].id if video_cats else None
    stmt = apply_category(visible_videos(profile), category_id)
    after = (Video.added_at < current.added_at) | ((Video.added_at == current.added_at) & (Video.id < current.id))
    return session.scalar(stmt.where(after).order_by(*VIDEO_ORDER).limit(1))


def allowed_playlists(session: Session, profile: Profile) -> list[Playlist]:
    stmt = select(Playlist).order_by(Playlist.sort_order, Playlist.name, Playlist.id)
    if not profile.all_categories:
        stmt = stmt.where(
            Playlist.id.in_(select(playlist_profiles.c.playlist_id).where(playlist_profiles.c.profile_id == profile.id))
        )
    return list(session.scalars(stmt))


def get_allowed_playlist(session: Session, profile: Profile, playlist_id: int) -> Playlist | None:
    return next((p for p in allowed_playlists(session, profile) if p.id == playlist_id), None)


def playlist_videos(session: Session, profile: Profile, playlist: Playlist) -> list[Video]:
    """The playlist's videos the profile may see, in the parents' order."""
    stmt = (
        visible_videos(profile)
        .join(PlaylistVideo, PlaylistVideo.video_id == Video.id)
        .where(PlaylistVideo.playlist_id == playlist.id)
        .order_by(PlaylistVideo.position, PlaylistVideo.video_id)
    )
    return list(session.scalars(stmt))


def next_in_playlist(session: Session, profile: Profile, playlist: Playlist, current: Video) -> Video | None:
    videos = playlist_videos(session, profile, playlist)
    ids = [v.id for v in videos]
    if current.id not in ids:
        return None
    i = ids.index(current.id)
    return videos[i + 1] if i + 1 < len(videos) else None


MIX_MAX = 200


def mix_videos(
    session: Session,
    profile: Profile,
    start: Video | None,
    category_id: int | None,
    seed: int,
    limit: int,
) -> list[Video]:
    """A "Mix" like YouTube's: the start video, then shuffled videos from the same categories,
    then the rest of what the profile may see, shuffled. The same seed gives the same order,
    so a client can rebuild the list from the URL.
    """
    allowed = {c.id for c in allowed_categories(session, profile)}
    ids = list(session.scalars(visible_ids(profile).order_by(Video.id)))
    if not ids:
        return []
    cats_of: dict[int, set[int]] = {i: set() for i in ids}
    for vid, cid in session.execute(
        select(video_categories.c.video_id, video_categories.c.category_id).where(video_categories.c.video_id.in_(ids))
    ):
        if cid in allowed:
            cats_of[vid].add(cid)
    rng = random.Random(seed)
    related: set[int] = set()
    if category_id is not None and category_id in allowed:
        related.add(category_id)
    if start is not None:
        related |= cats_of.get(start.id, set())
        start_id = start.id
    else:
        pool = [i for i in ids if cats_of[i] & related] or ids
        start_id = rng.choice(pool)
    near = [i for i in ids if i != start_id and cats_of[i] & related]
    far = [i for i in ids if i != start_id and not (cats_of[i] & related)]
    rng.shuffle(near)
    rng.shuffle(far)
    order = ([start_id] + near + far)[:limit]
    by_id = {v.id: v for v in session.scalars(select(Video).where(Video.id.in_(order)))}
    return [by_id[i] for i in order if i in by_id]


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

"""Endpoints for the signed-in family member's profile.

Everything is filtered by services/library.py, so a child's profile never sees
videos outside its assigned categories.
"""

import random
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import DbSession, ProfileDep
from app.api.v1.serializers import categories_with_counts, progress_map, video_card, video_detail
from app.models import Profile, Video, WatchProgress
from app.models.base import utcnow
from app.schemas import (
    CategoryWithCount,
    HeartbeatIn,
    MeOut,
    MixOut,
    NextVideoOut,
    OfflineCheckIn,
    OfflineCheckOut,
    OfflineTimeIn,
    PlaylistDetail,
    PlaylistSummary,
    PreferencesPatch,
    ProgressIn,
    ProgressOut,
    ScreenTimeOut,
    VideoDetail,
    VideoPage,
)
from app.services import app_settings, screen_time
from app.services.library import (
    VIDEO_ORDER,
    allowed_categories,
    allowed_playlists,
    apply_category,
    apply_search,
    get_allowed_playlist,
    get_visible_video,
    mix_videos,
    MIX_MAX,
    next_in_playlist,
    next_video,
    paginate,
    playlist_videos,
    thumb_url,
    visible_ids,
    visible_videos,
)
from app.services.security import Principal, create_media_token

router = APIRouter(prefix="/me", tags=["profile"])

Page = Annotated[int, Query(ge=1)]
PageSize = Annotated[int, Query(ge=1, le=100)]
COMPLETED_RATIO = 0.95


def _profile(session: Session, principal: Principal) -> Profile:
    profile = session.get(Profile, principal.profile_id)
    assert profile is not None  # checked by the auth dependency
    return profile


def _visible_or_404(session: Session, profile: Profile, video_id: int) -> Video:
    video = get_visible_video(session, profile, video_id)
    if video is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="video_not_found")
    return video


def me_out(p: Profile) -> MeOut:
    return MeOut(
        id=p.id,
        name=p.name,
        avatar=p.avatar,
        has_pin=p.pin_hash is not None,
        all_categories=p.all_categories,
        autoplay_next=p.autoplay_next,
        allow_offline=p.allow_offline,
    )


def screen_time_out(session: Session, profile: Profile) -> ScreenTimeOut:
    st = screen_time.status(session, profile)
    return ScreenTimeOut(
        limited=st.limited,
        allowed_now=st.allowed_now,
        reason=st.reason,
        day=st.day,
        used_sec=st.used_sec,
        limit_sec=st.limit_sec,
        remaining_sec=st.remaining_sec,
        window_start=st.window_start,
        window_end=st.window_end,
        timezone=app_settings.timezone_name(session),
    )


def ensure_may_watch(session: Session, profile: Profile) -> None:
    """403 screen_time_up / outside_allowed_hours when the daily limit or the allowed window says no."""
    st = screen_time.status(session, profile)
    if not st.allowed_now:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=st.reason)


@router.get("", response_model=MeOut)
def me(principal: ProfileDep, session: DbSession):
    return me_out(_profile(session, principal))


@router.patch("/preferences", response_model=MeOut, summary="Change own preferences (autoplay next video)")
def update_preferences(body: PreferencesPatch, principal: ProfileDep, session: DbSession):
    profile = _profile(session, principal)
    if body.autoplay_next is not None:
        profile.autoplay_next = body.autoplay_next
    session.commit()
    return me_out(profile)


@router.get("/categories", response_model=list[CategoryWithCount])
def my_categories(principal: ProfileDep, session: DbSession):
    profile = _profile(session, principal)
    return categories_with_counts(session, allowed_categories(session, profile), visible_ids(profile))


@router.get("/videos", response_model=VideoPage)
def my_videos(
    principal: ProfileDep,
    session: DbSession,
    category_id: int | None = None,
    q: str | None = None,
    page: Page = 1,
    page_size: PageSize = 24,
):
    profile = _profile(session, principal)
    stmt = apply_search(apply_category(visible_videos(profile), category_id), q).order_by(*VIDEO_ORDER)
    videos, total = paginate(session, stmt, page, page_size)
    token = create_media_token(principal)
    prog = progress_map(session, profile.id, [v.id for v in videos])
    return VideoPage(
        items=[video_card(v, token, prog.get(v.id)) for v in videos], total=total, page=page, page_size=page_size
    )


@router.get("/videos/{video_id}", response_model=VideoDetail)
def my_video(video_id: int, principal: ProfileDep, session: DbSession):
    profile = _profile(session, principal)
    video = _visible_or_404(session, profile, video_id)
    ensure_may_watch(session, profile)
    allowed = {c.id for c in allowed_categories(session, profile)}
    cats = [c for c in video.categories if c.id in allowed]
    prog = session.get(WatchProgress, (profile.id, video.id))
    return video_detail(video, create_media_token(principal), prog, cats)


@router.get(
    "/videos/{video_id}/next",
    response_model=NextVideoOut,
    summary="Video to play after this one (null at the end of the list, no wrap-around)",
)
def my_next_video(
    video_id: int,
    principal: ProfileDep,
    session: DbSession,
    category_id: int | None = None,
    playlist_id: Annotated[int | None, Query(description="Follow this playlist's order instead of a category")] = None,
):
    profile = _profile(session, principal)
    current = _visible_or_404(session, profile, video_id)
    playlist = get_allowed_playlist(session, profile, playlist_id) if playlist_id is not None else None
    if playlist is not None:
        nxt = next_in_playlist(session, profile, playlist, current)
    else:
        nxt = next_video(session, profile, current, category_id)
    if nxt is None:
        return NextVideoOut(next=None)
    prog = session.get(WatchProgress, (profile.id, nxt.id))
    return NextVideoOut(next=video_card(nxt, create_media_token(principal), prog))


@router.get(
    "/mix",
    response_model=MixOut,
    summary="A shuffled mix: the start video, then videos from the same categories, then the rest",
)
def my_mix(
    principal: ProfileDep,
    session: DbSession,
    video_id: Annotated[int | None, Query(description="Start the mix with this video")] = None,
    category_id: Annotated[int | None, Query(description="Prefer this category (and start in it without video_id)")] = None,
    seed: Annotated[int | None, Query(ge=0, le=2**31 - 1, description="Same seed, same order; omit for a new mix")] = None,
    limit: Annotated[int, Query(ge=1, le=MIX_MAX)] = 50,
):
    profile = _profile(session, principal)
    start = _visible_or_404(session, profile, video_id) if video_id is not None else None
    if seed is None:
        seed = random.randrange(2**31)
    videos = mix_videos(session, profile, start, category_id, seed, limit)
    token = create_media_token(principal)
    prog = progress_map(session, profile.id, [v.id for v in videos])
    return MixOut(seed=seed, items=[video_card(v, token, prog.get(v.id)) for v in videos])


def _progress_list(principal: Principal, session: Session, only_unfinished: bool, page: int, page_size: int) -> VideoPage:
    profile = _profile(session, principal)
    stmt = (
        select(Video, WatchProgress)
        .join(WatchProgress, WatchProgress.video_id == Video.id)
        .where(WatchProgress.profile_id == profile.id, Video.id.in_(visible_ids(profile)))
        .order_by(WatchProgress.updated_at.desc())
    )
    if only_unfinished:
        stmt = stmt.where(WatchProgress.completed.is_(False), WatchProgress.position_sec > 0)
    rows = session.execute(stmt.limit(page_size).offset((page - 1) * page_size)).all()
    total = session.scalar(select(func.count()).select_from(stmt.with_only_columns(Video.id).order_by(None).subquery()))
    token = create_media_token(principal)
    return VideoPage(items=[video_card(v, token, p) for v, p in rows], total=total or 0, page=page, page_size=page_size)


@router.get("/continue", response_model=VideoPage, summary="Videos started but not finished")
def continue_watching(principal: ProfileDep, session: DbSession, page: Page = 1, page_size: PageSize = 20):
    return _progress_list(principal, session, True, page, page_size)


@router.get("/history", response_model=VideoPage)
def history(principal: ProfileDep, session: DbSession, page: Page = 1, page_size: PageSize = 24):
    return _progress_list(principal, session, False, page, page_size)


@router.put("/progress/{video_id}", response_model=ProgressOut)
def save_progress(video_id: int, body: ProgressIn, principal: ProfileDep, session: DbSession):
    profile = _profile(session, principal)
    video = _visible_or_404(session, profile, video_id)
    position = body.position_sec
    if video.duration_sec:
        position = min(position, video.duration_sec)
    completed = body.completed or bool(video.duration_sec and position >= video.duration_sec * COMPLETED_RATIO)
    row = session.get(WatchProgress, (profile.id, video_id))
    if row is None:
        row = WatchProgress(profile_id=profile.id, video_id=video_id)
        session.add(row)
    row.position_sec = position
    row.completed = completed
    row.updated_at = utcnow()
    session.commit()
    return ProgressOut(video_id=video_id, position_sec=row.position_sec, completed=row.completed, updated_at=row.updated_at)


# ------------------------------------------------------------------ playlists


def _playlist_summary(session: Session, profile: Profile, playlist, token: str) -> tuple[PlaylistSummary, list[Video]]:
    videos = playlist_videos(session, profile, playlist)
    summary = PlaylistSummary(
        id=playlist.id,
        name=playlist.name,
        description=playlist.description,
        video_count=len(videos),
        thumb_url=thumb_url(videos[0].id, token) if videos else None,
    )
    return summary, videos


@router.get("/playlists", response_model=list[PlaylistSummary], summary="Playlists this profile may watch")
def my_playlists(principal: ProfileDep, session: DbSession):
    profile = _profile(session, principal)
    token = create_media_token(principal)
    return [_playlist_summary(session, profile, p, token)[0] for p in allowed_playlists(session, profile)]


@router.get("/playlists/{playlist_id}", response_model=PlaylistDetail)
def my_playlist(playlist_id: int, principal: ProfileDep, session: DbSession):
    profile = _profile(session, principal)
    playlist = get_allowed_playlist(session, profile, playlist_id)
    if playlist is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="playlist_not_found")
    token = create_media_token(principal)
    summary, videos = _playlist_summary(session, profile, playlist, token)
    prog = progress_map(session, profile.id, [v.id for v in videos])
    return PlaylistDetail(**summary.model_dump(), items=[video_card(v, token, prog.get(v.id)) for v in videos])


# ---------------------------------------------------------------- screen time


@router.get("/screen-time", response_model=ScreenTimeOut, summary="Today's watch time and whether watching is allowed now")
def my_screen_time(principal: ProfileDep, session: DbSession):
    return screen_time_out(session, _profile(session, principal))


@router.post("/screen-time/heartbeat", response_model=ScreenTimeOut, summary="Count seconds played (send about every 15 s)")
def heartbeat(body: HeartbeatIn, principal: ProfileDep, session: DbSession):
    profile = _profile(session, principal)
    screen_time.add_watched(session, profile, body.seconds)
    session.commit()
    return screen_time_out(session, profile)


@router.post("/screen-time/offline", response_model=ScreenTimeOut, summary="Report time watched offline on the phone")
def offline_time(body: OfflineTimeIn, principal: ProfileDep, session: DbSession):
    profile = _profile(session, principal)
    for entry in body.entries:
        screen_time.add_offline(session, profile, entry.day, entry.seconds)
    session.commit()
    return screen_time_out(session, profile)


# -------------------------------------------------------------------- offline


@router.post("/offline/check", response_model=OfflineCheckOut, summary="Which downloaded videos the phone may keep")
def offline_check(body: OfflineCheckIn, principal: ProfileDep, session: DbSession):
    profile = _profile(session, principal)
    wanted = sorted(set(body.video_ids))
    allowed: list[int] = []
    if profile.allow_offline and wanted:
        allowed = sorted(session.scalars(visible_ids(profile).where(Video.id.in_(wanted))))
    return OfflineCheckOut(
        allow_offline=profile.allow_offline,
        allowed=allowed,
        revoked=[i for i in wanted if i not in set(allowed)],
    )

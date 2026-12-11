"""Endpoints for the signed-in family member's profile.

Everything is filtered by services/library.py, so a child's profile never sees
videos outside its assigned categories.
"""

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
    MeOut,
    NextVideoOut,
    PreferencesPatch,
    ProgressIn,
    ProgressOut,
    VideoDetail,
    VideoPage,
)
from app.services.library import (
    VIDEO_ORDER,
    allowed_categories,
    apply_category,
    apply_search,
    get_visible_video,
    next_video,
    paginate,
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
    )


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
    allowed = {c.id for c in allowed_categories(session, profile)}
    cats = [c for c in video.categories if c.id in allowed]
    prog = session.get(WatchProgress, (profile.id, video.id))
    return video_detail(video, create_media_token(principal), prog, cats)


@router.get(
    "/videos/{video_id}/next",
    response_model=NextVideoOut,
    summary="Video to play after this one (null at the end of the list, no wrap-around)",
)
def my_next_video(video_id: int, principal: ProfileDep, session: DbSession, category_id: int | None = None):
    profile = _profile(session, principal)
    current = _visible_or_404(session, profile, video_id)
    nxt = next_video(session, profile, current, category_id)
    if nxt is None:
        return NextVideoOut(next=None)
    prog = session.get(WatchProgress, (profile.id, nxt.id))
    return NextVideoOut(next=video_card(nxt, create_media_token(principal), prog))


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

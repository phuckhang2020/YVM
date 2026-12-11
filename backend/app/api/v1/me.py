"""Endpoints for a child's profile. Everything is filtered by services/library.py."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, select

from app.api.deps import DbSession, ProfileDep
from app.api.v1.auth import profile_public
from app.api.v1.serializers import categories_with_counts, progress_map, video_card, video_detail
from app.models import Profile, Video, WatchProgress
from app.models.base import utcnow
from app.schemas import CategoryWithCount, ProfilePublic, ProgressIn, ProgressOut, VideoDetail, VideoPage
from app.services.library import (
    apply_category,
    apply_search,
    get_visible_video,
    paginate,
    visible_ids,
    visible_videos,
)
from app.services.security import create_media_token

router = APIRouter(prefix="/me", tags=["kid"])

Page = Annotated[int, Query(ge=1)]
PageSize = Annotated[int, Query(ge=1, le=100)]
COMPLETED_RATIO = 0.95


@router.get("", response_model=ProfilePublic)
def me(principal: ProfileDep, session: DbSession):
    return profile_public(session.get(Profile, principal.profile_id))


@router.get("/categories", response_model=list[CategoryWithCount])
def my_categories(principal: ProfileDep, session: DbSession):
    profile = session.get(Profile, principal.profile_id)
    return categories_with_counts(session, list(profile.categories), visible_ids(profile.id))


@router.get("/videos", response_model=VideoPage)
def my_videos(
    principal: ProfileDep,
    session: DbSession,
    category_id: int | None = None,
    q: str | None = None,
    page: Page = 1,
    page_size: PageSize = 24,
):
    pid = principal.profile_id
    stmt = apply_search(apply_category(visible_videos(pid), category_id), q).order_by(
        Video.added_at.desc(), Video.id.desc()
    )
    videos, total = paginate(session, stmt, page, page_size)
    token = create_media_token(principal)
    prog = progress_map(session, pid, [v.id for v in videos])
    return VideoPage(
        items=[video_card(v, token, prog.get(v.id)) for v in videos], total=total, page=page, page_size=page_size
    )


@router.get("/videos/{video_id}", response_model=VideoDetail)
def my_video(video_id: int, principal: ProfileDep, session: DbSession):
    video = get_visible_video(session, principal.profile_id, video_id)
    if video is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="video_not_found")
    allowed = {c.id for c in session.get(Profile, principal.profile_id).categories}
    cats = [c for c in video.categories if c.id in allowed]
    prog = session.get(WatchProgress, (principal.profile_id, video.id))
    return video_detail(video, create_media_token(principal), prog, cats)


def _progress_list(principal, session, only_unfinished: bool, page: int, page_size: int) -> VideoPage:
    pid = principal.profile_id
    stmt = (
        select(Video, WatchProgress)
        .join(WatchProgress, WatchProgress.video_id == Video.id)
        .where(WatchProgress.profile_id == pid, Video.id.in_(visible_ids(pid)))
        .order_by(WatchProgress.updated_at.desc())
    )
    if only_unfinished:
        stmt = stmt.where(WatchProgress.completed.is_(False), WatchProgress.position_sec > 0)
    rows = session.execute(stmt.limit(page_size).offset((page - 1) * page_size)).all()
    total = session.scalar(select(func.count()).select_from(stmt.with_only_columns(Video.id).order_by(None).subquery()))
    token = create_media_token(principal)
    return VideoPage(items=[video_card(v, token, p) for v, p in rows], total=total, page=page, page_size=page_size)


@router.get("/continue", response_model=VideoPage, summary="Videos started but not finished")
def continue_watching(principal: ProfileDep, session: DbSession, page: Page = 1, page_size: PageSize = 20):
    return _progress_list(principal, session, True, page, page_size)


@router.get("/history", response_model=VideoPage)
def history(principal: ProfileDep, session: DbSession, page: Page = 1, page_size: PageSize = 24):
    return _progress_list(principal, session, False, page, page_size)


@router.put("/progress/{video_id}", response_model=ProgressOut)
def save_progress(video_id: int, body: ProgressIn, principal: ProfileDep, session: DbSession):
    video = get_visible_video(session, principal.profile_id, video_id)
    if video is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="video_not_found")
    position = body.position_sec
    if video.duration_sec:
        position = min(position, video.duration_sec)
    completed = body.completed or bool(video.duration_sec and position >= video.duration_sec * COMPLETED_RATIO)
    row = session.get(WatchProgress, (principal.profile_id, video_id))
    if row is None:
        row = WatchProgress(profile_id=principal.profile_id, video_id=video_id)
        session.add(row)
    row.position_sec = position
    row.completed = completed
    row.updated_at = utcnow()
    session.commit()
    return ProgressOut(video_id=video_id, position_sec=row.position_sec, completed=row.completed, updated_at=row.updated_at)


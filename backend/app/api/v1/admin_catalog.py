"""Admin: videos in the library and categories."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.deps import AdminDep, DbSession
from app.api.v1.admin_downloads import check_category_ids
from app.api.v1.serializers import admin_video, categories_with_counts
from app.models import Category, Video
from app.schemas import AdminVideo, AdminVideoPage, CategoryIn, CategoryPatch, CategoryWithCount, VideoPatch
from app.services.library import apply_category, apply_search, delete_video_files, paginate
from app.services.security import create_media_token
from app.services.text import normalize_search

router = APIRouter(prefix="/admin", tags=["admin: library"])


# ------------------------------------------------------------------- videos


def _video(session, video_id: int) -> Video:
    video = session.get(Video, video_id)
    if video is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="video_not_found")
    return video


@router.get("/videos", response_model=AdminVideoPage)
def list_videos(
    principal: AdminDep,
    session: DbSession,
    q: str | None = None,
    category_id: int | None = None,
    hidden: bool | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 50,
):
    stmt = apply_search(apply_category(select(Video), category_id), q)
    if hidden is not None:
        stmt = stmt.where(Video.hidden.is_(hidden))
    videos, total = paginate(session, stmt.order_by(Video.added_at.desc(), Video.id.desc()), page, page_size)
    token = create_media_token(principal)
    return AdminVideoPage(items=[admin_video(v, token) for v in videos], total=total, page=page, page_size=page_size)


@router.get("/videos/{video_id}", response_model=AdminVideo)
def get_video(video_id: int, principal: AdminDep, session: DbSession):
    return admin_video(_video(session, video_id), create_media_token(principal))


@router.patch("/videos/{video_id}", response_model=AdminVideo)
def update_video(video_id: int, body: VideoPatch, principal: AdminDep, session: DbSession):
    video = _video(session, video_id)
    if body.title is not None:
        video.title = body.title
        video.search_text = normalize_search(video.title, video.channel_name)
    if body.hidden is not None:
        video.hidden = body.hidden
    if body.category_ids is not None:
        ids = check_category_ids(session, body.category_ids)
        video.categories = list(session.scalars(select(Category).where(Category.id.in_(ids))))
    session.commit()
    return admin_video(video, create_media_token(principal))


@router.delete("/videos/{video_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_video(video_id: int, _: AdminDep, session: DbSession):
    video = _video(session, video_id)
    delete_video_files(video)
    session.delete(video)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --------------------------------------------------------------- categories


def _slugify(name: str) -> str:
    return "-".join("".join(ch if ch.isalnum() else " " for ch in normalize_search(name)).split())[:100] or "danh-muc"


def _category(session, category_id: int) -> Category:
    cat = session.get(Category, category_id)
    if cat is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="category_not_found")
    return cat


def _commit_unique(session) -> None:
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, detail="slug_already_exists") from None


@router.get("/categories", response_model=list[CategoryWithCount])
def list_categories(_: AdminDep, session: DbSession):
    return categories_with_counts(session, list(session.scalars(select(Category))))


@router.post("/categories", response_model=CategoryWithCount, status_code=status.HTTP_201_CREATED)
def create_category(body: CategoryIn, _: AdminDep, session: DbSession):
    cat = Category(
        name=body.name, slug=body.slug or _slugify(body.name), icon=body.icon, color=body.color, sort_order=body.sort_order
    )
    session.add(cat)
    _commit_unique(session)
    return categories_with_counts(session, [cat])[0]


@router.patch("/categories/{category_id}", response_model=CategoryWithCount)
def update_category(category_id: int, body: CategoryPatch, _: AdminDep, session: DbSession):
    cat = _category(session, category_id)
    for field, value in body.model_dump(exclude_unset=True).items():
        if value is not None or field in {"icon", "color"}:
            setattr(cat, field, value)
    _commit_unique(session)
    return categories_with_counts(session, [cat])[0]


@router.delete("/categories/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(category_id: int, _: AdminDep, session: DbSession):
    session.delete(_category(session, category_id))
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)

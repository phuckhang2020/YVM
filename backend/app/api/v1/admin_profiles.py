from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import select

from app.api.deps import AdminDep, DbSession
from app.api.v1.admin_downloads import check_category_ids
from app.api.v1.serializers import admin_profile
from app.models import Category, Profile
from app.schemas import AdminProfile, BonusIn, ProfileIn, ProfilePatch
from app.services import screen_time
from app.services.security import hash_secret

router = APIRouter(prefix="/admin/profiles", tags=["admin: profiles"])


def _profile(session, profile_id: int) -> Profile:
    p = session.get(Profile, profile_id)
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="profile_not_found")
    return p


def _categories(session, ids: list[int]) -> list[Category]:
    ids = check_category_ids(session, ids)
    return list(session.scalars(select(Category).where(Category.id.in_(ids)))) if ids else []


def _check_window(p: Profile) -> None:
    if bool(p.allowed_start) != bool(p.allowed_end):
        raise HTTPException(422, detail={"code": "window_needs_start_and_end"})


@router.get("", response_model=list[AdminProfile])
def list_profiles(_: AdminDep, session: DbSession):
    return [admin_profile(p, session) for p in session.scalars(select(Profile).order_by(Profile.created_at, Profile.id))]


@router.post("", response_model=AdminProfile, status_code=status.HTTP_201_CREATED)
def create_profile(body: ProfileIn, _: AdminDep, session: DbSession):
    p = Profile(
        name=body.name,
        avatar=body.avatar,
        pin_hash=hash_secret(body.pin) if body.pin else None,
        pin_length=len(body.pin) if body.pin else None,
        all_categories=body.all_categories,
        autoplay_next=body.autoplay_next,
        categories=_categories(session, body.category_ids),
        limit_weekday_min=body.limit_weekday_min,
        limit_weekend_min=body.limit_weekend_min,
        allowed_start=body.allowed_start,
        allowed_end=body.allowed_end,
        allow_offline=body.allow_offline,
    )
    _check_window(p)
    session.add(p)
    session.commit()
    return admin_profile(p, session)


@router.patch("/{profile_id}", response_model=AdminProfile)
def update_profile(profile_id: int, body: ProfilePatch, _: AdminDep, session: DbSession):
    p = _profile(session, profile_id)
    if body.name is not None:
        p.name = body.name
    if "avatar" in body.model_fields_set:
        p.avatar = body.avatar
    if body.clear_pin:
        p.pin_hash = None
        p.pin_length = None
    elif body.pin is not None:
        p.pin_hash = hash_secret(body.pin)
        p.pin_length = len(body.pin)
    if body.all_categories is not None:
        p.all_categories = body.all_categories
    if body.autoplay_next is not None:
        p.autoplay_next = body.autoplay_next
    if body.category_ids is not None:
        p.categories = _categories(session, body.category_ids)
    for field in ("limit_weekday_min", "limit_weekend_min", "allowed_start", "allowed_end"):
        if field in body.model_fields_set:
            setattr(p, field, getattr(body, field))
    if body.allow_offline is not None:
        p.allow_offline = body.allow_offline
    _check_window(p)
    session.commit()
    return admin_profile(p, session)


@router.post("/{profile_id}/bonus", response_model=AdminProfile, summary="Add (or take back) minutes for today")
def add_bonus(profile_id: int, body: BonusIn, _: AdminDep, session: DbSession):
    p = _profile(session, profile_id)
    screen_time.add_bonus(session, p, body.minutes)
    session.commit()
    return admin_profile(p, session)


@router.delete("/{profile_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_profile(profile_id: int, _: AdminDep, session: DbSession):
    session.delete(_profile(session, profile_id))
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)

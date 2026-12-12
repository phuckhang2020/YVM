from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.api.deps import DbSession
from app.models import Profile
from app.models.settings import ADMIN_PASSWORD_HASH, ADMIN_PASSWORD_LENGTH
from app.schemas import AdminLogin, ProfileLogin, ProfilePublic, TokenResponse
from app.services.app_settings import get_value, set_value
from app.services.security import (
    create_admin_token,
    create_profile_token,
    login_throttle,
    password_version,
    verify_secret,
)

router = APIRouter(tags=["auth"])


def profile_public(p: Profile) -> ProfilePublic:
    has_pin = p.pin_hash is not None
    return ProfilePublic(
        id=p.id, name=p.name, avatar=p.avatar, has_pin=has_pin, pin_length=p.pin_length if has_pin else None
    )


@router.get("/profiles", response_model=list[ProfilePublic], summary="Profiles to pick from (no login needed)")
def list_profiles(session: DbSession):
    return [profile_public(p) for p in session.scalars(select(Profile).order_by(Profile.created_at, Profile.id))]


def _throttled(key: str) -> None:
    if login_throttle.is_blocked(key):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, detail="too_many_attempts")


@router.post("/auth/profile/{profile_id}", response_model=TokenResponse)
def login_profile(profile_id: int, body: ProfileLogin, session: DbSession):
    key = f"profile:{profile_id}"
    _throttled(key)
    profile = session.get(Profile, profile_id)
    if profile is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="profile_not_found")
    if profile.pin_hash is not None and not (body.pin and verify_secret(profile.pin_hash, body.pin)):
        login_throttle.record_failure(key)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="invalid_pin")
    login_throttle.reset(key)
    if profile.pin_hash is not None and profile.pin_length is None and body.pin:
        profile.pin_length = len(body.pin)  # older PIN: remember its length now
        session.commit()
    token, ttl = create_profile_token(profile.id)
    return TokenResponse(access_token=token, expires_in=ttl, role="profile", profile=profile_public(profile))


@router.post("/auth/admin", response_model=TokenResponse)
def login_admin(body: AdminLogin, session: DbSession):
    _throttled("admin")
    stored = get_value(session, ADMIN_PASSWORD_HASH)
    if not stored:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="admin_password_not_set")
    if not verify_secret(stored, body.password):
        login_throttle.record_failure("admin")
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="invalid_password")
    login_throttle.reset("admin")
    if get_value(session, ADMIN_PASSWORD_LENGTH) != str(len(body.password)):
        set_value(session, ADMIN_PASSWORD_LENGTH, str(len(body.password)))
        session.commit()
    token, ttl = create_admin_token(password_version(stored))
    return TokenResponse(access_token=token, expires_in=ttl, role="admin")

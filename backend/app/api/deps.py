from typing import Annotated

from fastapi import Depends, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import Profile
from app.models.settings import ADMIN_PASSWORD_HASH
from app.services.app_settings import get_value
from app.services.security import Principal, decode_token, password_version

DbSession = Annotated[Session, Depends(get_session)]

_bearer = HTTPBearer(auto_error=False)


def _unauthorized(detail: str = "not_authenticated") -> HTTPException:
    return HTTPException(status.HTTP_401_UNAUTHORIZED, detail=detail, headers={"WWW-Authenticate": "Bearer"})


def _check_principal(session: Session, principal: Principal | None) -> Principal:
    if principal is None:
        raise _unauthorized("invalid_token")
    if principal.is_admin:
        stored = get_value(session, ADMIN_PASSWORD_HASH)
        if not stored or principal.pwv != password_version(stored):
            raise _unauthorized("token_revoked")
    elif session.get(Profile, principal.profile_id) is None:
        raise _unauthorized("profile_not_found")
    return principal


def get_principal(
    session: DbSession,
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Principal:
    if creds is None:
        raise _unauthorized()
    return _check_principal(session, decode_token(creds.credentials, "access"))


def require_admin(principal: Annotated[Principal, Depends(get_principal)]) -> Principal:
    if not principal.is_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="admin_only")
    return principal


def require_profile(principal: Annotated[Principal, Depends(get_principal)]) -> Principal:
    if principal.is_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="profile_only")
    return principal


def media_principal(session: DbSession, t: Annotated[str, Query(description="Media token")]) -> Principal:
    return _check_principal(session, decode_token(t, "media"))


AdminDep = Annotated[Principal, Depends(require_admin)]
ProfileDep = Annotated[Principal, Depends(require_profile)]
MediaDep = Annotated[Principal, Depends(media_principal)]

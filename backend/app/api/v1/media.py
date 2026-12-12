"""Video and thumbnail files. Authenticated by the short-lived media token (?t=).

FileResponse answers HTTP Range requests with 206, so <video> and AVPlayer can seek.
"""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from fastapi.responses import FileResponse

from app.api.deps import DbSession, MediaDep
from app.models import Profile, Video
from app.services.library import get_visible_video, thumb_file, video_file
from app.services import screen_time
from app.services.security import Principal

router = APIRouter(prefix="/media", tags=["media"])


def _video_for(session, principal: Principal, video_id: int) -> Video:
    if principal.is_admin:
        video = session.get(Video, video_id)
    else:
        video = get_visible_video(session, session.get(Profile, principal.profile_id), video_id)
    if video is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="video_not_found")
    return video


@router.get("/{video_id}/video", response_class=FileResponse)
def stream_video(
    video_id: int,
    principal: MediaDep,
    session: DbSession,
    download: Annotated[bool, Query(description="Saving to the phone (needs allow_offline); not counted as watching")] = False,
):
    video = _video_for(session, principal, video_id)
    if not principal.is_admin:
        profile = session.get(Profile, principal.profile_id)
        if download and not profile.allow_offline:
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="offline_not_allowed")
        st = screen_time.status(session, profile)
        if not download and not st.allowed_now:
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail=st.reason)
    path = video_file(video)
    if not path.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="file_missing")
    return FileResponse(path, media_type="video/mp4", headers={"Cache-Control": "private, max-age=3600"})


@router.get("/{video_id}/thumb", response_class=FileResponse)
def thumbnail(video_id: int, principal: MediaDep, session: DbSession):
    path = thumb_file(_video_for(session, principal, video_id))
    if not path.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="file_missing")
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=86400"})

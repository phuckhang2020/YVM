from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import select

from app.api.deps import AdminDep, DbSession
from app.models import Playlist, PlaylistVideo, Profile, Video, playlist_profiles
from app.schemas import AdminPlaylist, PlaylistIn, PlaylistPatch
from app.services.library import thumb_url
from app.services.security import Principal, create_media_token

router = APIRouter(prefix="/admin/playlists", tags=["admin: playlists"])


def _playlist(session, playlist_id: int) -> Playlist:
    p = session.get(Playlist, playlist_id)
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="playlist_not_found")
    return p


def _profile_ids(session, playlist_id: int) -> list[int]:
    return sorted(session.scalars(select(playlist_profiles.c.profile_id).where(playlist_profiles.c.playlist_id == playlist_id)))


def _out(session, p: Playlist, principal: Principal) -> AdminPlaylist:
    ids = [e.video_id for e in p.entries]
    return AdminPlaylist(
        id=p.id,
        name=p.name,
        description=p.description,
        sort_order=p.sort_order,
        video_ids=ids,
        profile_ids=_profile_ids(session, p.id),
        thumb_url=thumb_url(ids[0], create_media_token(principal)) if ids else None,
        created_at=p.created_at,
    )


def _set_videos(session, p: Playlist, video_ids: list[int]) -> None:
    ordered = list(dict.fromkeys(video_ids))  # keep first occurrence, keep order
    if ordered:
        found = set(session.scalars(select(Video.id).where(Video.id.in_(ordered))))
        missing = [i for i in ordered if i not in found]
        if missing:
            raise HTTPException(422, detail={"code": "unknown_videos", "ids": missing})
    p.entries = [PlaylistVideo(video_id=vid, position=i) for i, vid in enumerate(ordered)]


def _set_profiles(session, p: Playlist, profile_ids: list[int]) -> None:
    ids = sorted(set(profile_ids))
    if ids:
        found = set(session.scalars(select(Profile.id).where(Profile.id.in_(ids))))
        missing = [i for i in ids if i not in found]
        if missing:
            raise HTTPException(422, detail={"code": "unknown_profiles", "ids": missing})
    session.execute(playlist_profiles.delete().where(playlist_profiles.c.playlist_id == p.id))
    if ids:
        session.execute(playlist_profiles.insert(), [{"playlist_id": p.id, "profile_id": i} for i in ids])


@router.get("", response_model=list[AdminPlaylist])
def list_playlists(principal: AdminDep, session: DbSession):
    stmt = select(Playlist).order_by(Playlist.sort_order, Playlist.name, Playlist.id)
    return [_out(session, p, principal) for p in session.scalars(stmt)]


@router.post("", response_model=AdminPlaylist, status_code=status.HTTP_201_CREATED)
def create_playlist(body: PlaylistIn, principal: AdminDep, session: DbSession):
    p = Playlist(name=body.name, description=body.description, sort_order=body.sort_order)
    session.add(p)
    session.flush()
    _set_videos(session, p, body.video_ids)
    _set_profiles(session, p, body.profile_ids)
    session.commit()
    return _out(session, p, principal)


@router.patch("/{playlist_id}", response_model=AdminPlaylist)
def update_playlist(playlist_id: int, body: PlaylistPatch, principal: AdminDep, session: DbSession):
    p = _playlist(session, playlist_id)
    if body.name is not None:
        p.name = body.name
    if "description" in body.model_fields_set:
        p.description = body.description
    if body.sort_order is not None:
        p.sort_order = body.sort_order
    if body.video_ids is not None:
        p.entries.clear()
        session.flush()
        _set_videos(session, p, body.video_ids)
    if body.profile_ids is not None:
        _set_profiles(session, p, body.profile_ids)
    session.commit()
    session.refresh(p)
    return _out(session, p, principal)


@router.delete("/{playlist_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_playlist(playlist_id: int, _: AdminDep, session: DbSession):
    session.delete(_playlist(session, playlist_id))
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)

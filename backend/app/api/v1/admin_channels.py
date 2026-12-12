import logging
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import func, select

from app.api.deps import AdminDep, DbSession
from app.api.v1.admin_downloads import check_category_ids
from app.models import Channel, ChannelItem, ItemStatus
from app.models.base import utcnow
from app.schemas import ChannelIn, ChannelItemOut, ChannelOut, ChannelPatch, ItemsDecision, JobOut
from app.services import channels as channel_service
from app.services.downloader import DownloadError

log = logging.getLogger("yvm.api")

router = APIRouter(prefix="/admin", tags=["admin: channels"])


def _pending_counts(session) -> dict[int, int]:
    rows = session.execute(
        select(ChannelItem.channel_id, func.count())
        .where(ChannelItem.status == ItemStatus.PENDING)
        .group_by(ChannelItem.channel_id)
    ).all()
    return dict(rows)


def _out(ch: Channel, pending: int) -> ChannelOut:
    return ChannelOut(
        id=ch.id,
        youtube_channel_id=ch.youtube_channel_id,
        name=ch.name,
        url=ch.url,
        category_ids=ch.category_ids or [],
        quality=ch.quality,
        check_every_hours=ch.check_every_hours,
        enabled=ch.enabled,
        last_checked_at=ch.last_checked_at,
        last_error=ch.last_error,
        pending_count=pending,
        created_at=ch.created_at,
    )


def _channel(session, channel_id: int) -> Channel:
    ch = session.get(Channel, channel_id)
    if ch is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="channel_not_found")
    return ch


def _item_out(item: ChannelItem) -> ChannelItemOut:
    return ChannelItemOut(
        id=item.id,
        channel_id=item.channel_id,
        channel_name=item.channel.name,
        youtube_id=item.youtube_id,
        title=item.title,
        duration_sec=item.duration_sec,
        upload_date=item.upload_date,
        thumbnail_url=item.thumbnail_url,
        status=item.status,
        job_id=item.job_id,
        found_at=item.found_at,
    )


@router.get("/channels", response_model=list[ChannelOut])
def list_channels(_: AdminDep, session: DbSession):
    counts = _pending_counts(session)
    return [_out(ch, counts.get(ch.id, 0)) for ch in session.scalars(select(Channel).order_by(Channel.name, Channel.id))]


@router.post("/channels", response_model=ChannelOut, status_code=status.HTTP_201_CREATED,
             summary="Follow a channel; its latest 10 videos go to the inbox for approval")
def follow_channel(body: ChannelIn, _: AdminDep, session: DbSession):
    category_ids = check_category_ids(session, body.category_ids)
    try:
        feed = channel_service.fetch(body.url, channel_service.FIRST_FOLLOW_ITEMS)
    except DownloadError as exc:
        log.warning("Follow failed for %s: %s", body.url, exc)
        raise HTTPException(422, detail={"code": "channel_failed", "message": str(exc)}) from None
    if session.scalar(select(Channel).where(Channel.youtube_channel_id == feed.channel_id)) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="channel_exists")
    ch = Channel(
        youtube_channel_id=feed.channel_id,
        name=feed.name[:300],
        url=feed.url,
        category_ids=category_ids,
        quality=body.quality,
        check_every_hours=body.check_every_hours,
        last_checked_at=utcnow(),
    )
    session.add(ch)
    session.flush()
    added = channel_service.add_items(session, ch, feed, channel_service.FIRST_FOLLOW_ITEMS)
    session.commit()
    return _out(ch, added)


@router.patch("/channels/{channel_id}", response_model=ChannelOut)
def update_channel(channel_id: int, body: ChannelPatch, _: AdminDep, session: DbSession):
    ch = _channel(session, channel_id)
    if body.category_ids is not None:
        ch.category_ids = check_category_ids(session, body.category_ids)
    if "quality" in body.model_fields_set:
        ch.quality = body.quality
    if body.check_every_hours is not None:
        ch.check_every_hours = body.check_every_hours
    if body.enabled is not None:
        ch.enabled = body.enabled
    session.commit()
    return _out(ch, _pending_counts(session).get(ch.id, 0))


@router.post("/channels/{channel_id}/check", response_model=ChannelOut, summary="Look for new videos now")
def check_channel(channel_id: int, _: AdminDep, session: DbSession):
    ch = _channel(session, channel_id)
    channel_service.check(session, ch)
    return _out(ch, _pending_counts(session).get(ch.id, 0))


@router.delete("/channels/{channel_id}", status_code=status.HTTP_204_NO_CONTENT,
               summary="Unfollow (videos already downloaded stay in the library)")
def unfollow_channel(channel_id: int, _: AdminDep, session: DbSession):
    session.delete(_channel(session, channel_id))
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/channel-items", response_model=list[ChannelItemOut])
def list_channel_items(
    _: AdminDep,
    session: DbSession,
    status_filter: Annotated[ItemStatus, Query(alias="status")] = ItemStatus.PENDING,
    channel_id: int | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
):
    stmt = (
        select(ChannelItem)
        .where(ChannelItem.status == status_filter)
        .order_by(ChannelItem.found_at.desc(), ChannelItem.id.desc())
        .limit(limit)
    )
    if channel_id is not None:
        stmt = stmt.where(ChannelItem.channel_id == channel_id)
    return [_item_out(i) for i in session.scalars(stmt)]


def _pending_items(session, ids: list[int]) -> list[ChannelItem]:
    items = list(session.scalars(select(ChannelItem).where(ChannelItem.id.in_(ids))))
    if len(items) != len(set(ids)):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="item_not_found")
    return [i for i in items if i.status == ItemStatus.PENDING]


@router.post("/channel-items/approve", response_model=list[JobOut], summary="Approve: queue the downloads")
def approve_items(body: ItemsDecision, _: AdminDep, session: DbSession):
    cats = check_category_ids(session, body.category_ids) if body.category_ids is not None else None
    jobs = [channel_service.approve(session, item, cats) for item in _pending_items(session, body.ids)]
    session.commit()
    return jobs


@router.post("/channel-items/reject", status_code=status.HTTP_204_NO_CONTENT, summary="Reject: never shown again")
def reject_items(body: ItemsDecision, _: AdminDep, session: DbSession):
    for item in _pending_items(session, body.ids):
        channel_service.reject(item)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)

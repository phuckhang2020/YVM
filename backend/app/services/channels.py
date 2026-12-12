"""Followed channels: find new videos and keep them waiting for a parent's approval.

Nothing is downloaded until a parent approves an item; approving creates a normal download job
with the channel's default categories and quality.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Channel, ChannelItem, DownloadJob, ItemStatus, JobStatus, Video
from app.models.base import utcnow
from app.services import downloader

log = logging.getLogger("yvm.channels")

FIRST_FOLLOW_ITEMS = 10
CHECK_ITEMS = 15


def fetch(url: str, limit: int) -> downloader.ChannelFeed:
    return downloader.channel_feed(url, limit=limit, cookies_file=get_settings().data_dir / "cookies.txt")


def add_items(session: Session, channel: Channel, feed: downloader.ChannelFeed, limit: int) -> int:
    """Store entries we have not seen yet as pending. Videos already in the library are skipped."""
    known = set(session.scalars(select(ChannelItem.youtube_id).where(ChannelItem.channel_id == channel.id)))
    ids = [e.youtube_id for e in feed.entries]
    in_library = set(session.scalars(select(Video.youtube_id).where(Video.youtube_id.in_(ids)))) if ids else set()
    added = 0
    for entry in feed.entries[:limit]:
        if entry.youtube_id in known or entry.youtube_id in in_library:
            continue
        session.add(
            ChannelItem(
                channel_id=channel.id,
                youtube_id=entry.youtube_id,
                title=entry.title[:500],
                duration_sec=entry.duration_sec,
                upload_date=entry.upload_date,
                thumbnail_url=entry.thumbnail_url,
            )
        )
        known.add(entry.youtube_id)
        added += 1
    return added


def check(session: Session, channel: Channel) -> int:
    """Look for new videos now. Returns how many were added to the inbox; errors are kept on the channel."""
    channel.last_checked_at = utcnow()
    try:
        feed = fetch(channel.url, CHECK_ITEMS)
    except downloader.DownloadError as exc:
        channel.last_error = str(exc)[:2000]
        session.commit()
        log.warning("Channel %s check failed: %s", channel.name, exc)
        return 0
    channel.last_error = None
    if feed.name and feed.name != channel.name:
        channel.name = feed.name[:300]
    added = add_items(session, channel, feed, CHECK_ITEMS)
    session.commit()
    if added:
        log.info("Channel %s: %s new video(s) waiting for approval", channel.name, added)
    return added


def due_channels(session: Session, now: datetime | None = None) -> list[Channel]:
    now = now or utcnow()
    result = []
    for ch in session.scalars(select(Channel).where(Channel.enabled.is_(True))):
        if ch.last_checked_at is None or now - ch.last_checked_at >= timedelta(hours=max(1, ch.check_every_hours)):
            result.append(ch)
    return result


def check_due(session: Session) -> int:
    return sum(check(session, ch) for ch in due_channels(session))


def approve(session: Session, item: ChannelItem, category_ids: list[int] | None = None) -> DownloadJob:
    """Queue the download (or reuse an active job for the same video)."""
    channel = item.channel
    cats = sorted(set(category_ids if category_ids is not None else (channel.category_ids or [])))
    job = session.scalar(
        select(DownloadJob).where(
            DownloadJob.youtube_id == item.youtube_id, DownloadJob.status.in_([JobStatus.QUEUED, JobStatus.RUNNING])
        )
    )
    if job is None:
        job = DownloadJob(
            url=downloader.watch_url(item.youtube_id),
            youtube_id=item.youtube_id,
            title=item.title,
            category_ids=cats,
            requested_quality=channel.quality,
        )
        session.add(job)
    else:
        job.category_ids = sorted(set(job.category_ids or []) | set(cats))
    session.flush()
    item.status = ItemStatus.APPROVED
    item.job_id = job.id
    item.decided_at = utcnow()
    return job


def reject(item: ChannelItem) -> None:
    item.status = ItemStatus.REJECTED
    item.decided_at = utcnow()

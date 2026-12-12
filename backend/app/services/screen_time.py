"""Daily watch-time limits per profile.

A profile may watch when BOTH hold:
- the local time (time zone from Settings) is inside its allowed window, if one is set
  (a window like 19:00-07:00 that crosses midnight is allowed);
- today's watched seconds are below today's limit (weekday or weekend minutes + minutes a parent added).

Clients send a heartbeat while a video plays; the server blocks the video file and video details
when the profile may not watch, so the limit holds even if a client misbehaves.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.models import Profile, WatchTime
from app.services import app_settings

HHMM_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
MAX_HEARTBEAT_SEC = 30
MAX_BONUS_MIN = 600

TIME_UP = "screen_time_up"
OUTSIDE_HOURS = "outside_allowed_hours"


@dataclass
class Status:
    limited: bool
    allowed_now: bool
    reason: str | None
    day: date
    used_sec: int
    limit_sec: int | None
    remaining_sec: int | None
    bonus_min: int
    window_start: str | None
    window_end: str | None


def now_local(session: Session, now: datetime | None = None) -> datetime:
    tz: ZoneInfo = app_settings.timezone(session)
    return (now or datetime.now(tz)).astimezone(tz)


def _parse(hhmm: str) -> time:
    h, m = hhmm.split(":")
    return time(int(h), int(m))


def in_window(start: str | None, end: str | None, t: time) -> bool:
    if not start or not end:
        return True
    a, b = _parse(start), _parse(end)
    if a == b:
        return True
    if a < b:
        return a <= t < b
    return t >= a or t < b  # crosses midnight


def daily_limit_min(profile: Profile, day: date) -> int | None:
    return profile.limit_weekend_min if day.weekday() >= 5 else profile.limit_weekday_min


def _row(session: Session, profile_id: int, day: date, create: bool = False) -> WatchTime | None:
    row = session.get(WatchTime, (profile_id, day))
    if row is None and create:
        row = WatchTime(profile_id=profile_id, day=day, seconds=0, bonus_min=0)
        session.add(row)
    return row


def status(session: Session, profile: Profile, now: datetime | None = None) -> Status:
    local = now_local(session, now)
    day = local.date()
    row = _row(session, profile.id, day)
    used = row.seconds if row else 0
    bonus = row.bonus_min if row else 0
    base = daily_limit_min(profile, day)
    limit_sec = (base + bonus) * 60 if base is not None else None
    remaining = max(0, limit_sec - used) if limit_sec is not None else None
    window_ok = in_window(profile.allowed_start, profile.allowed_end, local.time())
    reason = None
    if not window_ok:
        reason = OUTSIDE_HOURS
    elif remaining == 0:
        reason = TIME_UP
    return Status(
        limited=base is not None or bool(profile.allowed_start and profile.allowed_end),
        allowed_now=reason is None,
        reason=reason,
        day=day,
        used_sec=used,
        limit_sec=limit_sec,
        remaining_sec=remaining,
        bonus_min=bonus,
        window_start=profile.allowed_start,
        window_end=profile.allowed_end,
    )


def add_watched(session: Session, profile: Profile, seconds: int, now: datetime | None = None) -> None:
    seconds = max(0, min(int(seconds), MAX_HEARTBEAT_SEC))
    if seconds:
        row = _row(session, profile.id, now_local(session, now).date(), create=True)
        row.seconds += seconds


def add_offline(session: Session, profile: Profile, day: date, seconds: int, now: datetime | None = None) -> None:
    """Time watched on downloaded videos while the phone was offline (only the last 7 days count)."""
    today = now_local(session, now).date()
    if not (today - timedelta(days=7) <= day <= today):
        return
    seconds = max(0, min(int(seconds), 24 * 3600))
    if seconds:
        row = _row(session, profile.id, day, create=True)
        row.seconds = min(row.seconds + seconds, 24 * 3600)


def add_bonus(session: Session, profile: Profile, minutes: int, now: datetime | None = None) -> None:
    row = _row(session, profile.id, now_local(session, now).date(), create=True)
    row.bonus_min = max(0, min(row.bonus_min + int(minutes), MAX_BONUS_MIN))

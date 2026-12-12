"""Request and response models: the API contract shared by web and iOS."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models import ItemStatus, JobStatus, VideoStatus
from app.services.app_settings import ALLOWED_QUALITIES
from app.services.security import PIN_RE


class _Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


def _check_pin(v: str | None) -> str | None:
    if v is not None and not PIN_RE.match(v):
        raise ValueError("PIN must be 4 or 6 digits")
    return v


def _check_quality(v: int | None) -> int | None:
    if v is not None and v not in ALLOWED_QUALITIES:
        raise ValueError(f"quality must be one of {ALLOWED_QUALITIES}")
    return v


# ------------------------------------------------------------------- auth


class ProfilePublic(_Out):
    id: int
    name: str
    avatar: str | None
    has_pin: bool
    pin_length: int | None = Field(default=None, description="Digits in the PIN, so the pad can show that many dots")


class MeOut(ProfilePublic):
    all_categories: bool
    autoplay_next: bool
    allow_offline: bool = False


class PreferencesPatch(BaseModel):
    autoplay_next: bool | None = None


class ProfileLogin(BaseModel):
    pin: str | None = None


class AdminLogin(BaseModel):
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    role: str
    profile: ProfilePublic | None = None


# ---------------------------------------------------------------- library


class CategoryOut(_Out):
    id: int
    name: str
    slug: str
    icon: str | None
    color: str | None
    sort_order: int


class CategoryWithCount(CategoryOut):
    video_count: int


class VideoCard(BaseModel):
    id: int
    title: str
    channel_name: str | None
    duration_sec: int | None
    added_at: datetime
    thumb_url: str
    position_sec: int | None = None
    completed: bool = False


class VideoPage(BaseModel):
    items: list[VideoCard]
    total: int
    page: int
    page_size: int


class VideoDetail(VideoCard):
    description: str | None
    upload_date: date | None
    width: int | None
    height: int | None
    stream_url: str
    categories: list[CategoryOut]


class MixOut(BaseModel):
    """A shuffled "Mix": items[0] is the start video. Pass the same seed again to get the same order."""

    seed: int
    items: list[VideoCard]


class NextVideoOut(BaseModel):
    """next is null at the end of the list: autoplay stops there."""

    next: VideoCard | None


class ProgressIn(BaseModel):
    position_sec: int = Field(ge=0)
    completed: bool = False


class ProgressOut(BaseModel):
    video_id: int
    position_sec: int
    completed: bool
    updated_at: datetime


class PlaylistSummary(BaseModel):
    id: int
    name: str
    description: str | None
    video_count: int
    thumb_url: str | None


class PlaylistDetail(PlaylistSummary):
    items: list[VideoCard]


class ScreenTimeOut(BaseModel):
    """limited=False: no limit and no window. remaining_sec/limit_sec are null without a daily limit."""

    limited: bool
    allowed_now: bool
    reason: str | None = Field(description="null, screen_time_up or outside_allowed_hours")
    day: date
    used_sec: int
    limit_sec: int | None
    remaining_sec: int | None
    window_start: str | None
    window_end: str | None
    timezone: str


class HeartbeatIn(BaseModel):
    seconds: int = Field(ge=1, le=120, description="Seconds played since the last heartbeat (counted up to 30)")


class OfflineTimeEntry(BaseModel):
    day: date
    seconds: int = Field(ge=0, le=86400)


class OfflineTimeIn(BaseModel):
    entries: list[OfflineTimeEntry] = Field(max_length=31)


class OfflineCheckIn(BaseModel):
    video_ids: list[int] = Field(max_length=2000)


class OfflineCheckOut(BaseModel):
    allow_offline: bool
    allowed: list[int]
    revoked: list[int]


# ------------------------------------------------------------------ admin


class PreviewIn(BaseModel):
    url: str = Field(min_length=3, max_length=500)


class PreviewItemOut(BaseModel):
    youtube_id: str
    title: str
    channel_name: str | None
    duration_sec: int | None
    thumbnail_url: str | None
    in_library: bool


class PreviewOut(BaseModel):
    kind: str
    title: str
    items: list[PreviewItemOut]


class DownloadsIn(BaseModel):
    items: list[str] = Field(min_length=1, max_length=200, description="YouTube video URLs or 11-char ids")
    category_ids: list[int] = []
    quality: int | None = None
    titles: dict[str, str] = Field(default_factory=dict, description="Optional youtube_id -> title from preview, shown in the queue")

    _q = field_validator("quality")(_check_quality)


class JobOut(_Out):
    id: int
    url: str
    youtube_id: str | None
    title: str | None
    status: JobStatus
    progress: float
    error: str | None
    category_ids: list[int]
    requested_quality: int | None
    video_id: int | None
    created_at: datetime
    finished_at: datetime | None


class AdminVideo(BaseModel):
    id: int
    youtube_id: str
    title: str
    channel_name: str | None
    duration_sec: int | None
    upload_date: date | None
    added_at: datetime
    width: int | None
    height: int | None
    filesize: int | None
    status: VideoStatus
    hidden: bool
    categories: list[CategoryOut]
    thumb_url: str
    stream_url: str


class AdminVideoPage(BaseModel):
    items: list[AdminVideo]
    total: int
    page: int
    page_size: int


class VideoPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=500)
    hidden: bool | None = None
    category_ids: list[int] | None = None


class CategoryIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    slug: str | None = Field(default=None, pattern=r"^[a-z0-9-]{1,100}$")
    icon: str | None = Field(default=None, max_length=50)
    color: str | None = Field(default=None, max_length=20)
    sort_order: int = 0


class CategoryPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    slug: str | None = Field(default=None, pattern=r"^[a-z0-9-]{1,100}$")
    icon: str | None = Field(default=None, max_length=50)
    color: str | None = Field(default=None, max_length=20)
    sort_order: int | None = None


HHMM = r"^([01]\d|2[0-3]):[0-5]\d$"


class AdminProfile(BaseModel):
    id: int
    name: str
    avatar: str | None
    has_pin: bool
    all_categories: bool
    autoplay_next: bool
    category_ids: list[int]
    created_at: datetime
    limit_weekday_min: int | None = None
    limit_weekend_min: int | None = None
    allowed_start: str | None = None
    allowed_end: str | None = None
    allow_offline: bool = False
    today_used_sec: int = 0
    today_limit_sec: int | None = None
    today_bonus_min: int = 0
    playlist_ids: list[int] = []


class ProfileIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    avatar: str | None = Field(default=None, max_length=100)
    pin: str | None = None
    all_categories: bool = False
    autoplay_next: bool = False
    category_ids: list[int] = []
    limit_weekday_min: int | None = Field(default=None, ge=0, le=1440)
    limit_weekend_min: int | None = Field(default=None, ge=0, le=1440)
    allowed_start: str | None = Field(default=None, pattern=HHMM)
    allowed_end: str | None = Field(default=None, pattern=HHMM)
    allow_offline: bool = False

    _p = field_validator("pin")(_check_pin)


class ProfilePatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    avatar: str | None = Field(default=None, max_length=100)
    pin: str | None = Field(default=None, description="Set a new PIN")
    clear_pin: bool = False
    all_categories: bool | None = None
    autoplay_next: bool | None = None
    category_ids: list[int] | None = None
    limit_weekday_min: int | None = Field(default=None, ge=0, le=1440, description="null clears the limit")
    limit_weekend_min: int | None = Field(default=None, ge=0, le=1440, description="null clears the limit")
    allowed_start: str | None = Field(default=None, pattern=HHMM, description="null clears the window")
    allowed_end: str | None = Field(default=None, pattern=HHMM, description="null clears the window")
    allow_offline: bool | None = None

    _p = field_validator("pin")(_check_pin)


class BonusIn(BaseModel):
    minutes: int = Field(ge=-600, le=600, description="Extra minutes for today (negative takes them back)")


class AdminPlaylist(BaseModel):
    id: int
    name: str
    description: str | None
    sort_order: int
    video_ids: list[int]
    profile_ids: list[int]
    thumb_url: str | None
    created_at: datetime


class PlaylistIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=2000)
    sort_order: int = 0
    video_ids: list[int] = Field(default=[], max_length=1000, description="In playing order")
    profile_ids: list[int] = []


class PlaylistPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=2000)
    sort_order: int | None = None
    video_ids: list[int] | None = Field(default=None, max_length=1000, description="Full list in playing order")
    profile_ids: list[int] | None = None


class ChannelOut(BaseModel):
    id: int
    youtube_channel_id: str
    name: str
    url: str
    category_ids: list[int]
    quality: int | None
    check_every_hours: int
    enabled: bool
    last_checked_at: datetime | None
    last_error: str | None
    pending_count: int
    created_at: datetime


class ChannelIn(BaseModel):
    url: str = Field(min_length=2, max_length=500, description="youtube.com/@name, /channel/UC... or @name")
    category_ids: list[int] = []
    quality: int | None = None
    check_every_hours: int = Field(default=6, ge=1, le=168)

    _q = field_validator("quality")(_check_quality)


class ChannelPatch(BaseModel):
    category_ids: list[int] | None = None
    quality: int | None = None
    check_every_hours: int | None = Field(default=None, ge=1, le=168)
    enabled: bool | None = None

    _q = field_validator("quality")(_check_quality)


class ChannelItemOut(BaseModel):
    id: int
    channel_id: int
    channel_name: str
    youtube_id: str
    title: str
    duration_sec: int | None
    upload_date: date | None
    thumbnail_url: str | None
    status: ItemStatus
    job_id: int | None
    found_at: datetime


class ItemsDecision(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=500)
    category_ids: list[int] | None = Field(default=None, description="Override the channel's categories")


class JobCounts(BaseModel):
    queued: int
    running: int
    failed: int


class SystemOut(BaseModel):
    app_version: str
    yt_dlp_version: str | None
    disk_total_gb: float
    disk_free_gb: float
    min_free_gb: int
    video_count: int
    library_size_bytes: int
    jobs: JobCounts
    pending_channel_items: int = 0


class SettingsOut(BaseModel):
    default_quality: int
    min_free_gb: int
    allowed_qualities: list[int]
    language: str = "vi"
    allowed_languages: list[str] = ["vi", "en"]
    timezone: str = "Asia/Ho_Chi_Minh"


class SettingsPatch(BaseModel):
    default_quality: int | None = None
    min_free_gb: int | None = Field(default=None, ge=1, le=10000)
    language: str | None = Field(default=None, pattern="^(vi|en)$")
    timezone: str | None = Field(default=None, max_length=64, description="IANA name, e.g. Asia/Ho_Chi_Minh")

    _q = field_validator("default_quality")(_check_quality)


class PublicConfig(BaseModel):
    """Read without login: what every client needs before the user picks a profile."""

    language: str
    timezone: str
    app_version: str
    admin_password_length: int | None = Field(
        default=None, description="Characters in the admin password, so login can show that many dots"
    )


class YtDlpOut(BaseModel):
    loaded_version: str | None
    installed_version: str | None
    latest_version: str | None
    auto_update: bool
    last_check_at: datetime | None
    last_result: str | None
    update_requested: bool


class YtDlpPatch(BaseModel):
    auto_update: bool


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=200)

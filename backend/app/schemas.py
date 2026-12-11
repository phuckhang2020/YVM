"""Request and response models: the API contract shared by web and iOS."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models import JobStatus, VideoStatus
from app.services.app_settings import ALLOWED_QUALITIES
from app.services.security import PIN_RE


class _Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


def _check_pin(v: str | None) -> str | None:
    if v is not None and not PIN_RE.match(v):
        raise ValueError("PIN must be 4-6 digits")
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


class MeOut(ProfilePublic):
    all_categories: bool
    autoplay_next: bool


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


class AdminProfile(BaseModel):
    id: int
    name: str
    avatar: str | None
    has_pin: bool
    all_categories: bool
    autoplay_next: bool
    category_ids: list[int]
    created_at: datetime


class ProfileIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    avatar: str | None = Field(default=None, max_length=100)
    pin: str | None = None
    all_categories: bool = False
    autoplay_next: bool = False
    category_ids: list[int] = []

    _p = field_validator("pin")(_check_pin)


class ProfilePatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    avatar: str | None = Field(default=None, max_length=100)
    pin: str | None = Field(default=None, description="Set a new PIN")
    clear_pin: bool = False
    all_categories: bool | None = None
    autoplay_next: bool | None = None
    category_ids: list[int] | None = None

    _p = field_validator("pin")(_check_pin)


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


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=200)

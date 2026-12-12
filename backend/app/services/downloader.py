"""Everything that talks to YouTube goes through this module (yt-dlp).

- preview(url): metadata only, never downloads. A playlist returns its entries so the
  admin can pick single videos.
- YtDlpDownloader.download(...): downloads one video as MP4 (H.264 + AAC) into
  media/videos/{youtube_id}/ as video.mp4, thumb.jpg, info.json.

Files are written to media/videos/.tmp/{youtube_id}/ first and moved into place only
when complete, so the library never contains half-downloaded files.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any, Protocol

import yt_dlp

YOUTUBE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_URL_PATTERNS = [
    re.compile(r"(?:youtube\.com/(?:watch\?(?:.*&)?v=|embed/|shorts/|live/|v/)|youtu\.be/)([A-Za-z0-9_-]{11})"),
]

ProgressCallback = Callable[[float], None]


class DownloadError(Exception):
    """A download failed for a reason worth showing to the admin."""


def parse_youtube_id(value: str) -> str | None:
    """Accept a bare 11-char id or any common YouTube video URL."""
    value = value.strip()
    if YOUTUBE_ID_RE.match(value):
        return value
    for pattern in _URL_PATTERNS:
        m = pattern.search(value)
        if m:
            return m.group(1)
    return None


def watch_url(youtube_id: str) -> str:
    return f"https://www.youtube.com/watch?v={youtube_id}"


def format_selector(max_height: int) -> str:
    """H.264 video + AAC audio, highest quality not above max_height.

    If the source is lower than max_height, the best available is taken.
    Never falls back to VP9/AV1/WebM: those do not play natively on iOS.
    """
    q = int(max_height)
    return (
        f"bv*[vcodec^=avc1][height<={q}]+ba[acodec^=mp4a]"
        f"/b[ext=mp4][vcodec^=avc1][acodec^=mp4a][height<={q}]"
    )


# ---------------------------------------------------------------- data shapes


@dataclass
class PreviewItem:
    youtube_id: str
    title: str
    channel_name: str | None = None
    duration_sec: int | None = None
    thumbnail_url: str | None = None


@dataclass
class PreviewResult:
    kind: str  # "video" | "playlist"
    title: str
    items: list[PreviewItem] = field(default_factory=list)


@dataclass
class DownloadedVideo:
    youtube_id: str
    title: str
    channel_name: str | None
    channel_id: str | None
    description: str | None
    duration_sec: int | None
    upload_date: date | None
    width: int | None
    height: int | None
    filesize: int | None


class Downloader(Protocol):
    def download(
        self, youtube_id: str, max_height: int, videos_dir: Path, on_progress: ProgressCallback | None = None
    ) -> DownloadedVideo: ...


# ------------------------------------------------------------------- helpers

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def _clean_error(message: str) -> str:
    return _ANSI_RE.sub("", message).removeprefix("ERROR: ").strip()


def _base_opts(cookies_file: Path | None) -> dict[str, Any]:
    opts: dict[str, Any] = {"quiet": True, "no_warnings": True, "noprogress": True}
    if cookies_file and cookies_file.is_file():
        opts["cookiefile"] = str(cookies_file)
    return opts


def _best_thumbnail(info: dict[str, Any]) -> str | None:
    if info.get("thumbnail"):
        return info["thumbnail"]
    thumbs = info.get("thumbnails") or []
    return thumbs[-1].get("url") if thumbs else None


def _parse_upload_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y%m%d").date()
    except ValueError:
        return None


def _as_int(value: Any) -> int | None:
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def metadata_from_info(info: dict[str, Any], video_file: Path) -> DownloadedVideo:
    return DownloadedVideo(
        youtube_id=info["id"],
        title=info.get("title") or info["id"],
        channel_name=info.get("channel") or info.get("uploader"),
        channel_id=info.get("channel_id"),
        description=info.get("description"),
        duration_sec=_as_int(info.get("duration")),
        upload_date=_parse_upload_date(info.get("upload_date")),
        width=_as_int(info.get("width")),
        height=_as_int(info.get("height")),
        filesize=video_file.stat().st_size if video_file.exists() else None,
    )


def probe_codecs(path: Path) -> tuple[str | None, str | None]:
    """(video_codec, audio_codec) via ffprobe."""
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name", "-of", "json", str(path)],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    streams = json.loads(out).get("streams", [])
    vcodec = next((s["codec_name"] for s in streams if s.get("codec_type") == "video"), None)
    acodec = next((s["codec_name"] for s in streams if s.get("codec_type") == "audio"), None)
    return vcodec, acodec


def finalize_download(tmp_dir: Path, final_dir: Path) -> Path:
    """Rename yt-dlp output to the fixed layout and move it into the library."""
    video = tmp_dir / "video.mp4"
    if not video.is_file():
        raise DownloadError("yt-dlp did not produce video.mp4")
    for thumb in tmp_dir.glob("video.*"):
        if thumb.suffix.lower() in {".jpg", ".jpeg"}:
            thumb.rename(tmp_dir / "thumb.jpg")
    info = tmp_dir / "video.info.json"
    if info.is_file():
        info.rename(tmp_dir / "info.json")
    if final_dir.exists():
        shutil.rmtree(final_dir)
    final_dir.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(tmp_dir), str(final_dir))
    return final_dir / "video.mp4"


# ------------------------------------------------------------------- preview


def is_playlist_url(url: str) -> bool:
    """Only a real playlist page expands to its videos.

    A watch link that also carries &list=... (for example a "Mix" link copied while a playlist
    plays, list=RD...) is treated as the single video the user was watching.
    """
    return parse_youtube_id(url) is None and "list=" in url


def preview(url: str, cookies_file: Path | None = None) -> PreviewResult:
    url = url.strip()
    opts = _base_opts(cookies_file) | {"skip_download": True, "extract_flat": "in_playlist"}
    if not is_playlist_url(url):
        youtube_id = parse_youtube_id(url)
        if youtube_id:
            url = watch_url(youtube_id)
        opts["noplaylist"] = True
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
    except yt_dlp.utils.DownloadError as exc:
        raise DownloadError(_clean_error(str(exc))) from exc
    except Exception as exc:  # noqa: BLE001 - network or extractor errors that are not DownloadError
        raise DownloadError(f"{type(exc).__name__}: {exc}") from exc
    if info is None:
        raise DownloadError("No information returned for this URL")

    if info.get("_type") == "playlist":
        items = [
            PreviewItem(
                youtube_id=e["id"],
                title=e.get("title") or e["id"],
                channel_name=e.get("channel") or e.get("uploader"),
                duration_sec=_as_int(e.get("duration")),
                thumbnail_url=_best_thumbnail(e),
            )
            for e in info.get("entries") or []
            if e and e.get("id") and YOUTUBE_ID_RE.match(e["id"])
        ]
        return PreviewResult(kind="playlist", title=info.get("title") or "Playlist", items=items)

    item = PreviewItem(
        youtube_id=info["id"],
        title=info.get("title") or info["id"],
        channel_name=info.get("channel") or info.get("uploader"),
        duration_sec=_as_int(info.get("duration")),
        thumbnail_url=_best_thumbnail(info),
    )
    return PreviewResult(kind="video", title=item.title, items=[item])


# ------------------------------------------------------------------ channels


@dataclass
class ChannelEntry:
    youtube_id: str
    title: str
    duration_sec: int | None = None
    upload_date: date | None = None
    thumbnail_url: str | None = None


@dataclass
class ChannelFeed:
    channel_id: str
    name: str
    url: str
    entries: list[ChannelEntry] = field(default_factory=list)


_CHANNEL_RE = re.compile(r"youtube\.com/(@[\w.\-%]+|channel/UC[\w-]{22}|c/[\w.\-%]+|user/[\w.\-%]+)", re.I)


def channel_videos_url(url: str) -> str | None:
    """Normalise any channel link (@handle, /channel/UC..., /c/..., /user/...) to its Videos tab.

    The Videos tab leaves out Shorts and (mostly) live streams.
    """
    m = _CHANNEL_RE.search(url.strip())
    if not m:
        handle = url.strip()
        if re.fullmatch(r"@[\w.\-]+", handle):
            return f"https://www.youtube.com/{handle}/videos"
        return None
    return f"https://www.youtube.com/{m.group(1)}/videos"


def channel_feed(url: str, limit: int = 15, cookies_file: Path | None = None) -> ChannelFeed:
    """Newest videos of a channel without downloading. Skips live, upcoming and Shorts."""
    videos_url = channel_videos_url(url)
    if videos_url is None:
        raise DownloadError("Not a YouTube channel link (expected youtube.com/@name or /channel/UC...)")
    opts = _base_opts(cookies_file) | {"skip_download": True, "extract_flat": "in_playlist", "playlistend": limit}
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(videos_url, download=False)
    except yt_dlp.utils.DownloadError as exc:
        raise DownloadError(_clean_error(str(exc))) from exc
    except Exception as exc:  # noqa: BLE001
        raise DownloadError(f"{type(exc).__name__}: {exc}") from exc
    if not info:
        raise DownloadError("No information returned for this channel")
    channel_id = info.get("channel_id") or info.get("uploader_id") or info.get("id")
    name = info.get("channel") or info.get("uploader") or info.get("title") or channel_id
    entries = []
    for e in info.get("entries") or []:
        if not e or not e.get("id") or not YOUTUBE_ID_RE.match(e["id"]):
            continue
        if e.get("live_status") in ("is_live", "is_upcoming", "post_live") or "/shorts/" in (e.get("url") or ""):
            continue
        entries.append(
            ChannelEntry(
                youtube_id=e["id"],
                title=e.get("title") or e["id"],
                duration_sec=_as_int(e.get("duration")),
                upload_date=_parse_upload_date(e.get("upload_date")),
                thumbnail_url=_best_thumbnail(e),
            )
        )
    return ChannelFeed(channel_id=str(channel_id), name=str(name), url=videos_url.removesuffix("/videos"), entries=entries)


# ------------------------------------------------------------------ download


class YtDlpDownloader:
    def __init__(self, cookies_file: Path | None = None, verify_codecs: bool = True):
        self.cookies_file = cookies_file
        self.verify_codecs = verify_codecs

    def download(
        self, youtube_id: str, max_height: int, videos_dir: Path, on_progress: ProgressCallback | None = None
    ) -> DownloadedVideo:
        tmp_dir = videos_dir / ".tmp" / youtube_id
        if tmp_dir.exists():
            shutil.rmtree(tmp_dir)
        tmp_dir.mkdir(parents=True)

        def hook(d: dict[str, Any]) -> None:
            if on_progress and d.get("status") == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate")
                if total:
                    on_progress(min(d.get("downloaded_bytes", 0) / total, 1.0))

        opts = _base_opts(self.cookies_file) | {
            "format": format_selector(max_height),
            "merge_output_format": "mp4",
            "outtmpl": str(tmp_dir / "video.%(ext)s"),
            "writethumbnail": True,
            "writeinfojson": True,
            "noplaylist": True,
            "progress_hooks": [hook],
            "postprocessors": [{"key": "FFmpegThumbnailsConvertor", "format": "jpg"}],
        }
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(watch_url(youtube_id), download=True)
        except yt_dlp.utils.DownloadError as exc:
            shutil.rmtree(tmp_dir, ignore_errors=True)
            msg = _clean_error(str(exc))
            if "Requested format is not available" in msg:
                msg = "Video không có bản MP4 H.264 để tải (YouTube chỉ có định dạng không phát được trên iPhone)."
            raise DownloadError(msg) from exc

        if self.verify_codecs:
            vcodec, acodec = probe_codecs(tmp_dir / "video.mp4")
            if vcodec != "h264" or acodec != "aac":
                shutil.rmtree(tmp_dir, ignore_errors=True)
                raise DownloadError(f"Unexpected codecs: video={vcodec}, audio={acodec}")

        final = finalize_download(tmp_dir, videos_dir / youtube_id)
        return metadata_from_info(info, final)

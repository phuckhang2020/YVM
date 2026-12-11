import pytest

from app.services import downloader as dl
from app.services.downloader import (
    DownloadError,
    finalize_download,
    format_selector,
    metadata_from_info,
    parse_youtube_id,
    preview,
)
from app.services.text import normalize_search


@pytest.mark.parametrize(
    "value",
    [
        "dQw4w9WgXcQ",
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://www.youtube.com/watch?list=PL1&v=dQw4w9WgXcQ&t=10",
        "https://youtu.be/dQw4w9WgXcQ?si=abc",
        "https://m.youtube.com/shorts/dQw4w9WgXcQ",
        "https://www.youtube.com/embed/dQw4w9WgXcQ",
    ],
)
def test_parse_youtube_id(value):
    assert parse_youtube_id(value) == "dQw4w9WgXcQ"


@pytest.mark.parametrize("value", ["", "hello", "https://vimeo.com/123", "https://www.youtube.com/playlist?list=PL1"])
def test_parse_youtube_id_rejects(value):
    assert parse_youtube_id(value) is None


def test_format_selector_is_h264_only_and_capped():
    sel = format_selector(720)
    assert "height<=720" in sel
    assert "vcodec^=avc1" in sel and "acodec^=mp4a" in sel
    assert "webm" not in sel and "vp9" not in sel
    # every alternative is capped and H.264-only
    for alt in sel.split("/"):
        assert "avc1" in alt and "height<=720" in alt


def test_normalize_search():
    assert normalize_search("Khám phá Đại dương", "Kênh ABC") == "kham pha dai duong kenh abc"
    assert normalize_search(None, "") == ""


def test_finalize_download_layout(tmp_path):
    tmp = tmp_path / "videos" / ".tmp" / "abc"
    tmp.mkdir(parents=True)
    (tmp / "video.mp4").write_bytes(b"x")
    (tmp / "video.jpg").write_bytes(b"j")
    (tmp / "video.info.json").write_text("{}")
    final = finalize_download(tmp, tmp_path / "videos" / "abc")
    assert final == tmp_path / "videos" / "abc" / "video.mp4"
    assert sorted(p.name for p in final.parent.iterdir()) == ["info.json", "thumb.jpg", "video.mp4"]
    assert not tmp.exists()


def test_finalize_download_requires_video(tmp_path):
    tmp = tmp_path / "t"
    tmp.mkdir()
    with pytest.raises(DownloadError):
        finalize_download(tmp, tmp_path / "final")


def test_metadata_from_info(tmp_path):
    f = tmp_path / "video.mp4"
    f.write_bytes(b"12345")
    meta = metadata_from_info(
        {"id": "abc", "title": "T", "uploader": "U", "duration": 61.4, "upload_date": "20240102", "height": 720},
        f,
    )
    assert (meta.channel_name, meta.duration_sec, meta.height, meta.filesize) == ("U", 61, 720, 5)
    assert meta.upload_date.isoformat() == "2024-01-02"


class _FakeYDL:
    info: dict = {}

    def __init__(self, opts):
        self.opts = opts

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def extract_info(self, url, download):
        assert download is False
        return self.info


def test_preview_single_video(monkeypatch):
    _FakeYDL.info = {"id": "dQw4w9WgXcQ", "title": "Song", "channel": "Ch", "duration": 212, "thumbnail": "http://t"}
    monkeypatch.setattr(dl.yt_dlp, "YoutubeDL", _FakeYDL)
    res = preview("https://youtu.be/dQw4w9WgXcQ")
    assert res.kind == "video"
    assert res.items[0].youtube_id == "dQw4w9WgXcQ"
    assert res.items[0].duration_sec == 212


def test_preview_playlist(monkeypatch):
    _FakeYDL.info = {
        "_type": "playlist",
        "title": "My list",
        "entries": [
            {"id": "aaaaaaaaaaa", "title": "A", "duration": 10, "thumbnails": [{"url": "s"}, {"url": "big"}]},
            None,
            {"id": "bbbbbbbbbbb", "title": "B"},
            {"id": "UCnotavideo_channel"},
        ],
    }
    monkeypatch.setattr(dl.yt_dlp, "YoutubeDL", _FakeYDL)
    res = preview("https://www.youtube.com/playlist?list=PL1")
    assert res.kind == "playlist" and res.title == "My list"
    assert [i.youtube_id for i in res.items] == ["aaaaaaaaaaa", "bbbbbbbbbbb"]
    assert res.items[0].thumbnail_url == "big"


import shutil as _shutil
import subprocess as _subprocess


@pytest.mark.skipif(not _shutil.which("ffmpeg") or not _shutil.which("ffprobe"), reason="ffmpeg not installed")
def test_probe_codecs_on_real_mp4(tmp_path):
    out = tmp_path / "v.mp4"
    _subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=320x180:rate=10", "-f", "lavfi",
         "-i", "sine=frequency=440", "-t", "1", "-c:v", "libx264", "-c:a", "aac", "-shortest", str(out)],
        check=True,
    )
    assert dl.probe_codecs(out) == ("h264", "aac")


class _RecordingYDL(_FakeYDL):
    seen: list = []

    def extract_info(self, url, download):
        _RecordingYDL.seen.append((url, self.opts.get("noplaylist")))
        return {"id": "yigqKrzCbks", "title": "One video"}


@pytest.mark.parametrize(
    "url",
    [
        "https://www.youtube.com/watch?v=yigqKrzCbks&list=RDyigqKrzCbks&start_radio=1",
        "https://youtu.be/yigqKrzCbks?list=PL123",
        "  https://www.youtube.com/watch?v=yigqKrzCbks  ",
    ],
)
def test_preview_watch_link_with_list_is_single_video(monkeypatch, url):
    _RecordingYDL.seen = []
    monkeypatch.setattr(dl.yt_dlp, "YoutubeDL", _RecordingYDL)
    res = preview(url)
    assert res.kind == "video"
    assert _RecordingYDL.seen == [("https://www.youtube.com/watch?v=yigqKrzCbks", True)]


def test_playlist_page_still_expands(monkeypatch):
    _RecordingYDL.seen = []
    monkeypatch.setattr(dl.yt_dlp, "YoutubeDL", _RecordingYDL)
    preview("https://www.youtube.com/playlist?list=PL123")
    assert _RecordingYDL.seen == [("https://www.youtube.com/playlist?list=PL123", None)]


class _CrashingYDL(_FakeYDL):
    def extract_info(self, url, download):
        raise ConnectionResetError("connection reset by peer")


def test_preview_wraps_unexpected_errors(monkeypatch):
    monkeypatch.setattr(dl.yt_dlp, "YoutubeDL", _CrashingYDL)
    with pytest.raises(DownloadError, match="ConnectionResetError"):
        preview("https://youtu.be/yigqKrzCbks")

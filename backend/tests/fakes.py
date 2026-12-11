"""Test doubles that never touch the network."""

from datetime import date
from pathlib import Path

from app.services.downloader import DownloadedVideo, DownloadError


class FakeDownloader:
    """Writes a tiny fake video.mp4 + thumb.jpg in the real library layout."""

    def __init__(self, fail_with: str | None = None, title: str = "Khám phá Đại dương"):
        self.fail_with = fail_with
        self.title = title
        self.calls: list[tuple[str, int]] = []

    def download(self, youtube_id, max_height, videos_dir: Path, on_progress=None) -> DownloadedVideo:
        self.calls.append((youtube_id, max_height))
        if self.fail_with:
            raise DownloadError(self.fail_with)
        for p in (0.1, 0.5, 1.0):
            if on_progress:
                on_progress(p)
        folder = videos_dir / youtube_id
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "video.mp4").write_bytes(b"0123456789" * 100)
        (folder / "thumb.jpg").write_bytes(b"\xff\xd8\xff fake jpg")
        return DownloadedVideo(
            youtube_id=youtube_id,
            title=self.title,
            channel_name="Kênh Khoa Học",
            channel_id="UC123",
            description="mô tả",
            duration_sec=125,
            upload_date=date(2024, 5, 1),
            width=1280,
            height=min(max_height, 720),
            filesize=1000,
        )

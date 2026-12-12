"""Download worker: runs as its own process/container.

    python -m app.worker

Loop: take the oldest queued job, download it, create the Video row, assign categories.
One download at a time. On start, jobs left 'running' by a crash go back to 'queued'.
"""

from __future__ import annotations

import logging
import shutil
import signal
import time
from pathlib import Path

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import session_factory
from app.models import Category, DownloadJob, JobStatus, Video
from app.models.base import utcnow
from app.services import app_settings
from app.services.downloader import Downloader, DownloadError, YtDlpDownloader, parse_youtube_id
from app.services.text import normalize_search

log = logging.getLogger("yvm.worker")

PROGRESS_MIN_STEP = 0.02  # write progress to the DB at most every 2%


def free_gb(path: Path) -> float:
    return shutil.disk_usage(path).free / 1024**3


def recover_stale_jobs(session: Session) -> int:
    result = session.execute(
        update(DownloadJob)
        .where(DownloadJob.status == JobStatus.RUNNING)
        .values(status=JobStatus.QUEUED, progress=0.0)
    )
    session.commit()
    return result.rowcount or 0


def claim_next_job(session: Session) -> DownloadJob | None:
    """Atomically move the oldest queued job to running (safe if two workers race)."""
    job_id = session.scalar(
        select(DownloadJob.id)
        .where(DownloadJob.status == JobStatus.QUEUED)
        .order_by(DownloadJob.created_at, DownloadJob.id)
        .limit(1)
    )
    if job_id is None:
        return None
    claimed = session.execute(
        update(DownloadJob)
        .where(DownloadJob.id == job_id, DownloadJob.status == JobStatus.QUEUED)
        .values(status=JobStatus.RUNNING, progress=0.0, error=None)
    )
    session.commit()
    if not claimed.rowcount:
        return None
    return session.get(DownloadJob, job_id)


def _assign_categories(session: Session, video: Video, category_ids: list[int]) -> None:
    if not category_ids:
        return
    existing = {c.id for c in video.categories}
    for cat in session.scalars(select(Category).where(Category.id.in_(category_ids))):
        if cat.id not in existing:
            video.categories.append(cat)


def _fail(session: Session, job: DownloadJob, message: str) -> None:
    job.status = JobStatus.FAILED
    job.error = message[:2000]
    job.finished_at = utcnow()
    session.commit()
    log.warning("Job %s failed: %s", job.id, message)


def process_job(session: Session, job: DownloadJob, downloader: Downloader) -> None:
    settings = get_settings()
    youtube_id = job.youtube_id or parse_youtube_id(job.url)
    if not youtube_id:
        return _fail(session, job, f"Không nhận ra video YouTube từ: {job.url}")
    job.youtube_id = youtube_id

    existing = session.scalar(select(Video).where(Video.youtube_id == youtube_id))
    if existing is not None and (settings.videos_dir / youtube_id / "video.mp4").is_file():
        _assign_categories(session, existing, job.category_ids or [])
        job.title = existing.title
        job.video_id, job.status, job.progress, job.finished_at = existing.id, JobStatus.DONE, 1.0, utcnow()
        session.commit()
        return

    min_free = app_settings.min_free_gb(session)
    if free_gb(settings.media_dir) < min_free:
        return _fail(session, job, f"Ổ lưu trữ còn dưới {min_free} GB trống, đã dừng tải.")

    quality = job.requested_quality or app_settings.default_quality(session)
    last = {"p": 0.0}

    def on_progress(p: float) -> None:
        if p - last["p"] >= PROGRESS_MIN_STEP:
            last["p"] = p
            job.progress = round(p, 3)
            session.commit()

    try:
        meta = downloader.download(youtube_id, quality, settings.videos_dir, on_progress)
    except DownloadError as exc:
        return _fail(session, job, str(exc))
    except Exception as exc:  # noqa: BLE001 - never let one video kill the worker
        log.exception("Unexpected error in job %s", job.id)
        return _fail(session, job, f"Lỗi không mong đợi: {exc}")

    video = existing or Video(youtube_id=youtube_id, title=meta.title)
    video.title = meta.title
    video.channel_name = meta.channel_name
    video.channel_id = meta.channel_id
    video.description = meta.description
    video.duration_sec = meta.duration_sec
    video.upload_date = meta.upload_date
    video.width, video.height, video.filesize = meta.width, meta.height, meta.filesize
    video.search_text = normalize_search(meta.title, meta.channel_name)
    if existing is None:
        session.add(video)
    session.flush()
    _assign_categories(session, video, job.category_ids or [])

    job.title = video.title
    job.video_id, job.status, job.progress, job.finished_at = video.id, JobStatus.DONE, 1.0, utcnow()
    session.commit()
    log.info("Job %s done: %s (%s)", job.id, video.title, youtube_id)


def run_once(downloader: Downloader) -> bool:
    """Process one job if there is one. Returns True if a job was processed."""
    with session_factory()() as session:
        job = claim_next_job(session)
        if job is None:
            return False
        log.info("Job %s started: %s", job.id, job.url)
        process_job(session, job, downloader)
        return True


def _daily_backup() -> None:
    from app.maintenance import backup_if_due

    try:
        backup_if_due()
    except Exception:  # noqa: BLE001 - a failed backup must not stop downloads
        log.exception("Database backup failed")


CHANNEL_POLL_SECONDS = 60


def _check_channels(state: dict) -> None:
    """Followed channels are looked at every minute; each one is fetched only when it is due."""
    now = time.monotonic()
    if now - state.get("channels", 0.0) < CHANNEL_POLL_SECONDS:
        return
    state["channels"] = now
    from app.services import channels

    try:
        with session_factory()() as session:
            channels.check_due(session)
    except Exception:  # noqa: BLE001 - a channel problem must not stop downloads
        log.exception("Channel check failed")


def _maybe_update_ytdlp(state: dict) -> bool:
    """True when a new yt-dlp was installed and the worker should restart to load it."""
    now = time.monotonic()
    if now - state.get("ytdlp", 0.0) < CHANNEL_POLL_SECONDS:
        return False
    state["ytdlp"] = now
    from app.models.base import utcnow
    from app.services import ytdlp_update

    try:
        with session_factory()() as session:
            now_utc = utcnow()
            if ytdlp_update.is_due(session, now_utc):
                return ytdlp_update.run(session, now_utc)
    except Exception:  # noqa: BLE001
        log.exception("yt-dlp update check failed")
    return False


def run_forever(poll_seconds: float = 3.0) -> None:
    settings = get_settings()
    settings.ensure_dirs()
    downloader = YtDlpDownloader(cookies_file=settings.data_dir / "cookies.txt")
    with session_factory()() as session:
        n = recover_stale_jobs(session)
        if n:
            log.info("Re-queued %s job(s) interrupted by a previous shutdown", n)

    stop = {"flag": False}

    def _stop(*_):
        stop["flag"] = True

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    log.info("Worker started, waiting for jobs")
    state: dict = {}
    while not stop["flag"]:
        if not run_once(downloader):
            _daily_backup()
            _check_channels(state)
            if _maybe_update_ytdlp(state):
                log.info("New yt-dlp installed: restarting the worker to load it")
                break
            time.sleep(poll_seconds)
    log.info("Worker stopped")


if __name__ == "__main__":
    from app.logging_setup import setup_logging

    setup_logging("worker")
    run_forever()

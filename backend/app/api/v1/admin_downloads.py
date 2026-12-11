import logging
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import select

from app.api.deps import AdminDep, DbSession
from app.config import get_settings
from app.models import Category, DownloadJob, JobStatus, Video
from app.schemas import DownloadsIn, JobOut, PreviewIn, PreviewItemOut, PreviewOut
from app.services import downloader
from app.services.downloader import DownloadError, parse_youtube_id, watch_url

log = logging.getLogger("yvm.api")

router = APIRouter(prefix="/admin", tags=["admin: downloads"])


def check_category_ids(session, ids: list[int]) -> list[int]:
    ids = sorted(set(ids))
    if ids:
        found = set(session.scalars(select(Category.id).where(Category.id.in_(ids))))
        missing = [i for i in ids if i not in found]
        if missing:
            raise HTTPException(422, detail={"code": "unknown_categories", "ids": missing})
    return ids


@router.post("/preview", response_model=PreviewOut, summary="Read video or playlist info without downloading")
def preview(body: PreviewIn, _: AdminDep, session: DbSession):
    try:
        result = downloader.preview(body.url, cookies_file=get_settings().data_dir / "cookies.txt")
    except DownloadError as exc:
        log.warning("Preview failed for %s: %s", body.url, exc)
        raise HTTPException(422, detail={"code": "preview_failed", "message": str(exc)}) from None
    ids = [i.youtube_id for i in result.items]
    in_library = set(session.scalars(select(Video.youtube_id).where(Video.youtube_id.in_(ids)))) if ids else set()
    return PreviewOut(
        kind=result.kind,
        title=result.title,
        items=[PreviewItemOut(**vars(i), in_library=i.youtube_id in in_library) for i in result.items],
    )


@router.post("/downloads", response_model=list[JobOut], status_code=status.HTTP_201_CREATED)
def create_downloads(body: DownloadsIn, _: AdminDep, session: DbSession):
    parsed = [(item, parse_youtube_id(item)) for item in body.items]
    bad = [item for item, yid in parsed if yid is None]
    if bad:
        raise HTTPException(422, detail={"code": "invalid_items", "items": bad})
    category_ids = check_category_ids(session, body.category_ids)

    jobs: list[DownloadJob] = []
    seen: set[str] = set()
    for _, yid in parsed:
        if yid in seen:
            continue
        seen.add(yid)
        active = session.scalar(
            select(DownloadJob).where(
                DownloadJob.youtube_id == yid, DownloadJob.status.in_([JobStatus.QUEUED, JobStatus.RUNNING])
            )
        )
        if active is not None:
            active.category_ids = sorted(set(active.category_ids or []) | set(category_ids))
            jobs.append(active)
            continue
        title = (body.titles.get(yid) or "")[:500] or None
        job = DownloadJob(
            url=watch_url(yid), youtube_id=yid, title=title, category_ids=category_ids, requested_quality=body.quality
        )
        session.add(job)
        jobs.append(job)
    session.commit()
    return jobs


@router.get("/downloads", response_model=list[JobOut])
def list_downloads(
    _: AdminDep,
    session: DbSession,
    status_filter: Annotated[JobStatus | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
):
    stmt = select(DownloadJob).order_by(DownloadJob.created_at.desc(), DownloadJob.id.desc()).limit(limit)
    if status_filter is not None:
        stmt = stmt.where(DownloadJob.status == status_filter)
    return list(session.scalars(stmt))


def _job(session, job_id: int) -> DownloadJob:
    job = session.get(DownloadJob, job_id)
    if job is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="job_not_found")
    return job


@router.post("/downloads/{job_id}/retry", response_model=JobOut)
def retry_download(job_id: int, _: AdminDep, session: DbSession):
    job = _job(session, job_id)
    if job.status is not JobStatus.FAILED:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="only_failed_jobs_can_retry")
    job.status, job.error, job.progress, job.finished_at = JobStatus.QUEUED, None, 0.0, None
    session.commit()
    return job


@router.delete("/downloads/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_download(job_id: int, _: AdminDep, session: DbSession):
    job = _job(session, job_id)
    if job.status is JobStatus.RUNNING:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="job_is_running")
    session.delete(job)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)

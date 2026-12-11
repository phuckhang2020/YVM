from sqlalchemy.orm import Session

from app import worker
from app.models import Category, DownloadJob, JobStatus, Video
from app.models.settings import MIN_FREE_GB
from app.services.app_settings import set_value
from tests.fakes import FakeDownloader

YID = "dQw4w9WgXcQ"


def _job(s: Session, url=f"https://youtu.be/{YID}", **kw) -> DownloadJob:
    job = DownloadJob(url=url, **kw)
    s.add(job)
    s.commit()
    return job


def test_successful_job_creates_video_with_categories(settings, migrated_db):
    fake = FakeDownloader()
    with Session(migrated_db, expire_on_commit=False) as s:
        cat = Category(name="Khoa học", slug="khoa-hoc")
        s.add(cat)
        s.commit()
        job = _job(s, category_ids=[cat.id], requested_quality=480)

    assert worker.run_once(fake) is True
    assert fake.calls == [(YID, 480)]

    with Session(migrated_db, expire_on_commit=False) as s:
        job = s.get(DownloadJob, job.id)
        assert job.status is JobStatus.DONE and job.progress == 1.0 and job.finished_at
        video = s.get(Video, job.video_id)
        assert video.youtube_id == YID
        assert video.search_text == "kham pha dai duong kenh khoa hoc"
        assert [c.slug for c in video.categories] == ["khoa-hoc"]
    assert (settings.videos_dir / YID / "video.mp4").is_file()


def test_uses_default_quality_from_settings(migrated_db):
    fake = FakeDownloader()
    with Session(migrated_db, expire_on_commit=False) as s:
        set_value(s, "default_quality", "1080")
        s.commit()
        _job(s)
    worker.run_once(fake)
    assert fake.calls[0][1] == 1080


def test_no_job_returns_false(migrated_db):
    assert worker.run_once(FakeDownloader()) is False


def test_failed_download_is_recorded(migrated_db):
    with Session(migrated_db, expire_on_commit=False) as s:
        job = _job(s)
    worker.run_once(FakeDownloader(fail_with="HTTP 403"))
    with Session(migrated_db, expire_on_commit=False) as s:
        job = s.get(DownloadJob, job.id)
        assert job.status is JobStatus.FAILED and "403" in job.error


def test_invalid_url_fails(migrated_db):
    with Session(migrated_db, expire_on_commit=False) as s:
        job = _job(s, url="https://example.com/nope")
    fake = FakeDownloader()
    worker.run_once(fake)
    assert fake.calls == []
    with Session(migrated_db, expire_on_commit=False) as s:
        assert s.get(DownloadJob, job.id).status is JobStatus.FAILED


def test_low_disk_space_stops_download(migrated_db):
    with Session(migrated_db, expire_on_commit=False) as s:
        set_value(s, MIN_FREE_GB, str(10**9))  # impossible amount
        s.commit()
        job = _job(s)
    fake = FakeDownloader()
    worker.run_once(fake)
    assert fake.calls == []
    with Session(migrated_db, expire_on_commit=False) as s:
        assert "GB" in s.get(DownloadJob, job.id).error


def test_existing_video_only_adds_categories(settings, migrated_db):
    fake = FakeDownloader()
    with Session(migrated_db, expire_on_commit=False) as s:
        a, b = Category(name="A", slug="a"), Category(name="B", slug="b")
        s.add_all([a, b])
        s.commit()
        _job(s, category_ids=[a.id])
    worker.run_once(fake)
    with Session(migrated_db, expire_on_commit=False) as s:
        _job(s, category_ids=[b.id])
    worker.run_once(fake)
    assert len(fake.calls) == 1  # second job did not download again
    with Session(migrated_db, expire_on_commit=False) as s:
        v = s.query(Video).one()
        assert sorted(c.slug for c in v.categories) == ["a", "b"]


def test_recover_stale_jobs_and_order(migrated_db):
    with Session(migrated_db, expire_on_commit=False) as s:
        first = _job(s, url="https://youtu.be/aaaaaaaaaaa", status=JobStatus.RUNNING)
        second = _job(s, url="https://youtu.be/bbbbbbbbbbb")
        assert worker.recover_stale_jobs(s) == 1
        claimed = worker.claim_next_job(s)
        assert claimed.id == first.id and claimed.status is JobStatus.RUNNING
        assert worker.claim_next_job(s).id == second.id
        assert worker.claim_next_job(s) is None

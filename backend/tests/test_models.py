import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Category, DownloadJob, JobStatus, Profile, Video, VideoStatus, WatchProgress


def _video(youtube_id="abc123", **kw):
    return Video(youtube_id=youtube_id, title=kw.pop("title", "Test video"), **kw)


def test_defaults(migrated_db):
    with Session(migrated_db) as s:
        v = _video()
        job = DownloadJob(url="https://youtu.be/abc123")
        s.add_all([v, job])
        s.commit()
        assert v.status is VideoStatus.READY
        assert v.hidden is False
        assert v.added_at is not None
        assert job.status is JobStatus.QUEUED
        assert job.category_ids == []
        assert job.progress == 0.0


def test_youtube_id_is_unique(migrated_db):
    with Session(migrated_db) as s:
        s.add_all([_video("dup"), _video("dup")])
        with pytest.raises(IntegrityError):
            s.commit()


def test_categories_and_profiles(migrated_db):
    with Session(migrated_db) as s:
        learn = Category(name="Học tập", slug="hoc-tap")
        cartoon = Category(name="Hoạt hình", slug="hoat-hinh")
        v = _video(categories=[learn, cartoon])
        kid = Profile(name="Bé A", categories=[cartoon])
        s.add_all([v, kid])
        s.commit()
        assert {c.slug for c in s.get(Video, v.id).categories} == {"hoc-tap", "hoat-hinh"}
        assert [c.slug for c in s.get(Profile, kid.id).categories] == ["hoat-hinh"]


def test_deleting_video_cascades(migrated_db):
    with Session(migrated_db) as s:
        cat = Category(name="Khoa học", slug="khoa-hoc")
        v = _video(categories=[cat])
        kid = Profile(name="Bé B")
        s.add_all([v, kid])
        s.flush()
        s.add(WatchProgress(profile_id=kid.id, video_id=v.id, position_sec=42))
        job = DownloadJob(url="u", video_id=v.id, status=JobStatus.DONE)
        s.add(job)
        s.commit()

        s.delete(v)
        s.commit()
        s.expire_all()

        assert s.scalars(select(WatchProgress)).all() == []
        assert s.get(Category, cat.id) is not None  # category stays
        assert s.get(DownloadJob, job.id).video_id is None  # job history stays


def test_datetimes_come_back_as_utc(migrated_db):
    with Session(migrated_db) as s:
        s.add(_video("tz"))
        s.commit()
    with Session(migrated_db) as s:
        v = s.scalar(select(Video).where(Video.youtube_id == "tz"))
        assert v.added_at.tzinfo is not None and v.added_at.utcoffset().total_seconds() == 0

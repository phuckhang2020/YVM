"""Seed a throwaway YVM server for the iPhone UI tests (run from backend/, env vars already set).

Usage: python ../ios/ci/seed_server.py ../ios/ci/sample.mp4 ../ios/ci/thumb.jpg

Creates one category, one 150 s video, a parent profile "Mẹ Test" with a 6-digit PIN and a child
profile "Bé Test" allowed 1 minute a day (weekdays and weekends), so the test can check the PIN dots
and that the watch-time limit stops the video.
"""

import shutil
import sys
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy.orm import Session

from app import db
from app.bootstrap import run_bootstrap
from app.config import get_settings
from app.models import Category, Profile, Video, VideoStatus
from app.services.security import hash_secret
from app.services.text import normalize_search

sample, thumb = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
settings = get_settings()
settings.ensure_dirs()
cfg = Config(str(Path("alembic.ini").resolve()))
cfg.set_main_option("script_location", str(Path("alembic").resolve()))
command.upgrade(cfg, "head")
db.init_engine(settings.database_url)
run_bootstrap(settings)

youtube_id = "ci000000001"
folder = settings.media_dir / "videos" / youtube_id
folder.mkdir(parents=True, exist_ok=True)
shutil.copy(sample, folder / "video.mp4")
shutil.copy(thumb, folder / "thumb.jpg")

with Session(db.get_engine()) as s:
    cat = Category(name="Thử nghiệm", slug="thu-nghiem", color="#48dbfb", sort_order=0)
    s.add(cat)
    s.flush()
    title = "Video thử nghiệm"
    s.add(
        Video(
            youtube_id=youtube_id,
            title=title,
            channel_name="Kênh CI",
            duration_sec=150,
            width=192,
            height=108,
            filesize=sample.stat().st_size,
            search_text=normalize_search(title, "Kênh CI"),
            status=VideoStatus.READY,
            categories=[cat],
        )
    )
    s.add(Profile(name="Mẹ Test", avatar="👩", all_categories=True, pin_hash=hash_secret("123456"), pin_length=6))
    s.add(Profile(name="Bé Test", avatar="🐰", categories=[cat], limit_weekday_min=1, limit_weekend_min=1))
    s.commit()
print("seeded")

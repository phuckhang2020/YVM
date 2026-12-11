"""Database copy, backup and the one-time move of an old database into the DB folder."""

from __future__ import annotations

import logging
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from app.config import Settings, get_settings

log = logging.getLogger("yvm.maintenance")

BACKUP_KEEP = 14
BACKUP_EVERY_HOURS = 24


def copy_database(src: Path, dest: Path) -> None:
    """Consistent copy using SQLite's online backup API (safe while the DB is in use)."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".tmp")
    tmp.unlink(missing_ok=True)
    with sqlite3.connect(src) as source, sqlite3.connect(tmp) as target:
        source.backup(target)
    tmp.replace(dest)


def move_legacy_database(settings: Settings | None = None) -> bool:
    """If the DB folder is new and the old data folder still has yvm.db, copy it over once.

    The old file is renamed to yvm.db.moved-to-docker so it is never used again by mistake.
    """
    settings = settings or get_settings()
    if not settings.db_dir:
        return False
    old = settings.data_dir / "yvm.db"
    new = settings.database_path
    if new.exists() or not old.exists() or old.resolve() == new.resolve():
        return False
    copy_database(old, new)
    old.rename(old.with_name("yvm.db.moved-to-docker"))
    for suffix in ("-wal", "-shm"):
        old.with_name("yvm.db" + suffix).unlink(missing_ok=True)
    log.info("Moved database %s -> %s", old, new)
    return True


def backup_if_due(settings: Settings | None = None, now: datetime | None = None) -> Path | None:
    """Daily backup to data/backups/yvm-YYYYMMDD-HHMM.db, keeping the newest BACKUP_KEEP files."""
    settings = settings or get_settings()
    db = settings.database_path
    if not db.exists():
        return None
    now = now or datetime.now(UTC)
    folder = settings.backups_dir
    existing = sorted(folder.glob("yvm-*.db")) if folder.exists() else []
    if existing:
        newest = datetime.fromtimestamp(existing[-1].stat().st_mtime, UTC)
        if (now - newest).total_seconds() < BACKUP_EVERY_HOURS * 3600:
            return None
    dest = folder / f"yvm-{now:%Y%m%d-%H%M}.db"
    copy_database(db, dest)
    for stale in sorted(folder.glob("yvm-*.db"))[:-BACKUP_KEEP]:
        stale.unlink(missing_ok=True)
    log.info("Database backup written: %s", dest)
    return dest

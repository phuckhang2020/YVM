import sqlite3
from datetime import UTC, datetime, timedelta

from app.config import Settings
from app.maintenance import BACKUP_KEEP, backup_if_due, move_legacy_database


def _db(path, rows=1):
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as c:
        c.execute("create table if not exists t (x)")
        c.executemany("insert into t values (?)", [(i,) for i in range(rows)])


def _count(path):
    with sqlite3.connect(path) as c:
        return c.execute("select count(*) from t").fetchone()[0]


def test_move_legacy_database_once(tmp_path):
    s = Settings(data_dir=tmp_path / "data", db_dir=tmp_path / "db", media_dir=tmp_path / "m")
    _db(s.data_dir / "yvm.db", rows=5)
    assert move_legacy_database(s) is True
    assert _count(s.database_path) == 5
    assert not (s.data_dir / "yvm.db").exists()
    assert (s.data_dir / "yvm.db.moved-to-docker").exists()
    assert move_legacy_database(s) is False  # never twice


def test_no_move_without_db_dir_or_when_target_exists(tmp_path):
    s = Settings(data_dir=tmp_path / "data", media_dir=tmp_path / "m")
    _db(s.data_dir / "yvm.db")
    assert move_legacy_database(s) is False
    s2 = Settings(data_dir=tmp_path / "data", db_dir=tmp_path / "db", media_dir=tmp_path / "m")
    _db(s2.database_path, rows=2)
    assert move_legacy_database(s2) is False
    assert _count(s2.database_path) == 2 and (s.data_dir / "yvm.db").exists()


def test_daily_backup_and_rotation(tmp_path):
    s = Settings(data_dir=tmp_path / "data", db_dir=tmp_path / "db", media_dir=tmp_path / "m")
    _db(s.database_path, rows=3)
    t0 = datetime(2026, 1, 1, tzinfo=UTC)
    first = backup_if_due(s, now=t0)
    assert first and _count(first) == 3
    assert backup_if_due(s, now=t0 + timedelta(hours=1)) is None  # not due yet
    import os

    for day in range(1, 20):
        now = t0 + timedelta(days=day)
        newest = sorted(s.backups_dir.glob("yvm-*.db"))[-1]
        os.utime(newest, (now.timestamp() - 86400, now.timestamp() - 86400))
        assert backup_if_due(s, now=now) is not None
    assert len(list(s.backups_dir.glob("yvm-*.db"))) == BACKUP_KEEP

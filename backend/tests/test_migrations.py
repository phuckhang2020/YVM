from alembic import command
from sqlalchemy import inspect, text

from app.db import current_revision
from tests.conftest import alembic_config

EXPECTED_TABLES = {
    "videos",
    "categories",
    "video_categories",
    "profiles",
    "profile_categories",
    "watch_progress",
    "download_jobs",
    "settings",
}


def test_upgrade_creates_all_tables(migrated_db):
    tables = set(inspect(migrated_db).get_table_names())
    assert EXPECTED_TABLES <= tables
    assert current_revision(migrated_db) == "0005"


def test_sqlite_pragmas(migrated_db):
    with migrated_db.connect() as conn:
        assert conn.execute(text("PRAGMA journal_mode")).scalar() == "wal"
        assert conn.execute(text("PRAGMA foreign_keys")).scalar() == 1
        assert conn.execute(text("PRAGMA busy_timeout")).scalar() == 5000


def test_downgrade_then_upgrade_again(settings, migrated_db):
    cfg = alembic_config(settings.database_url)
    command.downgrade(cfg, "base")
    assert not EXPECTED_TABLES & set(inspect(migrated_db).get_table_names())
    command.upgrade(cfg, "head")
    assert EXPECTED_TABLES <= set(inspect(migrated_db).get_table_names())


def test_models_match_migrations(settings, migrated_db):
    """Fails if someone changes a model without adding a migration."""
    command.check(alembic_config(settings.database_url))


def test_empty_database_has_no_revision(empty_db):
    assert current_revision(empty_db) is None

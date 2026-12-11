"""Every test gets its own temporary data/media folders and a migrated database."""

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from app import db
from app.config import Settings, get_settings

BACKEND_DIR = Path(__file__).resolve().parents[1]


def alembic_config(url: str) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url)
    return cfg


@pytest.fixture
def settings(tmp_path, monkeypatch) -> Settings:
    monkeypatch.setenv("YVM_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("YVM_MEDIA_DIR", str(tmp_path / "media"))
    monkeypatch.setenv("YVM_SECRET_KEY", "test-secret-key-that-is-long-enough-for-hs256")
    monkeypatch.setenv("YVM_ADMIN_PASSWORD_INITIAL", "parent-pass")
    monkeypatch.setenv("YVM_WEB_DIR", str(tmp_path / "no-web"))
    get_settings.cache_clear()
    s = get_settings()
    s.ensure_dirs()
    yield s
    get_settings.cache_clear()


@pytest.fixture
def empty_db(settings):
    """Engine pointed at a fresh database file with no tables."""
    engine = db.init_engine(settings.database_url)
    yield engine
    engine.dispose()


@pytest.fixture
def migrated_db(settings, empty_db):
    command.upgrade(alembic_config(settings.database_url), "head")
    return empty_db


@pytest.fixture
def client(migrated_db):
    from app.main import create_app

    with TestClient(create_app()) as c:
        yield c


@pytest.fixture(autouse=True)
def _reset_login_throttle():
    from app.services.security import login_throttle

    login_throttle.reset()
    yield
    login_throttle.reset()

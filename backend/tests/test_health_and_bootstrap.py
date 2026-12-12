from sqlalchemy.orm import Session

from app.bootstrap import run_bootstrap
from app.models import AppSetting
from app.models.settings import ADMIN_PASSWORD_HASH, DEFAULT_QUALITY, MIN_FREE_GB
from app.services.security import verify_secret


def test_health_ok(client):
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["database"] == {"ok": True, "revision": "0005", "error": None}
    assert body["app_version"]
    assert body["yt_dlp_version"]


def test_health_degraded_without_schema(empty_db):
    from fastapi.testclient import TestClient

    from app.main import create_app

    with TestClient(create_app()) as c:
        body = c.get("/api/v1/health").json()
    assert body["status"] == "degraded"
    assert body["database"]["ok"] is False


def test_openapi_available(client):
    assert client.get("/openapi.json").status_code == 200


def test_startup_creates_admin_password_and_defaults(client, migrated_db):
    with Session(migrated_db) as s:
        stored = s.get(AppSetting, ADMIN_PASSWORD_HASH).value
        assert stored != "parent-pass"
        assert verify_secret(stored, "parent-pass")
        assert not verify_secret(stored, "wrong")
        assert s.get(AppSetting, DEFAULT_QUALITY).value == "720"
        assert s.get(AppSetting, MIN_FREE_GB).value == "30"


def test_bootstrap_never_overwrites(settings, migrated_db, monkeypatch):
    run_bootstrap(settings)
    with Session(migrated_db) as s:
        first = s.get(AppSetting, ADMIN_PASSWORD_HASH).value

    changed = settings.model_copy(update={"admin_password_initial": "another", "default_quality": 1080})
    created = run_bootstrap(changed)
    assert not any(created.values())
    with Session(migrated_db) as s:
        assert s.get(AppSetting, ADMIN_PASSWORD_HASH).value == first
        assert s.get(AppSetting, DEFAULT_QUALITY).value == "720"


def test_bootstrap_skips_when_no_schema(settings, empty_db):
    assert run_bootstrap(settings) == {}

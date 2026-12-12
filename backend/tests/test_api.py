"""End-to-end API tests: admin adds content, worker downloads (fake), kids watch."""

import pytest
from sqlalchemy.orm import Session

from app import worker
from app.models import DownloadJob, JobStatus
from app.services import downloader as dl
from app.services.downloader import PreviewItem, PreviewResult
from tests.fakes import FakeDownloader

A, B, C = "aaaaaaaaaaa", "bbbbbbbbbbb", "ccccccccccc"


def bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def admin(client):
    r = client.post("/api/v1/auth/admin", json={"password": "parent-pass"})
    assert r.status_code == 200, r.text
    return bearer(r.json()["access_token"])


def _download(client, admin, migrated_db, ids, category_ids, titles=None):
    r = client.post("/api/v1/admin/downloads", json={"items": ids, "category_ids": category_ids}, headers=admin)
    assert r.status_code == 201, r.text
    for yid in ids:
        fake = FakeDownloader(title=(titles or {}).get(yid, f"Video {yid}"))
        assert worker.run_once(fake)


@pytest.fixture
def library(client, admin, migrated_db):
    """Two categories, three videos, two kids. Kid1 sees 'hoat-hinh' only, kid2 has a PIN and sees 'khoa-hoc'."""
    cat = lambda name: client.post("/api/v1/admin/categories", json={"name": name}, headers=admin).json()  # noqa: E731
    cartoon, science = cat("Hoạt hình"), cat("Khoa học")
    assert cartoon["slug"] == "hoat-hinh"
    _download(client, admin, migrated_db, [A], [cartoon["id"]], {A: "Chú mèo Đi học"})
    _download(client, admin, migrated_db, [B], [science["id"]], {B: "Khám phá Vũ trụ"})
    _download(client, admin, migrated_db, [C], [cartoon["id"], science["id"]], {C: "Cầu vồng"})
    kid1 = client.post("/api/v1/admin/profiles", json={"name": "Bé Na", "category_ids": [cartoon["id"]]}, headers=admin)
    kid2 = client.post(
        "/api/v1/admin/profiles", json={"name": "Bé Bin", "pin": "1234", "category_ids": [science["id"]]}, headers=admin
    )
    assert kid1.status_code == kid2.status_code == 201
    return {"cartoon": cartoon, "science": science, "kid1": kid1.json(), "kid2": kid2.json()}


def kid_login(client, profile_id, pin=None):
    r = client.post(f"/api/v1/auth/profile/{profile_id}", json={"pin": pin})
    return r


def kid_headers(client, profile_id, pin=None):
    r = kid_login(client, profile_id, pin)
    assert r.status_code == 200, r.text
    return bearer(r.json()["access_token"])


def video_id(client, admin, youtube_id):
    items = client.get("/api/v1/admin/videos", headers=admin).json()["items"]
    return next(v["id"] for v in items if v["youtube_id"] == youtube_id)


# ------------------------------------------------------------------- auth


def test_admin_login_wrong_password(client):
    assert client.post("/api/v1/auth/admin", json={"password": "nope"}).status_code == 401


def test_admin_login_throttled(client):
    for _ in range(5):
        client.post("/api/v1/auth/admin", json={"password": "nope"})
    r = client.post("/api/v1/auth/admin", json={"password": "parent-pass"})
    assert r.status_code == 429


def test_requires_token(client):
    assert client.get("/api/v1/me/videos").status_code == 401
    assert client.get("/api/v1/admin/videos").status_code == 401
    assert client.get("/api/v1/admin/videos", headers=bearer("garbage")).status_code == 401


def test_profiles_public_list_and_pin(client, library):
    profiles = client.get("/api/v1/profiles").json()
    assert [(p["name"], p["has_pin"]) for p in profiles] == [("Bé Na", False), ("Bé Bin", True)]
    kid2 = library["kid2"]["id"]
    assert kid_login(client, kid2).status_code == 401
    assert kid_login(client, kid2, "9999").status_code == 401
    assert kid_login(client, kid2, "1234").status_code == 200


def test_kid_token_cannot_use_admin(client, library):
    h = kid_headers(client, library["kid1"]["id"])
    assert client.get("/api/v1/admin/videos", headers=h).status_code == 403
    assert client.post("/api/v1/admin/downloads", json={"items": [A]}, headers=h).status_code == 403


def test_admin_token_cannot_use_kid_endpoints(client, admin):
    assert client.get("/api/v1/me/videos", headers=admin).status_code == 403


def test_password_change_revokes_old_admin_tokens(client, admin):
    r = client.post(
        "/api/v1/admin/password", json={"current_password": "parent-pass", "new_password": "new-pass-123"}, headers=admin
    )
    assert r.status_code == 204
    assert client.get("/api/v1/admin/system", headers=admin).status_code == 401
    r = client.post("/api/v1/auth/admin", json={"password": "new-pass-123"})
    assert r.status_code == 200


# --------------------------------------------------------------- visibility


def test_kid_sees_only_assigned_categories(client, library, admin):
    h1 = kid_headers(client, library["kid1"]["id"])
    titles = {v["title"] for v in client.get("/api/v1/me/videos", headers=h1).json()["items"]}
    assert titles == {"Chú mèo Đi học", "Cầu vồng"}

    h2 = kid_headers(client, library["kid2"]["id"], "1234")
    titles = {v["title"] for v in client.get("/api/v1/me/videos", headers=h2).json()["items"]}
    assert titles == {"Khám phá Vũ trụ", "Cầu vồng"}

    cats = client.get("/api/v1/me/categories", headers=h1).json()
    assert [(c["slug"], c["video_count"]) for c in cats] == [("hoat-hinh", 2)]

    hidden_vid = video_id(client, admin, B)
    assert client.get(f"/api/v1/me/videos/{hidden_vid}", headers=h1).status_code == 404


def test_hidden_video_disappears_for_kids(client, library, admin):
    vid = video_id(client, admin, A)
    assert client.patch(f"/api/v1/admin/videos/{vid}", json={"hidden": True}, headers=admin).status_code == 200
    h1 = kid_headers(client, library["kid1"]["id"])
    titles = {v["title"] for v in client.get("/api/v1/me/videos", headers=h1).json()["items"]}
    assert titles == {"Cầu vồng"}


def test_search_ignores_diacritics_and_filters_category(client, library):
    h2 = kid_headers(client, library["kid2"]["id"], "1234")
    r = client.get("/api/v1/me/videos", params={"q": "vu tru"}, headers=h2).json()
    assert [v["title"] for v in r["items"]] == ["Khám phá Vũ trụ"]
    r = client.get("/api/v1/me/videos", params={"q": "MÈO"}, headers=h2).json()
    assert r["total"] == 0  # exists, but not in kid2's categories
    r = client.get("/api/v1/me/videos", params={"category_id": library["science"]["id"], "page_size": 1}, headers=h2)
    body = r.json()
    assert body["total"] == 2 and len(body["items"]) == 1


# -------------------------------------------------------------------- media


def test_stream_supports_range_and_media_token(client, library, admin):
    h1 = kid_headers(client, library["kid1"]["id"])
    vid = video_id(client, admin, A)
    detail = client.get(f"/api/v1/me/videos/{vid}", headers=h1).json()
    assert detail["stream_url"].startswith(f"/api/v1/media/{vid}/video?t=")

    full = client.get(detail["stream_url"])
    assert full.status_code == 200 and full.headers["content-type"] == "video/mp4"
    part = client.get(detail["stream_url"], headers={"Range": "bytes=0-99"})
    assert part.status_code == 206 and len(part.content) == 100
    assert part.headers["content-range"].startswith("bytes 0-99/")

    thumb = client.get(detail["thumb_url"])
    assert thumb.status_code == 200 and thumb.headers["content-type"] == "image/jpeg"


def test_media_token_rules(client, library, admin):
    h1 = kid_headers(client, library["kid1"]["id"])
    access = h1["Authorization"].split()[1]
    vid_a, vid_b = video_id(client, admin, A), video_id(client, admin, B)
    token = client.get(f"/api/v1/me/videos/{vid_a}", headers=h1).json()["stream_url"].split("t=")[1]
    # kid1's media token cannot open a video outside their categories
    assert client.get(f"/api/v1/media/{vid_b}/video", params={"t": token}).status_code == 404
    # an access token is not accepted as a media token
    assert client.get(f"/api/v1/media/{vid_a}/video", params={"t": access}).status_code == 401
    assert client.get(f"/api/v1/media/{vid_a}/video").status_code == 422


# ----------------------------------------------------------------- progress


def test_progress_continue_and_history(client, library, admin):
    h1 = kid_headers(client, library["kid1"]["id"])
    vid_a, vid_c = video_id(client, admin, A), video_id(client, admin, C)
    r = client.put(f"/api/v1/me/progress/{vid_a}", json={"position_sec": 30}, headers=h1)
    assert r.status_code == 200 and r.json()["completed"] is False
    r = client.put(f"/api/v1/me/progress/{vid_c}", json={"position_sec": 124}, headers=h1)  # duration 125
    assert r.json()["completed"] is True

    cont = client.get("/api/v1/me/continue", headers=h1).json()
    assert [v["id"] for v in cont["items"]] == [vid_a] and cont["items"][0]["position_sec"] == 30
    hist = client.get("/api/v1/me/history", headers=h1).json()
    assert hist["total"] == 2 and hist["items"][0]["id"] == vid_c

    vid_b = video_id(client, admin, B)
    assert client.put(f"/api/v1/me/progress/{vid_b}", json={"position_sec": 1}, headers=h1).status_code == 404


# ---------------------------------------------------------------- admin ops


def test_downloads_validation_and_dedupe(client, admin, library):
    r = client.post("/api/v1/admin/downloads", json={"items": ["not a url"]}, headers=admin)
    assert r.status_code == 422 and r.json()["detail"]["code"] == "invalid_items"
    r = client.post("/api/v1/admin/downloads", json={"items": ["ddddddddddd"], "category_ids": [999]}, headers=admin)
    assert r.json()["detail"]["code"] == "unknown_categories"
    r = client.post("/api/v1/admin/downloads", json={"items": ["ddddddddddd"], "quality": 999}, headers=admin)
    assert r.status_code == 422

    items = ["https://youtu.be/ddddddddddd", "ddddddddddd"]
    first = client.post("/api/v1/admin/downloads", json={"items": items}, headers=admin).json()
    assert len(first) == 1
    again = client.post("/api/v1/admin/downloads", json={"items": ["ddddddddddd"]}, headers=admin).json()
    assert again[0]["id"] == first[0]["id"]


def test_retry_and_delete_job(client, admin, migrated_db):
    job = client.post("/api/v1/admin/downloads", json={"items": [A]}, headers=admin).json()[0]
    worker.run_once(FakeDownloader(fail_with="boom"))
    jobs = client.get("/api/v1/admin/downloads", params={"status": "failed"}, headers=admin).json()
    assert [j["id"] for j in jobs] == [job["id"]] and jobs[0]["error"] == "boom"
    r = client.post(f"/api/v1/admin/downloads/{job['id']}/retry", headers=admin)
    assert r.json()["status"] == "queued"
    assert client.post(f"/api/v1/admin/downloads/{job['id']}/retry", headers=admin).status_code == 409
    with Session(migrated_db) as s:
        s.get(DownloadJob, job["id"]).status = JobStatus.RUNNING
        s.commit()
    assert client.delete(f"/api/v1/admin/downloads/{job['id']}", headers=admin).status_code == 409


def test_preview_marks_library_items(client, admin, library, monkeypatch):
    monkeypatch.setattr(
        dl,
        "preview",
        lambda url, cookies_file=None: PreviewResult(
            kind="playlist", title="L", items=[PreviewItem(youtube_id=A, title="x"), PreviewItem(youtube_id="eeeeeeeeeee", title="y")]
        ),
    )
    r = client.post("/api/v1/admin/preview", json={"url": "https://www.youtube.com/playlist?list=PL"}, headers=admin)
    assert [(i["youtube_id"], i["in_library"]) for i in r.json()["items"]] == [(A, True), ("eeeeeeeeeee", False)]


def test_edit_and_delete_video(client, admin, library, settings):
    vid = video_id(client, admin, A)
    r = client.patch(
        f"/api/v1/admin/videos/{vid}",
        json={"title": "Bạn Mèo", "category_ids": [library["science"]["id"]]},
        headers=admin,
    ).json()
    assert r["title"] == "Bạn Mèo" and [c["slug"] for c in r["categories"]] == ["khoa-hoc"]
    assert client.get("/api/v1/admin/videos", params={"q": "ban meo"}, headers=admin).json()["total"] == 1

    assert client.delete(f"/api/v1/admin/videos/{vid}", headers=admin).status_code == 204
    assert not (settings.videos_dir / A).exists()
    assert client.get(f"/api/v1/admin/videos/{vid}", headers=admin).status_code == 404


def test_categories_crud(client, admin):
    r = client.post("/api/v1/admin/categories", json={"name": "Âm nhạc", "icon": "music"}, headers=admin)
    cat = r.json()
    assert r.status_code == 201 and cat["slug"] == "am-nhac" and cat["video_count"] == 0
    assert client.post("/api/v1/admin/categories", json={"name": "Âm nhạc"}, headers=admin).status_code == 409
    r = client.patch(f"/api/v1/admin/categories/{cat['id']}", json={"sort_order": 5}, headers=admin)
    assert r.json()["sort_order"] == 5 and r.json()["icon"] == "music"
    assert client.delete(f"/api/v1/admin/categories/{cat['id']}", headers=admin).status_code == 204


def test_profile_update_pin_and_delete(client, admin, library):
    pid = library["kid1"]["id"]
    r = client.patch(f"/api/v1/admin/profiles/{pid}", json={"pin": "4321"}, headers=admin)
    assert r.json()["has_pin"] is True
    assert kid_login(client, pid, "4321").status_code == 200
    assert client.patch(f"/api/v1/admin/profiles/{pid}", json={"pin": "12"}, headers=admin).status_code == 422
    r = client.patch(f"/api/v1/admin/profiles/{pid}", json={"clear_pin": True, "category_ids": []}, headers=admin)
    assert r.json()["has_pin"] is False and r.json()["category_ids"] == []

    h = kid_headers(client, pid)
    assert client.delete(f"/api/v1/admin/profiles/{pid}", headers=admin).status_code == 204
    assert client.get("/api/v1/me", headers=h).status_code == 401


def test_system_and_settings(client, admin, library):
    sysinfo = client.get("/api/v1/admin/system", headers=admin).json()
    assert sysinfo["video_count"] == 3 and sysinfo["library_size_bytes"] == 3000
    assert sysinfo["jobs"] == {"queued": 0, "running": 0, "failed": 0}
    r = client.patch("/api/v1/admin/settings", json={"default_quality": 1080, "min_free_gb": 50}, headers=admin)
    body = r.json()
    assert (body["default_quality"], body["min_free_gb"], body["allowed_qualities"]) == (1080, 50, [360, 480, 720, 1080])
    assert client.patch("/api/v1/admin/settings", json={"default_quality": 777}, headers=admin).status_code == 422


def test_preview_error_is_422_not_500(client, admin, monkeypatch):
    def boom(url, cookies_file=None):
        raise dl.DownloadError("Sign in to confirm you're not a bot")

    monkeypatch.setattr(dl, "preview", boom)
    r = client.post("/api/v1/admin/preview", json={"url": "https://youtu.be/aaaaaaaaaaa"}, headers=admin)
    assert r.status_code == 422
    assert r.json()["detail"] == {"code": "preview_failed", "message": "Sign in to confirm you're not a bot"}


def test_unexpected_error_returns_json_500_and_is_logged(settings, migrated_db, monkeypatch):
    from fastapi.testclient import TestClient

    from app.api.v1 import admin_system
    from app.main import create_app

    monkeypatch.setattr(admin_system.shutil, "disk_usage", lambda p: (_ for _ in ()).throw(RuntimeError("disk gone")))
    with TestClient(create_app(), raise_server_exceptions=False) as c:
        token = c.post("/api/v1/auth/admin", json={"password": "parent-pass"}).json()["access_token"]
        r = c.get("/api/v1/admin/system", headers=bearer(token))
    assert r.status_code == 500 and r.json() == {"detail": "internal_error"}


# ------------------------------------------------------- family profiles


def test_adult_profile_sees_all_categories_including_new_ones(client, admin, library, migrated_db):
    r = client.post("/api/v1/admin/profiles", json={"name": "Bố", "all_categories": True}, headers=admin)
    assert r.status_code == 201 and r.json()["all_categories"] is True
    h = kid_headers(client, r.json()["id"])
    assert client.get("/api/v1/me/videos", headers=h).json()["total"] == 3

    music = client.post("/api/v1/admin/categories", json={"name": "Âm nhạc"}, headers=admin).json()
    _download(client, admin, migrated_db, ["fffffffffff"], [music["id"]])
    slugs = [c["slug"] for c in client.get("/api/v1/me/categories", headers=h).json()]
    assert "am-nhac" in slugs
    assert client.get("/api/v1/me/videos", headers=h).json()["total"] == 4

    # hidden videos stay hidden even for adults
    vid = video_id(client, admin, A)
    client.patch(f"/api/v1/admin/videos/{vid}", json={"hidden": True}, headers=admin)
    assert client.get("/api/v1/me/videos", headers=h).json()["total"] == 3


def test_me_and_autoplay_preference(client, admin, library):
    pid = library["kid1"]["id"]
    h = kid_headers(client, pid)
    me = client.get("/api/v1/me", headers=h).json()
    assert me["autoplay_next"] is False and me["all_categories"] is False

    r = client.patch("/api/v1/me/preferences", json={"autoplay_next": True}, headers=h)
    assert r.json()["autoplay_next"] is True
    admin_view = next(p for p in client.get("/api/v1/admin/profiles", headers=admin).json() if p["id"] == pid)
    assert admin_view["autoplay_next"] is True

    client.patch(f"/api/v1/admin/profiles/{pid}", json={"autoplay_next": False}, headers=admin)
    assert client.get("/api/v1/me", headers=h).json()["autoplay_next"] is False
    assert client.patch("/api/v1/me/preferences", json={"autoplay_next": True}, headers=admin).status_code == 403


def test_next_video_follows_list_and_stops_at_end(client, admin, library):
    """Cartoon list for kid1, newest first: C, A. After C comes A; after A comes nothing."""
    h1 = kid_headers(client, library["kid1"]["id"])
    cartoon = library["cartoon"]["id"]
    order = [v["id"] for v in client.get("/api/v1/me/videos", params={"category_id": cartoon}, headers=h1).json()["items"]]
    vid_a, vid_c = video_id(client, admin, A), video_id(client, admin, C)
    assert order == [vid_c, vid_a]

    nxt = client.get(f"/api/v1/me/videos/{vid_c}/next", params={"category_id": cartoon}, headers=h1).json()["next"]
    assert nxt["id"] == vid_a and nxt["thumb_url"].startswith(f"/api/v1/media/{vid_a}/thumb?t=")
    end = client.get(f"/api/v1/me/videos/{vid_a}/next", params={"category_id": cartoon}, headers=h1).json()
    assert end == {"next": None}


def test_next_video_never_leaves_allowed_categories(client, admin, library):
    """C is in both categories. kid1 asking for 'science' (not allowed) falls back to cartoon."""
    h1 = kid_headers(client, library["kid1"]["id"])
    vid_a, vid_c = video_id(client, admin, A), video_id(client, admin, C)
    r = client.get(f"/api/v1/me/videos/{vid_c}/next", params={"category_id": library["science"]["id"]}, headers=h1)
    assert r.json()["next"]["id"] == vid_a  # B (science only) is never offered to kid1
    vid_b = video_id(client, admin, B)
    assert client.get(f"/api/v1/me/videos/{vid_b}/next", headers=h1).status_code == 404


def test_job_title_from_preview_then_from_download(client, admin, migrated_db):
    r = client.post(
        "/api/v1/admin/downloads",
        json={"items": [A], "titles": {A: "Tiêu đề từ xem trước"}},
        headers=admin,
    ).json()
    assert r[0]["title"] == "Tiêu đề từ xem trước"
    worker.run_once(FakeDownloader(title="Tiêu đề thật"))
    job = client.get("/api/v1/admin/downloads", headers=admin).json()[0]
    assert job["title"] == "Tiêu đề thật" and job["status"] == "done"


def test_admin_media_links_work_and_expire_with_password(client, admin, library):
    """Regression: admin media tokens used to miss the password version and were always rejected."""
    v = client.get("/api/v1/admin/videos", headers=admin).json()["items"][0]
    assert client.get(v["thumb_url"]).status_code == 200
    assert client.get(v["stream_url"], headers={"Range": "bytes=0-9"}).status_code == 206
    # admin may open hidden videos too
    client.patch(f"/api/v1/admin/videos/{v['id']}", json={"hidden": True}, headers=admin)
    assert client.get(v["thumb_url"]).status_code == 200
    client.post("/api/v1/admin/password", json={"current_password": "parent-pass", "new_password": "new-pass-123"}, headers=admin)
    assert client.get(v["thumb_url"]).status_code == 401


def test_public_config_and_language_setting(client, admin):
    config = client.get("/api/v1/config").json()
    assert config.items() >= {"language": "vi", "timezone": "Asia/Ho_Chi_Minh", "app_version": "0.1.0"}.items()
    r = client.patch("/api/v1/admin/settings", json={"language": "en", "timezone": "Europe/Berlin"}, headers=admin)
    assert r.status_code == 200 and r.json()["language"] == "en" and r.json()["timezone"] == "Europe/Berlin"
    assert client.get("/api/v1/config").json()["language"] == "en"
    assert client.patch("/api/v1/admin/settings", json={"language": "fr"}, headers=admin).status_code == 422
    bad = client.patch("/api/v1/admin/settings", json={"timezone": "Mars/Base"}, headers=admin)
    assert bad.status_code == 422 and bad.json()["detail"]["code"] == "invalid_timezone"

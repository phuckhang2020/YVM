"""Phases 11-14: playlists, screen time, offline check, followed channels, yt-dlp updates."""

from datetime import UTC, datetime, time
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Channel, ChannelItem, DownloadJob, ItemStatus
from app.models.settings import YTDLP_AUTO_UPDATE, YTDLP_LAST_RESULT, YTDLP_UPDATE_REQUESTED
from app.services import app_settings, channels, screen_time, ytdlp_update
from app.services.downloader import ChannelEntry, ChannelFeed, channel_videos_url
from tests.test_api import A, B, C, admin, kid_headers, library  # noqa: F401 - fixtures

VN = ZoneInfo("Asia/Ho_Chi_Minh")


def ids(page) -> list[int]:
    return [v["id"] for v in page["items"]]


def video_id(client, admin, youtube_id):
    items = client.get("/api/v1/admin/videos", params={"q": ""}, headers=admin).json()["items"]
    return next(v["id"] for v in items if v["youtube_id"] == youtube_id)


@pytest.fixture
def at(monkeypatch):
    """Freeze 'now' for screen time: at(2026, 12, 14, 10, 0) is a Monday 10:00 in Vietnam."""

    def set_now(*args):
        fixed = datetime(*args, tzinfo=VN)
        monkeypatch.setattr(screen_time, "now_local", lambda session, now=None: fixed)

    set_now(2026, 12, 14, 10, 0)
    return set_now


# ------------------------------------------------------------------ playlists


def test_switched_off_category_hides_videos_everywhere(client, admin, library):
    """A category that is off for a profile hides its videos even in an assigned playlist,
    in history and in continue watching."""
    kid2 = library["kid2"]  # sees science: B and C, not A
    vid = {y: video_id(client, admin, y) for y in (A, B, C)}
    h = kid_headers(client, kid2["id"], "1234")
    for v in (B, C):
        r = client.put(f"/api/v1/me/progress/{vid[v]}", json={"position_sec": 5, "duration_sec": 100}, headers=h)
        assert r.status_code in (200, 204), r.text
    assert set(ids(client.get("/api/v1/me/history", headers=h).json())) == {vid[B], vid[C]}

    # A (cartoon only) in a playlist assigned to kid2: still hidden, cartoons are off for kid2
    pl = client.post(
        "/api/v1/admin/playlists",
        json={"name": "Mix", "video_ids": [vid[A], vid[B]], "profile_ids": [kid2["id"]]},
        headers=admin,
    ).json()
    assert ids(client.get(f"/api/v1/me/playlists/{pl['id']}", headers=h).json()) == [vid[B]]
    assert client.get(f"/api/v1/me/videos/{vid[A]}", headers=h).status_code == 404

    # switch science off and cartoons on: B disappears from history, continue and the playlist
    client.patch(f"/api/v1/admin/profiles/{kid2['id']}", json={"category_ids": [library["cartoon"]["id"]], "allow_offline": True}, headers=admin)
    assert ids(client.get("/api/v1/me/history", headers=h).json()) == [vid[C]]
    assert ids(client.get("/api/v1/me/continue", headers=h).json()) == [vid[C]]
    assert ids(client.get(f"/api/v1/me/playlists/{pl['id']}", headers=h).json()) == [vid[A]]
    assert client.get(f"/api/v1/me/videos/{vid[B]}", headers=h).status_code == 404
    r = client.post("/api/v1/me/offline/check", json={"video_ids": [vid[B], vid[C]]}, headers=h)
    assert r.status_code == 200 and vid[B] in r.json()["revoked"] and vid[C] not in r.json()["revoked"]


def test_mix_starts_with_video_then_same_category_then_rest(client, admin, library):
    me = client.post("/api/v1/admin/profiles", json={"name": "Bố", "all_categories": True}, headers=admin).json()
    h = kid_headers(client, me["id"])
    vid = {y: video_id(client, admin, y) for y in (A, B, C)}
    # A is cartoon only: C (cartoon too) comes before B (science only)
    r = client.get("/api/v1/me/mix", params={"video_id": vid[A], "seed": 7}, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["seed"] == 7 and ids(r.json()) == [vid[A], vid[C], vid[B]]
    # same seed, same list; no seed gives a seed back
    assert ids(client.get("/api/v1/me/mix", params={"video_id": vid[A], "seed": 7}, headers=h).json()) == [vid[A], vid[C], vid[B]]
    assert isinstance(client.get("/api/v1/me/mix", headers=h).json()["seed"], int)
    assert len(ids(client.get("/api/v1/me/mix", params={"limit": 2}, headers=h).json())) == 2
    # a category mix starts inside the category
    sci = client.get("/api/v1/me/mix", params={"category_id": library["science"]["id"], "seed": 3}, headers=h).json()
    assert ids(sci)[0] in (vid[B], vid[C]) and ids(sci)[2] == vid[A]

    # a child only gets what it may see
    kid1 = kid_headers(client, library["kid1"]["id"])
    assert sorted(ids(client.get("/api/v1/me/mix", params={"seed": 1}, headers=kid1).json())) == sorted([vid[A], vid[C]])
    assert client.get("/api/v1/me/mix", params={"video_id": vid[B]}, headers=kid1).status_code == 404


def test_playlist_shows_uncategorized_videos_in_order(client, admin, library):
    kid1 = library["kid1"]  # sees cartoons: A and C, not B
    vid = {y: video_id(client, admin, y) for y in (A, B, C)}
    # B has no category: a playlist can open it to kid1
    assert client.patch(f"/api/v1/admin/videos/{vid[B]}", json={"category_ids": []}, headers=admin).status_code == 200
    r = client.post(
        "/api/v1/admin/playlists",
        json={"name": "Tối thứ Bảy", "video_ids": [vid[B], vid[A], vid[B]], "profile_ids": [kid1["id"]]},
        headers=admin,
    )
    assert r.status_code == 201, r.text
    pl = r.json()
    assert pl["video_ids"] == [vid[B], vid[A]]  # duplicates dropped, order kept
    assert pl["profile_ids"] == [kid1["id"]] and pl["thumb_url"]

    h = kid_headers(client, kid1["id"])
    mine = client.get("/api/v1/me/playlists", headers=h).json()
    assert [(p["name"], p["video_count"]) for p in mine] == [("Tối thứ Bảy", 2)]
    detail = client.get(f"/api/v1/me/playlists/{pl['id']}", headers=h).json()
    assert ids(detail) == [vid[B], vid[A]]
    # B is outside kid1's categories (it has none) but visible through the playlist
    assert client.get(f"/api/v1/me/videos/{vid[B]}", headers=h).status_code == 200
    assert vid[B] in ids(client.get("/api/v1/me/videos", params={"q": "vu tru"}, headers=h).json())
    # next follows the playlist, and stops at its end
    nxt = client.get(f"/api/v1/me/videos/{vid[B]}/next", params={"playlist_id": pl["id"]}, headers=h).json()
    assert nxt["next"]["id"] == vid[A]
    end = client.get(f"/api/v1/me/videos/{vid[A]}/next", params={"playlist_id": pl["id"]}, headers=h).json()
    assert end["next"] is None

    # hidden videos stay hidden, even in a playlist
    client.patch(f"/api/v1/admin/videos/{vid[B]}", json={"hidden": True}, headers=admin)
    assert ids(client.get(f"/api/v1/me/playlists/{pl['id']}", headers=h).json()) == [vid[A]]
    client.patch(f"/api/v1/admin/videos/{vid[B]}", json={"hidden": False}, headers=admin)

    # kid2 is not assigned: no playlist, no access
    h2 = kid_headers(client, library["kid2"]["id"], "1234")
    assert client.get("/api/v1/me/playlists", headers=h2).json() == []
    assert client.get(f"/api/v1/me/playlists/{pl['id']}", headers=h2).status_code == 404

    # reorder and unassign
    r = client.patch(f"/api/v1/admin/playlists/{pl['id']}", json={"video_ids": [vid[A], vid[B]], "profile_ids": []}, headers=admin)
    assert r.json()["video_ids"] == [vid[A], vid[B]] and r.json()["profile_ids"] == []
    assert client.get(f"/api/v1/me/videos/{vid[B]}", headers=h).status_code == 404

    # deleting the playlist keeps the videos
    assert client.delete(f"/api/v1/admin/playlists/{pl['id']}", headers=admin).status_code == 204
    assert client.get("/api/v1/admin/playlists", headers=admin).json() == []
    assert client.get(f"/api/v1/admin/videos/{vid[B]}", headers=admin).status_code == 200


def test_parent_profile_sees_every_playlist(client, admin, library):
    vid = video_id(client, admin, A)
    client.post("/api/v1/admin/playlists", json={"name": "P", "video_ids": [vid]}, headers=admin)
    parent = client.post("/api/v1/admin/profiles", json={"name": "Bố", "all_categories": True}, headers=admin).json()
    h = kid_headers(client, parent["id"])
    assert [p["name"] for p in client.get("/api/v1/me/playlists", headers=h).json()] == ["P"]


def test_playlist_validates_ids(client, admin, library):
    r = client.post("/api/v1/admin/playlists", json={"name": "X", "video_ids": [999]}, headers=admin)
    assert r.status_code == 422 and r.json()["detail"]["code"] == "unknown_videos"
    r = client.post("/api/v1/admin/playlists", json={"name": "X", "profile_ids": [999]}, headers=admin)
    assert r.status_code == 422 and r.json()["detail"]["code"] == "unknown_profiles"


# ---------------------------------------------------------------- screen time


def test_window_helper():
    assert screen_time.in_window(None, None, time(3, 0))
    assert screen_time.in_window("08:00", "20:00", time(8, 0))
    assert not screen_time.in_window("08:00", "20:00", time(20, 0))
    assert screen_time.in_window("19:00", "07:00", time(23, 30))  # crosses midnight
    assert screen_time.in_window("19:00", "07:00", time(6, 59))
    assert not screen_time.in_window("19:00", "07:00", time(12, 0))


def test_daily_limit_blocks_then_bonus_unblocks(client, admin, library, at):
    kid = library["kid1"]
    r = client.patch(
        f"/api/v1/admin/profiles/{kid['id']}", json={"limit_weekday_min": 1, "limit_weekend_min": 30}, headers=admin
    )
    assert r.json()["limit_weekday_min"] == 1 and r.json()["today_limit_sec"] == 60
    h = kid_headers(client, kid["id"])
    vid = video_id(client, admin, A)
    st = client.get("/api/v1/me/screen-time", headers=h).json()
    assert st["limited"] and st["allowed_now"] and st["remaining_sec"] == 60 and st["timezone"] == "Asia/Ho_Chi_Minh"

    detail = client.get(f"/api/v1/me/videos/{vid}", headers=h).json()
    for _ in range(2):  # 2 x 30 s (a bigger number is capped at 30)
        st = client.post("/api/v1/me/screen-time/heartbeat", json={"seconds": 100}, headers=h).json()
    assert st["used_sec"] == 60 and not st["allowed_now"] and st["reason"] == "screen_time_up"

    assert client.get(f"/api/v1/me/videos/{vid}", headers=h).json()["detail"] == "screen_time_up"
    stream = client.get(detail["stream_url"])
    assert stream.status_code == 403 and stream.json()["detail"] == "screen_time_up"
    assert client.get(detail["thumb_url"]).status_code == 200  # browsing still works

    listed = client.get("/api/v1/admin/profiles", headers=admin).json()
    assert next(p for p in listed if p["id"] == kid["id"])["today_used_sec"] == 60

    r = client.post(f"/api/v1/admin/profiles/{kid['id']}/bonus", json={"minutes": 15}, headers=admin)
    assert r.json()["today_bonus_min"] == 15 and r.json()["today_limit_sec"] == 16 * 60
    assert client.get(detail["stream_url"]).status_code == 200

    # Saturday uses the weekend limit, and a new day starts from zero
    at(2026, 12, 19, 10, 0)
    st = client.get("/api/v1/me/screen-time", headers=h).json()
    assert st["day"] == "2026-12-19" and st["used_sec"] == 0 and st["limit_sec"] == 30 * 60


def test_allowed_window(client, admin, library, at):
    kid = library["kid1"]
    bad = client.patch(f"/api/v1/admin/profiles/{kid['id']}", json={"allowed_start": "08:00"}, headers=admin)
    assert bad.status_code == 422
    client.patch(f"/api/v1/admin/profiles/{kid['id']}", json={"allowed_start": "17:00", "allowed_end": "20:00"}, headers=admin)
    h = kid_headers(client, kid["id"])
    vid = video_id(client, admin, A)
    st = client.get("/api/v1/me/screen-time", headers=h).json()
    assert st["reason"] == "outside_allowed_hours" and st["remaining_sec"] is None
    assert client.get(f"/api/v1/me/videos/{vid}", headers=h).status_code == 403
    at(2026, 12, 14, 18, 30)
    assert client.get(f"/api/v1/me/videos/{vid}", headers=h).status_code == 200
    # clearing the window
    client.patch(f"/api/v1/admin/profiles/{kid['id']}", json={"allowed_start": None, "allowed_end": None}, headers=admin)
    at(2026, 12, 14, 23, 0)
    assert client.get("/api/v1/me/screen-time", headers=h).json() == client.get("/api/v1/me/screen-time", headers=h).json()
    assert client.get("/api/v1/me/screen-time", headers=h).json()["limited"] is False


def test_offline_time_is_added_to_that_day(client, admin, library, at):
    kid = library["kid1"]
    client.patch(f"/api/v1/admin/profiles/{kid['id']}", json={"limit_weekday_min": 60}, headers=admin)
    h = kid_headers(client, kid["id"])
    r = client.post(
        "/api/v1/me/screen-time/offline",
        json={"entries": [{"day": "2026-12-14", "seconds": 600}, {"day": "2026-11-01", "seconds": 600}]},
        headers=h,
    )
    assert r.json()["used_sec"] == 600  # the old day is ignored


# -------------------------------------------------------------------- offline


def test_offline_check_and_download_permission(client, admin, library, at):
    kid = library["kid1"]
    h = kid_headers(client, kid["id"])
    a, b = video_id(client, admin, A), video_id(client, admin, B)
    r = client.post("/api/v1/me/offline/check", json={"video_ids": [a, b]}, headers=h).json()
    assert r == {"allow_offline": False, "allowed": [], "revoked": [a, b]}
    detail = client.get(f"/api/v1/me/videos/{a}", headers=h).json()
    assert client.get(detail["stream_url"] + "&download=true").json()["detail"] == "offline_not_allowed"

    client.patch(f"/api/v1/admin/profiles/{kid['id']}", json={"allow_offline": True, "limit_weekday_min": 0}, headers=admin)
    assert client.get("/api/v1/me", headers=h).json()["allow_offline"] is True
    r = client.post("/api/v1/me/offline/check", json={"video_ids": [a, b]}, headers=h).json()
    assert r == {"allow_offline": True, "allowed": [a], "revoked": [b]}  # b is not in kid1's categories
    # out of time: watching is blocked, saving to the phone is not
    assert client.get(detail["stream_url"]).status_code == 403
    assert client.get(detail["stream_url"] + "&download=true").status_code == 200


# ------------------------------------------------------------------- channels


def feed(*youtube_ids, name="Kênh Vui") -> ChannelFeed:
    return ChannelFeed(
        channel_id="UCabcdefghijklmnopqrstuv",
        name=name,
        url="https://www.youtube.com/@kenhvui",
        entries=[ChannelEntry(youtube_id=y, title=f"Video {y}", duration_sec=100) for y in youtube_ids],
    )


def test_channel_url_normalisation():
    assert channel_videos_url("https://www.youtube.com/@kenhvui") == "https://www.youtube.com/@kenhvui/videos"
    assert channel_videos_url("@kenhvui") == "https://www.youtube.com/@kenhvui/videos"
    assert (
        channel_videos_url("https://youtube.com/channel/UCabcdefghijklmnopqrstuv/featured")
        == "https://www.youtube.com/channel/UCabcdefghijklmnopqrstuv/videos"
    )
    assert channel_videos_url("https://www.youtube.com/watch?v=aaaaaaaaaaa") is None


def test_follow_approve_reject_and_periodic_check(client, admin, library, migrated_db, monkeypatch):
    new_ids = [f"new{i:08d}" for i in range(12)]
    current = {"feed": feed(A, *new_ids)}  # A is already in the library
    monkeypatch.setattr(channels, "fetch", lambda url, limit: current["feed"])
    science = library["science"]["id"]

    r = client.post(
        "/api/v1/admin/channels",
        json={"url": "https://www.youtube.com/@kenhvui", "category_ids": [science], "quality": 480},
        headers=admin,
    )
    assert r.status_code == 201, r.text
    ch = r.json()
    assert ch["name"] == "Kênh Vui" and ch["pending_count"] == 9  # latest 10 minus the one already downloaded
    assert client.post("/api/v1/admin/channels", json={"url": "@kenhvui"}, headers=admin).status_code == 409
    assert client.get("/api/v1/admin/system", headers=admin).json()["pending_channel_items"] == 9

    inbox = client.get("/api/v1/admin/channel-items", headers=admin).json()
    assert len(inbox) == 9 and inbox[0]["channel_name"] == "Kênh Vui"
    first, second = inbox[0]["id"], inbox[1]["id"]
    jobs = client.post("/api/v1/admin/channel-items/approve", json={"ids": [first]}, headers=admin).json()
    assert jobs[0]["category_ids"] == [science] and jobs[0]["requested_quality"] == 480
    assert client.post("/api/v1/admin/channel-items/reject", json={"ids": [second]}, headers=admin).status_code == 204
    assert len(client.get("/api/v1/admin/channel-items", headers=admin).json()) == 7
    approved = client.get("/api/v1/admin/channel-items", params={"status": "approved"}, headers=admin).json()
    assert approved[0]["job_id"] == jobs[0]["id"]

    # a later check only adds videos never seen before (the rejected one does not come back)
    current["feed"] = feed("brandnew001", *new_ids)
    r = client.post(f"/api/v1/admin/channels/{ch['id']}/check", headers=admin).json()
    assert r["pending_count"] == 7 + 1 + 3  # brandnew001 + the 3 older ones past the first 10
    # errors are kept on the channel, not raised
    from app.services.downloader import DownloadError

    def boom(url, limit):
        raise DownloadError("This channel does not exist")

    monkeypatch.setattr(channels, "fetch", boom)
    r = client.post(f"/api/v1/admin/channels/{ch['id']}/check", headers=admin).json()
    assert r["last_error"] == "This channel does not exist"

    # worker: only due channels are fetched
    with Session(migrated_db) as s:
        assert channels.due_channels(s) == []
        c = s.get(Channel, ch["id"])
        c.last_checked_at = datetime(2020, 1, 1, tzinfo=UTC)
        s.commit()
        assert [x.id for x in channels.due_channels(s)] == [ch["id"]]

    # pause, then unfollow keeps downloaded videos and jobs
    assert client.patch(f"/api/v1/admin/channels/{ch['id']}", json={"enabled": False}, headers=admin).json()["enabled"] is False
    assert client.delete(f"/api/v1/admin/channels/{ch['id']}", headers=admin).status_code == 204
    with Session(migrated_db) as s:
        assert s.scalars(select(ChannelItem)).all() == []
        assert s.get(DownloadJob, jobs[0]["id"]) is not None


def test_follow_bad_link_is_422(client, admin, library, monkeypatch):
    from app.services import downloader

    r = client.post("/api/v1/admin/channels", json={"url": "https://www.youtube.com/watch?v=aaaaaaaaaaa"}, headers=admin)
    assert r.status_code == 422 and r.json()["detail"]["code"] == "channel_failed"
    assert downloader.channel_videos_url("hello") is None


def test_approve_ignores_items_already_decided(client, admin, library, monkeypatch, migrated_db):
    monkeypatch.setattr(channels, "fetch", lambda url, limit: feed("xxxxxxxxxx1"))
    client.post("/api/v1/admin/channels", json={"url": "@kenhvui"}, headers=admin)
    item = client.get("/api/v1/admin/channel-items", headers=admin).json()[0]
    client.post("/api/v1/admin/channel-items/reject", json={"ids": [item["id"]]}, headers=admin)
    assert client.post("/api/v1/admin/channel-items/approve", json={"ids": [item["id"]]}, headers=admin).json() == []
    with Session(migrated_db) as s:
        assert s.get(ChannelItem, item["id"]).status == ItemStatus.REJECTED
    assert client.post("/api/v1/admin/channel-items/approve", json={"ids": [9999]}, headers=admin).status_code == 404


# -------------------------------------------------------------------- yt-dlp


def test_ytdlp_update_schedule_and_result(client, admin, migrated_db):
    night = datetime(2026, 12, 13, 20, 30, tzinfo=UTC)  # 03:30 in Vietnam
    day = datetime(2026, 12, 13, 5, 0, tzinfo=UTC)  # 12:00 in Vietnam
    installed: list[str] = []
    with Session(migrated_db) as s:
        assert not ytdlp_update.is_due(s, day)
        assert ytdlp_update.is_due(s, night)
        assert ytdlp_update.run(s, night, fetch=lambda: "2099.1.1", install=installed.append, current="2026.12.06")
        assert installed == ["2099.1.1"]
        assert app_settings.get_value(s, YTDLP_LAST_RESULT) == "updated:2099.1.1"
        assert not ytdlp_update.is_due(s, night)  # checked less than 20 hours ago

        assert not ytdlp_update.run(s, night, fetch=lambda: "2026.12.06", install=installed.append, current="2026.12.06")
        assert app_settings.get_value(s, YTDLP_LAST_RESULT) == "up_to_date"

        def broken():
            raise OSError("no network")

        assert not ytdlp_update.run(s, night, fetch=broken, install=installed.append, current="1")
        assert app_settings.get_value(s, YTDLP_LAST_RESULT).startswith("failed:")

        app_settings.set_value(s, YTDLP_AUTO_UPDATE, "0")
        s.commit()
        assert not ytdlp_update.is_due(s, night + (night - night))

    # "Update now" from Settings makes it due at any hour, even with automatic updates off
    st = client.post("/api/v1/admin/yt-dlp/update", headers=admin).json()
    assert st["update_requested"] is True and st["auto_update"] is False
    with Session(migrated_db) as s:
        assert ytdlp_update.is_due(s, day)
        ytdlp_update.run(s, day, fetch=lambda: "1", install=installed.append, current="1")
        assert app_settings.get_value(s, YTDLP_UPDATE_REQUESTED) == "0"
    st = client.patch("/api/v1/admin/yt-dlp", json={"auto_update": True}, headers=admin).json()
    assert st["auto_update"] is True and st["last_result"] == "up_to_date" and st["latest_version"] == "1"


def test_version_compare():
    assert ytdlp_update.parse_version("2026.12.06") > ytdlp_update.parse_version("2026.11.30")
    assert ytdlp_update.parse_version("2026.12.06.232455") > ytdlp_update.parse_version("2026.12.06")


# ------------------------------------------------------------------ PIN dots


def test_pin_length_is_public_and_learned_for_old_pins(client, admin, migrated_db):
    r = client.post("/api/v1/admin/profiles", json={"name": "Na", "pin": "123456"}, headers=admin)
    pid = r.json()["id"]
    assert client.post("/api/v1/admin/profiles", json={"name": "X", "pin": "12345"}, headers=admin).status_code == 422
    listed = {p["id"]: p for p in client.get("/api/v1/profiles").json()}
    assert listed[pid]["pin_length"] == 6
    client.patch(f"/api/v1/admin/profiles/{pid}", json={"pin": "4321"}, headers=admin)
    assert {p["id"]: p for p in client.get("/api/v1/profiles").json()}[pid]["pin_length"] == 4
    client.patch(f"/api/v1/admin/profiles/{pid}", json={"clear_pin": True}, headers=admin)
    assert {p["id"]: p for p in client.get("/api/v1/profiles").json()}[pid]["pin_length"] is None

    # a PIN stored before lengths were kept (5 digits allowed back then): learned at the next good sign-in
    from app.models import Profile
    from app.services.security import hash_secret

    with Session(migrated_db) as s:
        p = s.get(Profile, pid)
        p.pin_hash, p.pin_length = hash_secret("97531"), None
        s.commit()
    assert {p["id"]: p for p in client.get("/api/v1/profiles").json()}[pid]["pin_length"] is None
    assert client.post(f"/api/v1/auth/profile/{pid}", json={"pin": "97531"}).status_code == 200
    assert {p["id"]: p for p in client.get("/api/v1/profiles").json()}[pid]["pin_length"] == 5


def test_admin_password_length_in_public_config(client, admin):
    assert client.get("/api/v1/config").json()["admin_password_length"] == len("parent-pass")
    r = client.post(
        "/api/v1/admin/password",
        json={"current_password": "parent-pass", "new_password": "abcdefghij"},
        headers=admin,
    )
    assert r.status_code == 204
    assert client.get("/api/v1/config").json()["admin_password_length"] == 10

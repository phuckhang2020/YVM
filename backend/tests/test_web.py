import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def web_client(settings, migrated_db, tmp_path, monkeypatch):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>YVM app</html>")
    (dist / "assets" / "app.js").write_text("console.log(1)")
    (dist / "favicon.svg").write_text("<svg/>")
    (dist / "manifest.webmanifest").write_text('{"name": "YVM"}')
    (tmp_path / "secret.txt").write_text("nope")
    monkeypatch.setattr(settings, "web_dir", dist)
    from app.main import create_app

    with TestClient(create_app()) as c:
        yield c


def test_spa_routes_return_index(web_client):
    for path in ["/", "/profiles", "/watch/12", "/c/3?x=1", "/admin"]:
        r = web_client.get(path)
        assert r.status_code == 200 and "YVM app" in r.text, path


def test_static_files_and_api_still_work(web_client):
    assert web_client.get("/assets/app.js").text == "console.log(1)"
    assert web_client.get("/favicon.svg").text == "<svg/>"
    m = web_client.get("/manifest.webmanifest")
    assert m.headers["content-type"].startswith("application/manifest+json") and m.json()["name"] == "YVM"
    assert web_client.get("/api/v1/health").json()["status"] == "ok"
    assert web_client.get("/api/v1/nope").status_code == 404
    assert web_client.get("/openapi.json").status_code == 200


def test_no_path_traversal(web_client):
    r = web_client.get("/..%2Fsecret.txt")
    assert "nope" not in r.text


def test_no_web_dir_means_api_only(client):
    assert client.get("/").status_code == 404

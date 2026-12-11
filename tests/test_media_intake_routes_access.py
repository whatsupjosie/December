"""Media intake writes files to the host, so it needs a crew sign-in and the host's own data folder.

Found on the real launcher (2026-12-11): with sign-in enforced, an anonymous POST /api/media/intake was stored, and
under ./data of the folder the host was started from instead of its --data-dir.
"""
from fastapi import FastAPI
from fastapi.testclient import TestClient

from modules.auth import create_access_token
from modules.media_intake_routes import create_media_intake_router


def _app(data_dir):
    app = FastAPI()
    app.state.data_dir = data_dir
    app.include_router(create_media_intake_router())
    return app


def test_anonymous_upload_is_refused_when_sign_in_is_enforced(tmp_path, monkeypatch):
    monkeypatch.setenv("PUBCAST_ENFORCE_AUTH", "1")
    with TestClient(_app(tmp_path)) as client:
        r = client.post("/api/media/intake", files={"file": ("notes.txt", b"hi", "text/plain")})
    assert r.status_code in (401, 403)
    assert not list(tmp_path.rglob("notes*"))


def test_crew_upload_lands_in_the_hosts_data_folder(tmp_path, monkeypatch):
    monkeypatch.setenv("PUBCAST_ENFORCE_AUTH", "1")
    token = create_access_token({"sub": "crew-1", "role": "crew"})
    with TestClient(_app(tmp_path)) as client:
        r = client.post("/api/media/intake", files={"file": ("notes.txt", b"hi", "text/plain")},
                        headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200, r.text
    stored = r.json()["stored_path"]
    assert stored.startswith(tmp_path.as_posix()), stored
    assert list(tmp_path.rglob("notes*.txt"))


def test_the_format_list_stays_open(tmp_path, monkeypatch):
    monkeypatch.setenv("PUBCAST_ENFORCE_AUTH", "1")
    with TestClient(_app(tmp_path)) as client:
        assert client.get("/api/media/intake/formats").status_code == 200

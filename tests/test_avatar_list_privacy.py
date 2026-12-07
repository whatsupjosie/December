"""The public avatar list does not print who imported each avatar (written 2026-12-06)."""
from fastapi import FastAPI
from fastapi.testclient import TestClient

from modules import avatar_imports as AI
from modules.auth import create_access_token
from tests.test_avatar_imports import post, standing_glb


def test_list_hides_importer_sign_in_names_but_keeps_the_shipped_owner_label(tmp_path, monkeypatch):
    monkeypatch.setenv("PUBCAST_ENFORCE_AUTH", "1")
    app = FastAPI()
    app.include_router(AI.create_avatar_import_router(tmp_path))
    alice = {"Authorization": "Bearer " + create_access_token({"sub": "alice-login-name", "role": "viewer"})}
    with TestClient(app) as c:
        mine = post(c, standing_glb(68), headers=alice).json()["avatar"]
        assert mine["owner"] == "alice-login-name"          # the importer still sees their own record
        listed = c.get("/api/avatars/imports").json()["avatars"]       # no sign-in at all
        assert any(a["id"] == mine["id"] for a in listed)
        assert "alice-login-name" not in c.get("/api/avatars/imports").text
        shipped = next(a for a in listed if a.get("bundled"))
        assert shipped["owner"] == AI.BUNDLED_OWNER

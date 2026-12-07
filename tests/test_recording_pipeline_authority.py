"""Recording-pipeline read routes (EDL, FCP XML, summary, events) are staff-only.

Before 2026-12-06 these four GET routes had no sign-in dependency, so anyone who
could reach the host could download a live recording's edit list and event log
(operator names, markers). Only the marker POST was guarded.
"""
from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from modules.auth import create_access_token
from modules.recording_pipeline_routes import (
    register_pipeline_session,
    router,
    unregister_pipeline_session,
)

SESSION = "authority-sess"
PATHS = [
    f"/api/recording/{SESSION}/export/edl",
    f"/api/recording/{SESSION}/export/fcpxml",
    f"/api/recording/{SESSION}/summary",
    f"/api/recording/{SESSION}/events",
]


class _Event:
    def to_dict(self):
        return {"kind": "marker", "operator": "someone"}


class _Pipeline:
    _markers: list = []
    _events = [_Event()]

    def export_edl(self):
        return "TITLE: x"

    def export_fcpxml(self):
        return "<fcpxml/>"

    def summary(self):
        return {"ok": True}


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("PUBCAST_ENFORCE_AUTH", "1")
    register_pipeline_session(SESSION, _Pipeline())
    app = FastAPI()
    app.include_router(router)
    try:
        with TestClient(app) as c:
            yield c
    finally:
        unregister_pipeline_session(SESSION)


def _bearer(role):
    return {"Authorization": "Bearer " + create_access_token({"sub": "tester", "role": role})}


@pytest.mark.parametrize("path", PATHS)
def test_anonymous_and_guest_are_refused(client, path):
    assert client.get(path).status_code in (401, 403)
    assert client.get(path, headers=_bearer("guest")).status_code == 403


@pytest.mark.parametrize("path", PATHS)
def test_staff_can_read(client, path):
    for role in ("mod", "owner"):
        r = client.get(path, headers=_bearer(role))
        assert r.status_code == 200, (role, path, r.text)

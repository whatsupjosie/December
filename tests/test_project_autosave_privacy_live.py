"""Project autosave lists need a sign-in and never print the host's folder names (written 2026-12-06).

Before: GET /api/projects/{slug}/autosaves answered anyone with each save's absolute path on the host, its title and
its session id, and the save response did the same.
"""
from __future__ import annotations

import httpx

from tests.test_positions_live import seed, seed_owner  # noqa: F401
from tests.test_two_player_world import api, host  # noqa: F401  (host is the running-server fixture)


def test_autosave_list_needs_sign_in_and_hides_host_paths(host):
    base, port, data = host
    seed(data, "amy")
    saved = api(base, "POST", "/api/projects/privacy-check/autosaves", "amy", "guest", json={"title": "secret title"})
    assert saved.status_code == 200, saved.text
    host_folder = str(data)
    assert host_folder not in saved.text
    assert not saved.json()["path"].startswith("/") and ".." not in saved.json()["path"]
    assert httpx.get(base + "/api/projects/privacy-check/autosaves", timeout=15).status_code == 401
    listed = api(base, "GET", "/api/projects/privacy-check/autosaves", "amy", "guest")
    assert listed.status_code == 200 and listed.json()["autosaves"], listed.text
    assert host_folder not in listed.text

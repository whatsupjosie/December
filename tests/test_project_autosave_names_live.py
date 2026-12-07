"""Project autosaves take the project name from the URL. On the real host (uvicorn main:app, sign-in required).

Written 2026-12-06 in the every-system debugging pass. Before the fix the name went straight into a folder path:
".." wrote outside the projects folder, "con" and "nul" are not valid folder names on Windows, a 300-character name or a
null byte gave a server error, and merely listing autosaves for a made-up name created a folder on disk.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from tests.test_positions_live import seed  # noqa: F401
from tests.test_two_player_world import api, host  # noqa: F401  (host is the running-server fixture)

BAD_NAMES = ["%2e%2e", "a%5C..%5Cb", "con", "nul", "COM1", "x" * 300, "a%00b", ".hidden", "ends.", "has%20space"]


def files_under(data: Path):
    return {p for p in Path(data).rglob("*") if p.is_file() and "logs" not in p.parts}


@pytest.mark.parametrize("name", BAD_NAMES)
def test_a_bad_project_name_is_refused_and_nothing_is_written(host, name):
    base, port, data = host
    seed(data, "pat")
    before = files_under(data)
    got = api(base, "POST", f"/api/projects/{name}/autosaves", "pat", "guest", json={"title": "x"})
    assert got.status_code == 400, (name, got.status_code, got.text)
    listed = api(base, "GET", f"/api/projects/{name}/autosaves", "pat", "guest")
    assert listed.status_code == 400, (name, listed.status_code, listed.text)
    assert files_under(data) == before, "a refused name must not leave files behind"
    assert not (Path(data) / "autosaves").exists(), "nothing may be written next to the projects folder"


def test_a_normal_project_name_still_saves_and_lists_and_listing_creates_nothing(host):
    base, port, data = host
    seed(data, "pat")
    listed = api(base, "GET", "/api/projects/never-saved/autosaves", "pat", "guest")
    assert listed.status_code == 200 and listed.json() == {"autosaves": []}, listed.text
    assert not (Path(data) / "projects" / "never-saved").exists(), "listing must not create a folder"
    saved = api(base, "POST", "/api/projects/Friday_shoot-2.v1/autosaves", "pat", "guest", json={"title": "Friday"})
    assert saved.status_code == 200 and saved.json()["ok"], saved.text
    assert (Path(data) / "projects" / "Friday_shoot-2.v1" / "autosaves").is_dir()
    again = api(base, "GET", "/api/projects/Friday_shoot-2.v1/autosaves", "pat", "guest")
    assert again.status_code == 200 and len(again.json()["autosaves"]) == 1, again.text

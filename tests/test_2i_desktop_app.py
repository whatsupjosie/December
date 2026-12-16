"""2i for Windows (tools/desktop-2i): what it is built from is in this repository, and it reaches nothing else.

The app opens 2i inside PubCast when PubCast runs, on its own with the same sign-in when it
does not, and offline when neither can. That is checked by launching it:
tools/twoi_checks/desktop_app_probe.py. These tests guard what can break without launching
it: the files stage.mjs copies, the one address main.js lets the window reach, and the way it
starts 2i's own host.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DESKTOP = ROOT / "tools" / "desktop-2i"


def _staged_static_names() -> list[str]:
    source = (DESKTOP / "stage.mjs").read_text(encoding="utf-8")
    block = source[source.index("const STATIC = ["):source.index("];", source.index("const STATIC = ["))]
    return re.findall(r"^\s*'([^']+)',", block, re.MULTILINE)


def test_everything_the_app_is_built_from_is_in_this_repository():
    names = _staged_static_names()
    assert names, "stage.mjs lists no static files"
    missing = [name for name in names if not (ROOT / "static" / name).is_file()]
    assert not missing, missing
    assert (ROOT / "2i" / "writers-room-v22.html").is_file()
    assert (ROOT / "2i" / "2i-assets").is_dir()


def test_every_file_the_editor_loads_by_a_relative_path_from_static_is_staged():
    # From disk (file:), only relative paths reach the staged static/ folder; /static/... does not.
    names = set(_staged_static_names())
    sources = [ROOT / "2i" / "writers-room-v22.html", *sorted((ROOT / "2i" / "2i-assets").glob("*.css"))]
    wanted = set()
    for path in sources:
        for match in re.findall(r"""(?:src=["']|url\(["']?)((?:\.\./)+static/[^"')]+)""", path.read_text(encoding="utf-8")):
            wanted.add(match.split("static/", 1)[1])
    assert wanted, "no relative static references found"
    assert wanted <= names, sorted(wanted - names)


def test_the_app_refuses_the_network_and_fetches_no_spell_check_dictionary():
    main = (DESKTOP / "main.js").read_text(encoding="utf-8")
    for scheme in ("http://*/*", "https://*/*", "ws://*/*", "wss://*/*", "ftp://*/*"):
        assert f"'{scheme}'" in main, scheme
    assert "callback({ cancel: !allowedUrl(details.url) })" in main
    assert "ses.setSpellCheckerEnabled(false);" in main
    # Without this, Electron still fetched a dictionary at start (redirector.gvt1.com).
    assert "ses.setSpellCheckerLanguages([]);" in main
    assert "if (!allowedUrl(url)) event.preventDefault();" in main


def _allowed(opened, urls):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    main = (DESKTOP / "main.js").read_text(encoding="utf-8")
    start = main.index("function allowedUrl(url) {")
    body = main[start:main.index("\n}\n", start) + 3]
    script = (f"let opened = {json.dumps(opened)};\n{body}\n"
              f"console.log(JSON.stringify({json.dumps(urls)}.map(allowedUrl)));")
    done = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_the_window_reaches_only_the_one_place_2i_was_opened_on():
    on_its_own = {"mode": "standalone", "origin": "http://127.0.0.1:28742"}
    assert _allowed(on_its_own, [
        "http://127.0.0.1:28742/2i", "ws://127.0.0.1:28742/ws/2i-chat",
        "http://127.0.0.1:8000/2i", "http://localhost:28742/2i", "https://example.com/",
        "http://127.0.0.1:28742.example.com/", "file:///C:/x.html"]) == [
        True, True, False, False, False, False, False]
    inside = {"mode": "pubcast", "origin": "http://127.0.0.1:8000"}
    assert _allowed(inside, ["http://127.0.0.1:8000/login?next=%2F2i", "http://127.0.0.1:28742/2i"]) == [True, False]
    offline = {"mode": "offline", "origin": None}
    assert _allowed(offline, ["file:///C:/app/2i/writers-room-v22.html", "http://127.0.0.1:8000/2i"]) == [True, False]
    assert _allowed(None, ["http://127.0.0.1:8000/2i"]) == [False]


def test_the_app_starts_2i_with_the_shared_sign_in_and_stops_it_with_itself():
    main = (DESKTOP / "main.js").read_text(encoding="utf-8")
    # Its own host is 2i/open_2i.py, never an account-less fallback it would not notice.
    assert "'--account-only'" in main and "'--exit-with-stdin'" in main
    launcher = (ROOT / "2i" / "open_2i.py").read_text(encoding="utf-8")
    assert '"--account-only"' in launcher and '"--exit-with-stdin"' in launcher
    # The same PubCast check as modules/pubcast_presence.py: ok, auth_enforced, setup_required,
    # and no 2i or PubPartner host header.
    for needed in ("auth_enforced", "setup_required", "x-2i-host", "x-pubpartner-host"):
        assert needed in main.lower(), needed


def test_stage_copies_the_editor_and_its_files(tmp_path):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    tools = tmp_path / "tools" / "desktop-2i"
    tools.mkdir(parents=True)
    shutil.copy2(DESKTOP / "stage.mjs", tools / "stage.mjs")
    (tmp_path / "2i").symlink_to(ROOT / "2i", target_is_directory=True)
    (tmp_path / "static").symlink_to(ROOT / "static", target_is_directory=True)
    done = subprocess.run([node, "stage.mjs"], cwd=tools, capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stdout + done.stderr
    app = tools / "app"
    assert (app / "2i" / "writers-room-v22.html").read_bytes() == (ROOT / "2i" / "writers-room-v22.html").read_bytes()
    assert (app / "2i" / "2i-assets" / "reach.js").read_bytes() == (ROOT / "2i" / "2i-assets" / "reach.js").read_bytes()
    # The app finds the repository it was built from, to start 2i's own host there.
    assert json.loads((app / "source.json").read_text(encoding="utf-8"))["pubcast_folder"]
    for name in _staged_static_names():
        assert (app / "static" / name).read_bytes() == (ROOT / "static" / name).read_bytes(), name

"""2i for Windows (tools/desktop-2i): what it is built from is in this repository, and it stays offline.

The app itself is checked by launching it (see the handoff for piece 33). These tests guard
what can break without launching it: the files stage.mjs copies, and the lines in main.js
that keep the app off the network.
"""
from __future__ import annotations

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
    assert "callback({ cancel: true })" in main
    assert "ses.setSpellCheckerEnabled(false);" in main
    # Without this, Electron still fetched a dictionary at start (redirector.gvt1.com).
    assert "ses.setSpellCheckerLanguages([]);" in main
    assert "setWindowOpenHandler(() => ({ action: 'deny' }))" in main
    assert "if (!url.startsWith('file:')) event.preventDefault();" in main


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
    for name in _staged_static_names():
        assert (app / "static" / name).read_bytes() == (ROOT / "static" / name).read_bytes(), name

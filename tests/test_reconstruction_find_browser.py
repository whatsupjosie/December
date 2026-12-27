"""Finding the rebuild's browser: it says a browser is there only when one really is.

Before December 15, 2026, a computer with Playwright installed but no browser downloaded was told "Playwright's own
Chromium" was available. Every rebuild was then accepted, and ended "failed" a moment later when the browser would not
start, and the end-to-end rebuild test failed instead of saying why it could not run. These tests build each case in a
throwaway folder (a stand-in Playwright package and stand-in browser programs), so they need no real browser.
"""
from __future__ import annotations

import json
import os
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from modules import reconstruction  # noqa: E402

REVISION = "1194"


def _program(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\n")
    path.chmod(0o755)
    return path


@pytest.fixture
def world(tmp_path, monkeypatch):
    """A stand-in Playwright with its browsers.json, an empty PATH and no browser anywhere yet."""
    package = tmp_path / "site" / "playwright"
    (package / "driver" / "package").mkdir(parents=True)
    (package / "__init__.py").write_text("")
    (package / "driver" / "package" / "browsers.json").write_text(json.dumps(
        {"browsers": [{"name": "chromium", "revision": REVISION},
                      {"name": "chromium-headless-shell", "revision": REVISION}]}))
    fake = types.ModuleType("playwright")
    fake.__file__ = str(package / "__init__.py")
    monkeypatch.setitem(sys.modules, "playwright", fake)
    for name in ("PUBCAST_RENDER_BROWSER", "PLAYWRIGHT_BROWSERS_PATH", "LOCALAPPDATA", "PROGRAMFILES",
                 "PROGRAMFILES(X86)", "HOMEDRIVE"):
        monkeypatch.delenv(name, raising=False)
    cache = tmp_path / "cache"
    cache.mkdir()
    monkeypatch.setenv("XDG_CACHE_HOME", str(cache))
    empty_bin = tmp_path / "bin"
    empty_bin.mkdir()
    monkeypatch.setenv("PATH", str(empty_bin))
    monkeypatch.setattr(sys, "platform", "linux")
    return types.SimpleNamespace(root=tmp_path, package=package, cache=cache, bin=empty_bin)


def test_no_browser_anywhere_is_reported_as_none_with_the_reason(world):
    found = reconstruction.find_browser()
    assert found["available"] is False
    expected = world.cache / "ms-playwright" / f"chromium_headless_shell-{REVISION}" / "chrome-linux" / "headless_shell"
    assert str(expected) in found["reason"]
    assert "playwright install chromium-headless-shell" in found["reason"]
    assert "PUBCAST_RENDER_BROWSER" in found["reason"]


def test_an_empty_playwright_browsers_path_is_not_a_browser(world, monkeypatch):
    """The exact case of the December 15 test run: the variable names a folder that does not exist."""
    monkeypatch.setenv("PLAYWRIGHT_BROWSERS_PATH", str(world.root / "no-such-folder"))
    found = reconstruction.find_browser()
    assert found["available"] is False
    assert str(world.root / "no-such-folder") in found["reason"]


def test_playwrights_own_headless_chromium_is_found_at_the_revision_it_expects(world):
    program = _program(world.cache / "ms-playwright" / f"chromium_headless_shell-{REVISION}" / "chrome-linux"
                       / "headless_shell")
    found = reconstruction.find_browser()
    assert found == {"available": True, "executable_path": str(program), "source": "Playwright's own Chromium"}


def test_a_different_revision_left_by_another_playwright_is_not_counted(world):
    _program(world.cache / "ms-playwright" / "chromium_headless_shell-1000" / "chrome-linux" / "headless_shell")
    assert reconstruction.find_browser()["available"] is False


def test_a_file_that_cannot_run_is_not_a_browser(world):
    program = world.cache / "ms-playwright" / f"chromium_headless_shell-{REVISION}" / "chrome-linux" / "headless_shell"
    program.parent.mkdir(parents=True)
    program.write_text("")
    program.chmod(0o644)
    assert reconstruction.find_browser()["available"] is False


def test_playwright_browsers_path_finds_either_layout_of_the_headless_shell(world, monkeypatch):
    root = world.root / "pw"
    monkeypatch.setenv("PLAYWRIGHT_BROWSERS_PATH", str(root))
    old_layout = _program(root / f"chromium_headless_shell-{REVISION}" / "chrome-linux" / "headless_shell")
    assert reconstruction.find_browser()["executable_path"] == str(old_layout)
    new_layout = _program(root / "chromium_headless_shell-1243" / "chrome-headless-shell-linux64" / "chrome-headless-shell")
    found = reconstruction.find_browser()
    assert found["available"] is True and found["executable_path"] == str(new_layout)
    assert found["source"] == "PLAYWRIGHT_BROWSERS_PATH"


def test_chrome_installed_the_ordinary_way_is_used_when_playwright_has_none(world):
    chrome = _program(world.bin / "google-chrome")
    found = reconstruction.find_browser()
    assert found["available"] is True and found["executable_path"] == str(chrome)
    assert str(chrome) in found["source"]


def test_playwrights_own_chromium_comes_before_an_installed_chrome(world):
    _program(world.bin / "chromium")
    own = _program(world.cache / "ms-playwright" / f"chromium_headless_shell-{REVISION}" / "chrome-linux" / "headless_shell")
    assert reconstruction.find_browser()["executable_path"] == str(own)


def test_windows_uses_edge_where_it_is_installed(world, monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    local = world.root / "LocalAppData"
    monkeypatch.setenv("LOCALAPPDATA", str(local))
    edge = _program(world.root / "ProgramFilesX86" / "Microsoft" / "Edge" / "Application" / "msedge.exe")
    monkeypatch.setenv("PROGRAMFILES(X86)", str(world.root / "ProgramFilesX86"))
    found = reconstruction.find_browser()
    assert found["available"] is True and found["channel"] == "msedge" and "executable_path" not in found
    assert found["executable_path_found"] == str(edge)


def test_windows_without_edge_falls_back_to_playwrights_chromium_or_says_none(world, monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(reconstruction.shutil, "which", lambda name: None)   # Windows' PATH search can't run on Linux
    local = world.root / "LocalAppData"
    local.mkdir()
    monkeypatch.setenv("LOCALAPPDATA", str(local))
    found = reconstruction.find_browser()
    assert found["available"] is False
    assert str(local / "ms-playwright" / f"chromium_headless_shell-{REVISION}" / "chrome-win" / "headless_shell.exe") \
        in found["reason"]
    own = _program(local / "ms-playwright" / f"chromium_headless_shell-{REVISION}" / "chrome-win" / "headless_shell.exe")
    found = reconstruction.find_browser()
    assert found["available"] is True and found["executable_path"] == str(own)


def test_pubcast_render_browser_still_wins_and_a_wrong_one_is_named(world, monkeypatch):
    _program(world.bin / "google-chrome")
    chosen = _program(world.root / "my-browser")
    monkeypatch.setenv("PUBCAST_RENDER_BROWSER", str(chosen))
    assert reconstruction.find_browser() == {"available": True, "executable_path": str(chosen),
                                             "source": "PUBCAST_RENDER_BROWSER"}
    monkeypatch.setenv("PUBCAST_RENDER_BROWSER", str(world.root / "missing.exe"))
    found = reconstruction.find_browser()
    assert found["available"] is False and "missing.exe" in found["reason"]


def test_without_playwright_the_reason_says_so(world, monkeypatch):
    monkeypatch.setitem(sys.modules, "playwright", None)
    found = reconstruction.find_browser()
    assert found["available"] is False and "Playwright is not installed" in found["reason"]


def test_a_rebuild_with_no_browser_fails_at_once_with_the_reason_not_a_launch_error(world):
    """The render host refuses before starting anything, and the job's error is the plain reason."""
    import asyncio
    with pytest.raises(reconstruction.ReconstructionError) as caught:
        asyncio.run(reconstruction.RenderHost().__aenter__())
    assert "No browser for rendering was found" in str(caught.value)


def test_current_playwright_cache_layouts(world):
    root = world.cache / "ms-playwright"
    full = _program(root / f"chromium-{REVISION}" / "chrome-linux64" / "chrome")
    assert reconstruction.find_browser()["executable_path"] == str(full)
    shell = _program(root / f"chromium_headless_shell-{REVISION}" / "chrome-headless-shell-linux64" / "chrome-headless-shell")
    assert reconstruction.find_browser()["executable_path"] == str(shell)

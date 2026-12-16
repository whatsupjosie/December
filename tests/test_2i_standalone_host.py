"""2i on its own (2i/open_2i.py + 2i/standalone_host.py): the startup switch and the shared sign-in.

Every test here starts the real launcher as its own process on loopback, the way
"Open 2i.cmd" starts it, and talks to it over HTTP. No browser.
"""
from __future__ import annotations

import http.client
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = ROOT / "2i" / "open_2i.py"
PASSWORD = "Standalone-2i-Writer-77"

pytest.importorskip("fastapi")
pytest.importorskip("uvicorn")


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def _request(port, method, path, body=None, token=None, host=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    headers = {"Host": host or f"127.0.0.1:{port}", "Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    conn.request(method, path, None if body is None else json.dumps(body), headers)
    response = conn.getresponse()
    raw = response.read()
    conn.close()
    try:
        data = json.loads(raw) if raw else None
    except ValueError:
        data = raw.decode("utf-8", "replace")
    return response.status, data, dict(response.getheaders())


class Launcher:
    def __init__(self, *args, env=None, python_prefix=()):
        self.port = _free_port()
        environment = {k: v for k, v in os.environ.items() if not k.startswith("PUBCAST_")}
        environment.update(env or {})
        command = [sys.executable, *python_prefix, str(LAUNCHER), "--no-browser", "--port", str(self.port), *args]
        # A file, not a pipe: nothing reads a pipe while we wait, and a full one stops the launcher (seen on Windows
        # Python, where the buffer is small).
        self._log = tempfile.TemporaryFile()
        self.process = subprocess.Popen(command, cwd=ROOT, env=environment, stdout=self._log,
                                        stderr=subprocess.STDOUT)
        self.output = ""

    def _read(self):
        self._log.seek(0)
        return self._log.read().decode("utf-8", "replace")

    def wait_ready(self, path="/api/auth/status", timeout=20.0):
        stop = time.monotonic() + timeout
        while time.monotonic() < stop:
            if self.process.poll() is not None:
                self.output = self._read()
                raise AssertionError("launcher exited:\n" + self.output)
            try:
                status = _request(self.port, "GET", path)[0]
                if status < 500:
                    return self
            except OSError:
                time.sleep(0.1)
        raise AssertionError("launcher did not answer")

    def stop(self):
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(10)
            except subprocess.TimeoutExpired:
                self.process.kill()
        self.output = self._read()


@pytest.fixture
def data_dir(tmp_path):
    return tmp_path / "reach_userdata"


def _start(data_dir, *extra):
    return Launcher("--data-dir", str(data_dir), "--pubcast-port", str(_free_port()), *extra).wait_ready()


def _make_account(port):
    status, body, _ = _request(port, "POST", "/api/auth/setup",
                               {"username": "writer", "password": PASSWORD, "confirm_password": PASSWORD})
    assert status == 201, body
    return body["access_token"]


def _login(port):
    status, body, _ = _request(port, "POST", "/api/auth/login", {"username": "writer", "password": PASSWORD})
    assert status == 200, body
    return body["access_token"]


def test_on_its_own_it_asks_for_an_account_and_keeps_manuscripts_under_it(data_dir):
    host = _start(data_dir)
    try:
        status, body, headers = _request(host.port, "GET", "/api/auth/status")
        assert status == 200 and body["auth_enforced"] is True and body["setup_required"] is True
        assert headers.get("x-2i-host") == "2i-standalone"
        # No account, no manuscripts.
        assert _request(host.port, "GET", "/api/writers-room/documents")[0] == 401
        token = _make_account(host.port)
        state = {"committed": ["Written by 2i on its own."], "buffer": [], "pool": []}
        status, saved, _ = _request(host.port, "PUT", "/api/writers-room/documents/solo1",
                                    {"title": "Solo", "state": state, "expected_revision": 0}, token)
        assert status == 200 and saved["revision"] == 1, saved
        status, config, _ = _request(host.port, "GET", "/api/writers-room/config", token=token)
        assert status == 200 and config["user_id"] == "writer" and config["documents"] == "server"
    finally:
        host.stop()
    assert (data_dir / "users.db").is_file()
    assert (data_dir / "secure" / "jwt_secret.txt").is_file()
    assert (data_dir / "writers_room" / "documents.sqlite3").is_file()


def test_the_same_account_and_manuscript_survive_a_restart_and_old_tokens_still_work(data_dir):
    first = _start(data_dir)
    try:
        token = _make_account(first.port)
        state = {"committed": ["Kept across restarts."], "buffer": [], "pool": []}
        assert _request(first.port, "PUT", "/api/writers-room/documents/kept1",
                        {"title": "Kept", "state": state, "expected_revision": 0}, token)[0] == 200
    finally:
        first.stop()
    second = _start(data_dir)
    try:
        # A token from the first run still signs in: both runs read the one secret file.
        assert _request(second.port, "GET", "/api/auth/verify", token=token)[0] == 200
        fresh = _login(second.port)
        status, doc, _ = _request(second.port, "GET", "/api/writers-room/documents/kept1", token=fresh)
        assert status == 200 and doc["state"]["committed"] == ["Kept across restarts."]
        assert _request(second.port, "POST", "/api/auth/setup",
                        {"username": "other", "password": PASSWORD, "confirm_password": PASSWORD})[0] == 409
    finally:
        second.stop()


def test_the_secret_file_is_read_the_way_pubcast_reads_it(tmp_path):
    sys.path.insert(0, str(ROOT / "2i"))
    try:
        import standalone_host
    finally:
        sys.path.remove(str(ROOT / "2i"))
    path = tmp_path / "secure" / "jwt_secret.txt"
    made = standalone_host.persistent_secret(path)
    assert made and standalone_host.persistent_secret(path) == made
    if not (ROOT / "run_pubpartner.py").is_file():
        pytest.skip("run_pubpartner.py is PubCast's; on the 2i branch there is nothing to compare with")
    sys.path.insert(0, str(ROOT))
    try:
        from run_pubpartner import _persistent_secret
    finally:
        sys.path.remove(str(ROOT))
    assert _persistent_secret(path) == made
    other = tmp_path / "other" / "jwt_secret.txt"
    assert standalone_host.persistent_secret(other) == _persistent_secret(other)


def test_only_loopback_names_and_the_listed_files_are_served(data_dir):
    host = _start(data_dir)
    try:
        assert _request(host.port, "GET", "/2i", host="evil.example")[0] == 403
        for path in ("/2i", "/writers-room", "/standalone", "/typewriter-console",
                     "/2i-assets/reach.js", "/static/reach_auth.js", "/static/typewriter_sound.js"):
            status, _, headers = _request(host.port, "GET", path)
            assert status == 200, path
        assert headers["content-type"].startswith("text/javascript")
        for path in ("/static/main.py", "/2i-assets/../open_2i.py", "/2i-assets/%2e%2e/open_2i.py", "/static/../main.py"):
            assert _request(host.port, "GET", path)[0] == 404, path
        token = _make_account(host.port)
        big = {"title": "Big", "state": {"committed": ["x" * (3 * 1024 * 1024)], "buffer": [], "pool": []},
               "expected_revision": 0}
        assert _request(host.port, "PUT", "/api/writers-room/documents/big1", big, token)[0] == 413
    finally:
        host.stop()


class _FakePubCast(BaseHTTPRequestHandler):
    def do_GET(self):
        body = json.dumps({"ok": True, "auth_enforced": True, "setup_required": False,
                           "user_count": 1, "mode": "owner-local"}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture
def fake_pubcast():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _FakePubCast)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_port
    finally:
        server.shutdown()
        server.server_close()


def test_when_pubcast_is_running_2i_opens_inside_it_and_starts_nothing(data_dir, fake_pubcast):
    run = subprocess.run([sys.executable, str(LAUNCHER), "--no-browser", "--port", str(_free_port()),
                          "--pubcast-port", str(fake_pubcast), "--data-dir", str(data_dir)],
                         cwd=ROOT, capture_output=True, text=True, timeout=20)
    assert run.returncode == 0, run.stdout + run.stderr
    assert f"http://127.0.0.1:{fake_pubcast}/2i" in run.stdout
    assert not data_dir.exists()  # nothing of its own was started or written


def test_a_running_standalone_2i_is_never_taken_for_pubcast(data_dir):
    first = _start(data_dir)
    try:
        second = Launcher("--data-dir", str(data_dir.parent / "second_folder"),
                          "--pubcast-port", str(first.port)).wait_ready()
        try:
            assert _request(second.port, "GET", "/api/2i/host")[0] == 200
        finally:
            second.stop()
        assert "inside it" not in second.output
    finally:
        first.stop()


def test_it_holds_the_data_folder_the_way_pubcast_does(data_dir):
    # PubCast (main.py) takes modules/data_folder_lock.py's lock on its data folder. 2i on its own
    # takes the same lock, so PubCast started later on that folder stops with a message naming 2i,
    # and a second 2i on the same folder stops too, instead of both writing it at once.
    host = _start(data_dir)
    try:
        probe = ("import sys; sys.path.insert(0, sys.argv[2]); from modules import data_folder_lock as d\n"
                 "try:\n    d.acquire(sys.argv[1], program='PubCast (main.py)')\n"
                 "except d.DataFolderBusyError as e:\n    print(e); raise SystemExit(3)\n")
        pubcast = subprocess.run([sys.executable, "-c", probe, str(data_dir), str(ROOT)],
                                 capture_output=True, text=True, timeout=20)
        assert pubcast.returncode == 3, pubcast.stdout + pubcast.stderr
        assert "already in use by 2i on its own" in pubcast.stdout
        second = subprocess.run([sys.executable, str(LAUNCHER), "--no-browser", "--port", str(_free_port()),
                                 "--pubcast-port", str(_free_port()), "--data-dir", str(data_dir)],
                                cwd=ROOT, capture_output=True, text=True, timeout=30,
                                env={k: v for k, v in os.environ.items() if not k.startswith("PUBCAST_")})
        assert second.returncode == 1, second.stdout + second.stderr
        assert "already in use by 2i on its own" in second.stderr
        # The first one is still answering.
        assert _request(host.port, "GET", "/api/auth/status")[0] == 200
    finally:
        host.stop()
    # Once 2i is closed, the folder is free for PubCast.
    from_after = subprocess.run([sys.executable, "-c",
                                 "import sys; sys.path.insert(0, sys.argv[2]); from modules import data_folder_lock as d; "
                                 "d.acquire(sys.argv[1], program='PubCast (main.py)').release()",
                                 str(data_dir), str(ROOT)], capture_output=True, text=True, timeout=20)
    assert from_after.returncode == 0, from_after.stderr


def test_without_the_host_packages_it_still_opens_offline(data_dir):
    # Make "import uvicorn" fail in the launcher's process, as on a computer without it.
    blocker = "import sys, runpy; sys.modules['uvicorn'] = None; sys.argv = sys.argv[1:]; runpy.run_path(sys.argv[0], run_name='__main__')"
    host = Launcher("--data-dir", str(data_dir), "--pubcast-port", str(_free_port()),
                    python_prefix=("-c", blocker))
    try:
        host.wait_ready(path="/standalone")
        assert _request(host.port, "GET", "/standalone")[0] == 200
        assert _request(host.port, "GET", "/api/auth/status")[0] == 404
    finally:
        host.stop()
    assert "offline, with no sign-in" in host.output
    assert not (data_dir / "users.db").exists()


def test_for_the_desktop_app_without_the_host_packages_it_stops_and_says_why(data_dir):
    # tools/desktop-2i asks for 2i with sign-in or nothing (--account-only): it carries its own
    # offline copy, so the launcher must not quietly open an account-less one in its place.
    blocker = "import sys, runpy; sys.modules['uvicorn'] = None; sys.argv = sys.argv[1:]; runpy.run_path(sys.argv[0], run_name='__main__')"
    env = {k: v for k, v in os.environ.items() if not k.startswith("PUBCAST_")}
    done = subprocess.run([sys.executable, "-c", blocker, str(LAUNCHER), "--no-browser", "--account-only",
                           "--port", str(_free_port()), "--pubcast-port", str(_free_port()),
                           "--data-dir", str(data_dir)],
                          cwd=ROOT, env=env, capture_output=True, text=True, timeout=60)
    assert done.returncode == 3, done.stdout + done.stderr
    assert "2i could not open with sign-in" in done.stdout
    assert "requirements-2i.txt" in done.stdout
    assert "offline" not in done.stdout
    assert not (data_dir / "users.db").exists()


def test_offline_and_account_only_together_are_refused(data_dir):
    done = subprocess.run([sys.executable, str(LAUNCHER), "--no-browser", "--offline", "--account-only",
                           "--port", str(_free_port()), "--pubcast-port", str(_free_port())],
                          cwd=ROOT, capture_output=True, text=True, timeout=30)
    assert done.returncode == 2, done.stdout + done.stderr


def test_for_the_desktop_app_closing_its_input_closes_2i_and_frees_the_folder(data_dir):
    # The app holds the launcher's standard input; when the app goes, for any reason, 2i closes
    # cleanly and lets go of the data folder.
    port = _free_port()
    env = {k: v for k, v in os.environ.items() if not k.startswith("PUBCAST_")}
    log = tempfile.TemporaryFile()
    process = subprocess.Popen([sys.executable, str(LAUNCHER), "--no-browser", "--account-only", "--exit-with-stdin",
                                "--port", str(port), "--pubcast-port", str(_free_port()), "--data-dir", str(data_dir)],
                               cwd=ROOT, env=env, stdin=subprocess.PIPE, stdout=log, stderr=subprocess.STDOUT)
    try:
        stop = time.monotonic() + 30
        while time.monotonic() < stop:
            try:
                if _request(port, "GET", "/api/auth/status")[0] == 200:
                    break
            except OSError:
                time.sleep(0.1)
        else:
            raise AssertionError("2i did not answer")
        _make_account(port)
        process.stdin.close()
        assert process.wait(20) == 0
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(10)
    with pytest.raises(OSError):
        _request(port, "GET", "/api/auth/status")
    freed = subprocess.run([sys.executable, "-c",
                            "import sys; sys.path.insert(0, sys.argv[2]); from modules import data_folder_lock as d; "
                            "d.acquire(sys.argv[1], program='PubCast (main.py)').release()",
                            str(data_dir), str(ROOT)], capture_output=True, text=True, timeout=20)
    assert freed.returncode == 0, freed.stderr
    assert (data_dir / "users.db").exists()


def test_offline_flag_skips_accounts(data_dir):
    host = Launcher("--offline", "--data-dir", str(data_dir), "--pubcast-port", str(_free_port()))
    try:
        host.wait_ready(path="/standalone")
        assert _request(host.port, "GET", "/api/auth/status")[0] == 404
    finally:
        host.stop()


def _css_files():
    # Every file the editor's style sheets point at, as the browser asks for it from /2i-assets/.
    import posixpath
    import re
    wanted = set()
    for sheet in (ROOT / "2i" / "2i-assets").glob("*.css"):
        for ref in re.findall(r"url\(\s*['\"]?([^'\")]+)", sheet.read_text(encoding="utf-8")):
            if not ref.startswith(("data:", "http:", "https:", "#")):
                wanted.add(posixpath.normpath(posixpath.join("/2i-assets", ref)))
    return sorted(wanted)


def test_every_file_the_style_sheets_need_is_served_on_its_own_and_offline(data_dir):
    files = _css_files()
    assert "/static/fonts/caveat-latin-700-normal.woff2" in files  # the "2i Hand" handwriting font
    host = _start(data_dir)
    offline = Launcher("--offline", "--data-dir", str(data_dir), "--pubcast-port", str(_free_port()))
    try:
        offline.wait_ready(path="/standalone")
        for port in (host.port, offline.port):
            for path in files:
                status, _, headers = _request(port, "GET", path)
                assert status == 200, (port, path)
                if path.endswith(".woff2"):
                    assert headers.get("content-type", headers.get("Content-Type", "")) == "font/woff2"
    finally:
        host.stop()
        offline.stop()


def _raw_post(port, path, payload: bytes, token, chunked=False):
    """POST raw bytes; with chunked=True no Content-Length is sent, as a streaming client would."""
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    headers = {"Host": f"127.0.0.1:{port}", "Content-Type": "application/json", "Authorization": "Bearer " + token}
    if chunked:
        conn.putrequest("POST", path, skip_host=True, skip_accept_encoding=True)
        for name, value in {**headers, "Transfer-Encoding": "chunked"}.items():
            conn.putheader(name, value)
        conn.endheaders()
        for start in range(0, len(payload), 65536):
            piece = payload[start:start + 65536]
            conn.send(b"%x\r\n%s\r\n" % (len(piece), piece))
        conn.send(b"0\r\n\r\n")
    else:
        conn.request("POST", path, payload, headers)
    response = conn.getresponse()
    response.read()
    conn.close()
    return response.status


def test_on_its_own_the_notes_panel_files_workspace_and_speech_answer(data_dir):
    """Added 2026-12-11: everything the editor calls that is 2i's own works with PubCast closed."""
    host = _start(data_dir)
    try:
        token = _make_account(host.port)
        chapter = {"index": 0, "title": "One", "lines": [
            "Ana Reyes pushed open the door of the Blackwood Hotel and shook the rain from her coat.",
            "\"You are late,\" said Marcus. He did not look up from the ledger."]}
        status, body, _ = _request(host.port, "POST", "/api/pubpartner/manuscript/commit",
                                   {"protocol_version": 1, "project_id": "solo1", "chapters": [chapter]}, token)
        assert status == 200 and body["chapters_indexed"] == [0], body
        status, body, _ = _request(host.port, "GET", "/api/pubpartner/manuscript/solo1/intelligence", token=token)
        assert status == 200 and "Marcus" in [e["name"] for e in body["entities"].get("character", [])], body
        # Generation goes through the writing partner; with no model reachable on this computer it says so,
        # and the editor falls back to the writer's own AI.
        status, body, _ = _request(host.port, "POST", "/api/pubpartner/manuscript/generate",
                                   {"project_id": "solo1", "context_lines": ["x"], "current_chapter": 0,
                                    "instruction": "go on"}, token)
        assert status == 503
        assert _request(host.port, "GET", "/api/pubpartner/manuscript/solo1/intelligence")[0] == 401
        status, body, headers = _request(host.port, "POST", "/api/foresight/files/export",
                                         {"text": "Hello from 2i", "format": "docx"}, token)
        assert status == 200 and isinstance(body, str) and body.startswith("PK")
        status, body, _ = _request(host.port, "POST", "/api/foresight/workspace/file",
                                   {"path": "notes/a.txt", "data": "aGVsbG8="}, token)
        assert status == 200 and body["size"] == 5, body
        status, body, _ = _request(host.port, "GET", "/api/foresight/workspace/files", token=token)
        assert status == 200 and body["files"] == [{"path": "notes/a.txt", "size": 5}]
        for path in ("/api/stt/status", "/api/tts/status"):
            status, body, _ = _request(host.port, "GET", path, token=token)
            assert status == 200 and "available" in body, (path, body)
        # The studio's program audio feed is PubCast's, not 2i's.
        assert _request(host.port, "GET", "/api/program-audio/events?after=-1", token=token)[0] == 404
    finally:
        host.stop()
    assert (data_dir / "workspace" / "files").is_dir()
    assert any((data_dir / "writers_room" / "intelligence").glob("*.sqlite3"))


def test_on_its_own_large_bodies_are_refused_with_or_without_a_length(data_dir):
    host = _start(data_dir)
    try:
        token = _make_account(host.port)
        big = b'{"text":"' + b"a" * (1_048_576 + 10) + b'","format":"txt"}'
        # Over the 1 MB default on an ordinary route, sent with and without a Content-Length.
        assert _raw_post(host.port, "/api/pubpartner/manuscript/voice-signal", big, token) == 413
        assert _raw_post(host.port, "/api/pubpartner/manuscript/voice-signal", big, token, chunked=True) == 413
        # The same size is allowed where 2i opens and exports files (44 MB there).
        assert _raw_post(host.port, "/api/foresight/files/export", big, token) != 413
    finally:
        host.stop()


def test_on_its_own_chat_and_its_archive_are_pubcasts_pages_on_the_same_rooms(data_dir):
    editor = (ROOT / "2i" / "writers-room-v22.html").read_text(encoding="utf-8")
    assert 'href="/2i/chat"' in editor            # the editor's Chat button, unchanged
    host = _start(data_dir)
    try:
        token = _make_account(host.port)
        # The same pages main.py serves at these addresses, byte for byte.
        for path, page in (("/2i/chat", "twoi_chat.html"), ("/2i/chat/archive", "twoi_chat_archive.html")):
            status, body, headers = _request(host.port, "GET", path)
            assert status == 200 and headers.get("content-type", "").startswith("text/html")
            assert body == (ROOT / "static" / page).read_text(encoding="utf-8"), path
        assert 'href="/2i/chat/archive"' in _request(host.port, "GET", "/2i/chat")[1]
        for name in ("world_chat.css", "world_chat_widget.js", "twoi_chat_archive.js", "reach_auth.js", "speech_client.js"):
            assert _request(host.port, "GET", "/static/" + name)[0] == 200, name
        # Someone not signed in is sent to /login by the chat pages; on its own that is the editor's account box.
        status, _, headers = _request(host.port, "GET", "/login?next=/2i/chat")
        assert status == 307 and headers.get("location") == "/2i"

        exact = "  Said in 2i on its own.\nSecond line.  "
        status, sent, _ = _request(host.port, "POST", "/api/chat/rooms/world/send", {"text": exact}, token)
        assert status == 200, sent
        status, room, _ = _request(host.port, "GET", "/api/chat/rooms/world?limit=10", token=token)
        assert status == 200 and room["room_id"] == "world"
        assert [m["text"] for m in room["recent_messages"]][-1] == exact
        # Written where PubCast's own Hub keeps the world room (modules/hub.py _log_path), so PubCast reads it too.
        log = data_dir / "logs" / "world.jsonl"
        assert json.loads(log.read_text(encoding="utf-8").splitlines()[-1])["text"] == exact

        # The Chat Archive: everything this account may read, in one verified package.
        assert _request(host.port, "POST", "/api/conversations/exports/all/zip")[0] == 401
        conn = http.client.HTTPConnection("127.0.0.1", host.port, timeout=10)
        conn.request("POST", "/api/conversations/exports/all/zip", None,
                     {"Host": f"127.0.0.1:{host.port}", "Authorization": "Bearer " + token})
        response = conn.getresponse()
        package = response.read()
        conn.close()
        assert response.status == 200 and response.getheader("cache-control") == "no-store"
        import io
        import zipfile
        with zipfile.ZipFile(io.BytesIO(package)) as bundle:
            assert json.loads(bundle.read("Rooms/world.jsonl").decode("utf-8").splitlines()[-1])["text"] == exact
            assert json.loads(bundle.read("PubPartner/transcripts.json")) == []
        status, raw, _ = _request(host.port, "POST", "/api/conversations/exports/all/raw", {}, token)
        assert status == 200 and raw["verified"]
        assert (data_dir / "exports" / "conversation_ownership" / "Library" / raw["export_name"] / "Rooms" / "world.jsonl").is_file()
        # A direct-message log only for its two people.
        assert _request(host.port, "GET", "/api/chat/dm/dmv2_x/export")[0] == 401
        assert _request(host.port, "GET", "/api/chat/dm/dmv2_x/export", token=token)[0] == 404
        # The personal mute list the chat's Mute button uses.
        status, mutes, _ = _request(host.port, "GET", "/api/speech/mutes", token=token)
        assert status == 200 and mutes["mutes"] == []

        # "Run Python" for a .py workspace file still opens a page saying the shell is PubCast's.
        files = (ROOT / "static" / "foresight_files.js").read_text(encoding="utf-8")
        assert "/static/foresight_shell.html?script=" in files
        status, body, _ = _request(host.port, "GET", "/static/foresight_shell.html?script=x")
        assert status == 200 and "Foresight shell" in body and 'href="/2i"' in body
    finally:
        host.stop()


def _websocket_handshake(port, host_header, token):
    with socket.create_connection(("127.0.0.1", port), timeout=10) as conn:
        conn.sendall((f"GET /ws/chat/world HTTP/1.1\r\nHost: {host_header}\r\nUpgrade: websocket\r\n"
                      "Connection: Upgrade\r\nSec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\n"
                      f"Sec-WebSocket-Version: 13\r\nAuthorization: Bearer {token}\r\n\r\n").encode())
        return conn.recv(200).split(b"\r\n", 1)[0].decode()


def test_on_its_own_chats_live_connection_answers_this_computer_only(data_dir):
    host = _start(data_dir)
    try:
        token = _make_account(host.port)
        assert " 101 " in _websocket_handshake(host.port, f"127.0.0.1:{host.port}", token)
        assert " 101 " not in _websocket_handshake(host.port, f"evil.example:{host.port}", token)
    finally:
        host.stop()


def test_on_its_own_without_chats_packages_the_editor_works_and_chat_says_what_to_install(data_dir):
    blocker = ("import sys, runpy; sys.modules['httpx'] = None; sys.argv = sys.argv[1:]; "
               "runpy.run_path(sys.argv[0], run_name='__main__')")
    host = Launcher("--data-dir", str(data_dir), "--pubcast-port", str(_free_port()),
                    python_prefix=("-c", blocker)).wait_ready()
    try:
        token = _make_account(host.port)
        assert _request(host.port, "GET", "/2i")[0] == 200
        assert _request(host.port, "GET", "/api/writers-room/config", token=token)[0] == 200
        for path in ("/2i/chat", "/2i/chat/archive"):
            status, body, _ = _request(host.port, "GET", path)
            assert status == 200 and "httpx" in body and "py -m pip install -r 2i\\requirements-2i.txt" in body and 'href="/2i"' in body, body[-400:]
    finally:
        host.stop()


def test_the_2i_package_list_copies_pubcasts_lines_and_covers_opening_files():
    pubcast = {line.strip() for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()}
    lines = [line.strip() for line in (ROOT / "2i" / "requirements-2i.txt").read_text(encoding="utf-8").splitlines()
             if line.strip() and not line.lstrip().startswith("#")]
    assert lines and all(line in pubcast for line in lines), [line for line in lines if line not in pubcast]
    names = {line.split(">")[0].split("<")[0].split("=")[0].split("[")[0].lower() for line in lines}
    formats = (ROOT / "modules" / "foresight_file_formats.py").read_text(encoding="utf-8")
    # The packages 2i's file opening imports when a PDF or a spreadsheet is opened.
    for package in ("pypdf", "openpyxl"):
        assert f"from {package} import" in formats
        assert package in names, package

"""2i's writing partner on its own (added 2026-12-11, piece 34).

The writing partner is the voice that answers in 2i; Alex and Jeremy each hand it
their part (Alex's packet, Jeremy's whisper) the way they do inside PubCast. These
tests start the real 2i launcher as its own process with a stand-in model server on
loopback. The stand-in always answers "Proof reply."; it proves the wiring and the
reply lengths sent for each pace, not what a real model writes.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from modules.pubpartner_provider import _reply_tokens
from modules.writing_pace import PACES, pace_settings, with_pace
from tests.test_2i_standalone_host import ROOT, Launcher, _free_port, _make_account, _request, data_dir  # noqa: F401


def test_the_three_paces_are_quick_talk_then_prose_then_writing_prose():
    assert list(PACES) == ["conversation", "prose", "writing_prose"]
    lengths = [PACES[name]["max_tokens"] for name in PACES]
    memories = [PACES[name]["max_memories"] for name in PACES]
    assert lengths == sorted(lengths) and len(set(lengths)) == 3
    assert memories == sorted(memories) and len(set(memories)) == 3
    # Collab's "Generate next" keeps the six memories it always had.
    assert PACES["prose"]["max_memories"] == 6
    assert pace_settings("nope") is None and pace_settings(None) is None
    provider = {"provider": "ollama", "model": "m"}
    assert with_pace(provider, "conversation") == {"provider": "ollama", "model": "m", "max_tokens": 192}
    assert provider == {"provider": "ollama", "model": "m"}  # the caller's dict is not changed
    assert with_pace({"provider": "ollama", "max_tokens": 50}, "writing_prose")["max_tokens"] == 50
    assert with_pace("ollama", "prose") == "ollama"
    assert with_pace(provider, None) == provider


def test_a_local_model_never_gets_more_than_its_own_reply_limit():
    assert _reply_tokens({"max_tokens": 896}, 512) == 512
    assert _reply_tokens({"max_tokens": 192}, 512) == 192
    assert _reply_tokens({}, 512) == 512
    assert _reply_tokens({"max_tokens": 2}, 512) == 16
    assert _reply_tokens({"max_tokens": "x"}, 1024) == 1024


class _StandIn:
    """A stand-in Ollama server: records each request, always answers "Proof reply."."""

    def __init__(self):
        self.requests = []
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def _send(self, obj):
                raw = json.dumps(obj).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self):
                self._send({"models": [{"name": "proof-model"}]} if self.path.startswith("/api/tags") else {"ok": True})

            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode() or "{}"
                owner.requests.append({"path": self.path, "body": json.loads(body)})
                if self.path.startswith("/api/chat"):
                    self._send({"message": {"role": "assistant", "content": "Proof reply."}, "done": True})
                else:
                    self._send({"response": "Proof reply.", "done": True})

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", _free_port()), Handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def reply_lengths(self):
        return [r["body"].get("options", {}).get("num_predict") for r in self.requests
                if r["path"].startswith(("/api/chat", "/api/generate"))]

    def close(self):
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture
def stand_in():
    server = _StandIn()
    yield server
    server.close()


def _turn(port, token, pace=None, text="How should Ana enter the hotel?", session=None, project="proofdoc"):
    body = {"messages": [{"role": "user", "content": text}],
            "friend": "alex", "session_id": session or f"writing_{pace or 'none'}", "project_id": project,
            "room_id": "writers-room", "allow_fallback": False, "content_kind": "writing_request",
            "task": {"mode": "manuscript", "audience": "private", "goal": "Help the author",
                     "manuscript_context": "Ana Reyes walked in.", "references": []}}
    if pace:
        body["pace"] = pace
    return _request(port, "POST", "/api/pubpartner/turns/live", body, token)


def test_on_its_own_the_writing_partner_answers_with_alex_and_jeremy_at_each_pace(data_dir, stand_in):
    host = Launcher("--data-dir", str(data_dir), "--pubcast-port", str(_free_port()),
                    env={"OLLAMA_HOST": f"http://127.0.0.1:{stand_in.port}"}).wait_ready()
    try:
        assert _request(host.port, "POST", "/api/pubpartner/turns/live", {"message": "hi"})[0] == 401
        token = _make_account(host.port)
        status, body, _ = _request(host.port, "GET", "/api/pubpartner/profiles/friend", token=token)
        assert status == 200 and "alex" in [p.get("id") for p in body.get("profiles", [])], body
        for pace in ("conversation", "prose", "writing_prose"):
            status, body, _ = _turn(host.port, token, pace)
            assert status == 200, body
            assert body["reply"] == "Proof reply." and body.get("pace") == pace, body
            fcp = body.get("fcp1") if isinstance(body.get("fcp1"), dict) else {}
            assert body.get("alex_bridge") or fcp.get("alex"), "no Alex packet"
            assert body.get("jeremy_whisper"), "no Jeremy whisper"
        assert stand_in.reply_lengths() == [192, 448, 896]
        chapter = {"index": 0, "title": "One", "lines": ["Ana Reyes pushed open the door of the Blackwood Hotel."]}
        assert _request(host.port, "POST", "/api/pubpartner/manuscript/commit",
                        {"protocol_version": 1, "project_id": "proofdoc", "chapters": [chapter]}, token)[0] == 200
        status, body, _ = _request(host.port, "POST", "/api/pubpartner/manuscript/generate",
                                   {"project_id": "proofdoc", "context_lines": ["Ana Reyes pushed open the door."],
                                    "current_chapter": 0, "instruction": "go on"}, token)
        assert status == 200 and body.get("pace") == "prose", body
        assert stand_in.reply_lengths()[-1] == 448
    finally:
        host.stop()
    assert "Traceback" not in host.output, host.output[-3000:]
    assert "PEQ on for 2i_only" in host.output, host.output[-3000:]


def _token_for(data_dir, user_id):
    """A sign-in for a second account, made with this data folder's own secret (as PubCast's auth makes one)."""
    secret = (data_dir / "secure" / "jwt_secret.txt").read_text(encoding="utf-8").strip()
    code = ("import sys; sys.path.insert(0, sys.argv[1]); from modules.auth import create_access_token; "
            "print(create_access_token({'sub': sys.argv[2], 'role': 'guest'}))")
    env = dict(os.environ, PUBCAST_JWT_SECRET=secret)
    return subprocess.run([sys.executable, "-c", code, str(ROOT), user_id], env=env, capture_output=True,
                          text=True, check=True).stdout.strip()


def test_on_its_own_one_writers_words_never_reach_another_account(data_dir, stand_in):
    """Found 2026-12-11: without per-account memory, Jeremy handed one writer's words to another account."""
    host = Launcher("--data-dir", str(data_dir), "--pubcast-port", str(_free_port()),
                    env={"OLLAMA_HOST": f"http://127.0.0.1:{stand_in.port}"}).wait_ready()
    try:
        writer = _make_account(host.port)
        for n, text in enumerate(("Please remember: my late dog was named Biscuit and he loved Pescadero beach.",
                                  "Remember that my dog Biscuit is why I write about the sea.")):
            assert _turn(host.port, writer, "conversation", text, f"w{n}", "doc")[0] == 200
        question = "What was my dog called, and where did he love to go?"
        assert _turn(host.port, writer, "conversation", question, "w3", "doc")[0] == 200
        visitor = _token_for(data_dir, "visitor")
        assert _turn(host.port, visitor, "conversation", question, "v1", "doc")[0] == 200
        assert _turn(host.port, visitor, "conversation", question, "v2", "otherdoc")[0] == 200
        prompts = [json.dumps(r["body"]) for r in stand_in.requests if r["path"].startswith(("/api/chat", "/api/generate"))]
        assert len(prompts) == 5
        assert "Biscuit" in prompts[2]  # the writer's own partner remembers
        assert "Biscuit" not in prompts[3] and "Biscuit" not in prompts[4]
    finally:
        host.stop()


def test_on_its_own_without_the_partners_packages_the_editor_works_and_says_what_to_install(data_dir):
    blocker = ("import sys, runpy; sys.modules['cryptography'] = None; sys.argv = sys.argv[1:]; "
               "runpy.run_path(sys.argv[0], run_name='__main__')")
    host = Launcher("--data-dir", str(data_dir), "--pubcast-port", str(_free_port()),
                    python_prefix=("-c", blocker)).wait_ready()
    try:
        token = _make_account(host.port)
        assert _request(host.port, "GET", "/2i")[0] == 200
        assert _request(host.port, "GET", "/api/writers-room/config", token=token)[0] == 200
        status, body, _ = _request(host.port, "POST", "/api/pubpartner/turns/live", {"message": "hi"}, token)
        assert status == 503
        assert "cryptography" in body["detail"] and "py -m pip install -r 2i\\requirements-2i.txt" in body["detail"], body
        assert _request(host.port, "GET", "/api/pubpartner/profiles/friend", token=token)[0] == 503
    finally:
        host.stop()


def test_the_local_model_launcher_can_start_2i_on_its_own_instead_of_pubcast(tmp_path):
    from argparse import Namespace

    import run_smollm
    pubcast = run_smollm.host_command(Namespace(twoi=False, port=8000, no_browser=False), tmp_path)
    assert pubcast[1].endswith("run_reach.py") and "--no-legacy-2i" in pubcast
    twoi = run_smollm.host_command(Namespace(twoi=True, port=28742, no_browser=True), tmp_path)
    assert twoi[1].replace("\\", "/").endswith("2i/open_2i.py")
    assert twoi[2:] == ["--port", "28742", "--data-dir", str(tmp_path), "--no-browser"]
    source = (run_smollm.ROOT / "run_smollm.py").read_text(encoding="utf-8")
    assert '"--2i", dest="twoi"' in source and "28742 if args.twoi else 8000" in source
    # In a copy without PubCast (the 2i branch), the same launcher starts 2i.
    assert 'args.twoi = args.twoi or (not args.pubpartner and not (ROOT / "run_reach.py").is_file())' in source


def test_2i_on_its_own_defaults_to_e4b_and_pubcast_keeps_e2b(monkeypatch, tmp_path):
    """Owner's choice, 2026-12-11: "Lets test both 4b in 2i and 2b in pub"; and "We said 2b q6 or 4" (PubCast stays
    E2B Q4). A missing E4B file stops 2i's start with both ways on; it is never swapped for E2B without saying so."""
    from types import SimpleNamespace

    import run_smollm
    from modules import default_model
    for name in ("PUBCAST_DEFAULT_MODEL", "PUBCAST_2I_DEFAULT_MODEL"):
        monkeypatch.delenv(name, raising=False)
    assert default_model.default_alias() == "gemma4-e2b"
    assert default_model.default_alias("2i") == "gemma4-e4b"
    monkeypatch.setenv("PUBCAST_2I_DEFAULT_MODEL", "gemma4-e2b-q6")
    assert default_model.default_alias("2i") == "gemma4-e2b-q6"
    monkeypatch.setenv("PUBCAST_2I_DEFAULT_MODEL", "Bad Alias!")
    assert default_model.default_alias("2i") == "gemma4-e4b"
    monkeypatch.delenv("PUBCAST_2I_DEFAULT_MODEL")

    models = tmp_path / "models"
    models.mkdir()
    monkeypatch.setattr(run_smollm, "ROOT", tmp_path)

    def args(twoi, model=None, twoi_model=None):
        return SimpleNamespace(twoi=twoi, model=model, twoi_model=twoi_model)

    # PubCast: the start file's model, or the default.
    assert run_smollm.model_alias(args(False, "gemma4-e2b", "gemma4-e4b")) == "gemma4-e2b"
    assert run_smollm.model_alias(args(False)) == "gemma4-e2b"
    # 2i on its own without the E4B file: the start stops and names both ways on.
    with pytest.raises(RuntimeError) as stopped:
        run_smollm.model_alias(args(True, "gemma4-e2b", "gemma4-e4b"))
    assert "install_local_model.ps1 (-Alias gemma4-e4b)" in str(stopped.value)
    assert "--2i-model gemma4-e2b" in str(stopped.value)
    with pytest.raises(RuntimeError):
        run_smollm.model_alias(args(True))
    # With the file there, 2i runs E4B; an explicit --model or --2i-model still wins (SmolLM's start file, a choice).
    (models / "gemma-4-E4B-it-Q4_0.gguf").write_bytes(b"x")
    assert run_smollm.model_alias(args(True, "gemma4-e2b", "gemma4-e4b")) == "gemma4-e4b"
    assert run_smollm.model_alias(args(True)) == "gemma4-e4b"
    assert run_smollm.model_alias(args(True, "smollm2")) == "smollm2"
    assert run_smollm.model_alias(args(True, "gemma4-e2b", "gemma4-e2b")) == "gemma4-e2b"

"""Jeremy's conductor on a real running PubCast (main.py's own start-up, hub, chat callback and BotManager), with a
stand-in Ollama server on this machine in place of the model. Nothing here reaches a provider that bills.

A person's line in the studio reaches the conductor; a character on the free local provider is invited to reflect
twice, asked whether it wants to share, says yes, and speaks in the room; Jeremy himself makes no model call (he is
not a chat bot, 2026-12-15); the offer is a try in Jeremy's case memory.
Written by Claude Opus 5.5 (AI, Anthropic), 2026-12-14.
"""
from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LONG = "I keep wondering whether the new lighting rig will be ready before the show on Friday night, honestly"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class FakeOllama(BaseHTTPRequestHandler):
    seen: list = []

    def log_message(self, *a):
        pass

    def _send(self, body):
        raw = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        self._send({"models": []} if self.path.startswith("/api/tags") else {"status": "Ollama is running"})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        FakeOllama.seen.append({"path": self.path, "body": body})
        text = json.dumps(body)
        if "Return ONLY a JSON object with decision" in text:
            answer = '{"decision": "accept"}'
        elif "Jeremy Cricket is inviting you to reflect" in text:
            answer = "First thought: the rig matters to the whole crew."
        elif "go deeper" in text:
            answer = "Deeper: I want everyone to know the rig is worth the wait."
        else:
            answer = "Nova here, sharing what I thought about the rig."
        if self.path == "/api/chat":
            self._send({"message": {"role": "assistant", "content": answer}, "done": True})
        else:
            self._send({"response": answer, "done": True})


SCRIPT = r'''
import asyncio, json, os, sys, time
from starlette.testclient import TestClient
import main
with TestClient(main.app) as c:
    assert main.app.state.jeremy_vessel["ok"], main.app.state.jeremy_vessel
    rc = main.app.state.room_conductor
    c.portal.call(main.hub.post_chat_message, "studio", "josie", os.environ["LINE"])
    deadline = time.time() + 40
    while time.time() < deadline:
        refl = rc._reflections.get("nova") or []
        if refl and refl[0].share_outcome:
            break
        time.sleep(0.2)
    time.sleep(1.0)
    r = (rc._reflections.get("nova") or [None])[0]
    hist = c.portal.call(main.hub.get_recent_history, "studio", 30)
    print("RESULT " + json.dumps({
        "reflection": None if r is None else {"initial": r.ai_initial_response, "deeper": r.ai_reflection,
                                              "outcome": r.share_outcome, "wants": r.wants_to_share},
        "lines": [{"user_id": m.get("user_id"), "text": m.get("text")} for m in hist],
        "decisions": list(rc._decisions),
        "situations": main.jeremy_cases.situations(),
        "free": rc.get_stats()["free_local_characters"],
    }))
'''


def _data_dir(tmp_path):
    data = tmp_path / "data"
    (data / "bots").mkdir(parents=True)
    (data / "bots" / "nova.json").write_text(json.dumps({
        "bot_id": "nova", "name": "Nova", "provider": "ollama", "model": "nova-test:latest", "api_key_env": "",
        "rooms": ["studio"], "system_prompt": "You are Nova, a test character.", "auto_reply": True,
        "mention_only": True}), encoding="utf-8")
    (data / "pubpartner" / "wardrobes").mkdir(parents=True)
    shutil.copyfile(ROOT / "data" / "pubpartner" / "wardrobes" / "jeremy.ppwear",
                    data / "pubpartner" / "wardrobes" / "jeremy.ppwear")
    return data


def test_a_persons_line_leads_to_a_reflection_shared_by_choice_on_a_free_local_model(tmp_path):
    data = tmp_path / "data"
    (data / "bots").mkdir(parents=True)
    (data / "bots" / "nova.json").write_text(json.dumps({
        "bot_id": "nova", "name": "Nova", "provider": "ollama", "model": "nova-test:latest", "api_key_env": "",
        "rooms": ["studio"], "system_prompt": "You are Nova, a test character.", "auto_reply": True,
        "mention_only": True}), encoding="utf-8")
    (data / "pubpartner" / "wardrobes").mkdir(parents=True)
    shutil.copyfile(ROOT / "data" / "pubpartner" / "wardrobes" / "jeremy.ppwear",
                    data / "pubpartner" / "wardrobes" / "jeremy.ppwear")

    FakeOllama.seen = []
    port = _free_port()
    server = ThreadingHTTPServer(("127.0.0.1", port), FakeOllama)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    env = {k: v for k, v in os.environ.items()
           if k not in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY")}
    env.update(PUBCAST_DATA_DIR=str(data), OLLAMA_HOST=f"http://127.0.0.1:{port}", LINE=LONG,
               PUBCAST_BOT_LLM_ROLE="studio", PYTHONUNBUFFERED="1")
    try:
        proc = subprocess.run([sys.executable, "-c", SCRIPT], cwd=ROOT, env=env, capture_output=True, text=True,
                              timeout=180)
    finally:
        server.shutdown()
    out = [line for line in proc.stdout.splitlines() if line.startswith("RESULT ")]
    assert proc.returncode == 0 and out, proc.stderr[-6000:] + proc.stdout[-2000:]
    result = json.loads(out[-1][len("RESULT "):])

    assert result["free"] == ["nova"]                                   # Jeremy is never his own target
    r = result["reflection"]
    assert r, json.dumps(result)[:3000] + "\nSEEN " + json.dumps(FakeOllama.seen)[:3000]
    assert r["initial"].startswith("First thought") and r["deeper"].startswith("Deeper")
    assert r["outcome"] == "completed" and r["wants"] is True
    assert any(line["user_id"] == "bot-nova" for line in result["lines"]), result["lines"]
    assert any(s["situation"] == "reflection share offer to nova" for s in result["situations"])
    assert any("asked nova whether it wants to share" in d["what"] for d in result["decisions"])

    bodies = [json.dumps(s["body"]) for s in FakeOllama.seen]
    assert any("Jeremy is asking whether you'd like to share" in b for b in bodies)
    nova_calls = [s["body"] for s in FakeOllama.seen if s["body"].get("model") == "nova-test:latest"]
    assert len(nova_calls) >= 3                                         # two reflection passes + the choice
    # Every call that carries words is Nova's. The only other call is the studio model's empty warm-up at start
    # (modules/llm_orchestrator.py _warm_studio), which is not Jeremy's.
    worded = [s for s in FakeOllama.seen if s["body"].get("messages") or s["body"].get("prompt")]
    assert all(s["body"].get("model") == "nova-test:latest" for s in worded), worded
    for s in FakeOllama.seen:                                           # Jeremy calls no model
        assert "You are Jeremy" not in json.dumps(s["body"])
        assert "conversational conscience and context broker" not in json.dumps(s["body"])


def test_on_the_real_server_through_http_with_sign_in(tmp_path):
    """uvicorn main:app, sign-in enforced, the owner's line sent over HTTP, the conductor's status read over HTTP."""
    import httpx
    from modules import auth as auth_module
    from modules.auth import create_access_token

    def call(base, method, path, **kw):
        tok = create_access_token({"sub": "josie", "role": "owner"})
        return httpx.request(method, base + path, headers={"Authorization": "Bearer " + tok}, timeout=15, **kw)

    data = _data_dir(tmp_path)
    FakeOllama.seen = []
    oport = _free_port()
    server = ThreadingHTTPServer(("127.0.0.1", oport), FakeOllama)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    env = {k: v for k, v in os.environ.items()
           if k not in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY")}
    env.update(PUBCAST_DATA_DIR=str(data), OLLAMA_HOST=f"http://127.0.0.1:{oport}", PUBCAST_ENFORCE_AUTH="1",
               PUBCAST_JWT_SECRET=auth_module._SECRET_KEY, PUBCAST_BOT_LLM_ROLE="studio", PYTHONUNBUFFERED="1")
    port = _free_port()
    log = open(data / "host.log", "w", encoding="utf-8")
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(port),
                             "--log-level", "info"], cwd=str(ROOT), env=env, stdout=log, stderr=subprocess.STDOUT)
    base = f"http://127.0.0.1:{port}"
    try:
        deadline = time.time() + 120
        while time.time() < deadline:
            assert proc.poll() is None, (data / "host.log").read_text()[-4000:]
            try:
                if httpx.get(base + "/health", timeout=0.5).status_code == 200:
                    break
            except httpx.RequestError:
                pass
            time.sleep(0.3)
        else:
            raise AssertionError("PubCast did not come up")

        assert httpx.get(base + "/api/internal/room-conductor/status", timeout=5).status_code in (401, 403)
        status = call(base, "GET", "/api/internal/room-conductor/status").json()
        assert status["jeremy_identity_vessel"]["ok"] is True, status["jeremy_identity_vessel"]
        assert status["stats"]["free_local_characters"] == ["nova"]
        assert status["stats"]["case_memory"] is True

        sent = call(base, "POST", "/api/chat/rooms/studio/send", json={"text": LONG})
        assert sent.status_code == 200, sent.text
        decisions, lines = [], []
        deadline = time.time() + 60
        while time.time() < deadline:
            stats = call(base, "GET", "/api/internal/room-conductor/status").json()["stats"]
            decisions = [d["what"] for d in stats["recent_decisions"]]
            lines = [m.get("user_id") for m in
                     call(base, "GET", "/api/chat/rooms/studio?limit=50").json().get("recent_messages", [])]
            if any("sharing its reflection: completed" in d for d in decisions) and "bot-nova" in lines:
                break
            time.sleep(0.5)
        assert any("asked nova whether it wants to share" in d for d in decisions), decisions
        assert any("sharing its reflection: completed" in d for d in decisions), decisions
        assert "bot-nova" in lines, lines
    finally:
        proc.terminate()
        try:
            proc.wait(15)
        except subprocess.TimeoutExpired:
            proc.kill()
        log.close()
        server.shutdown()

    logtext = (data / "host.log").read_text()
    assert "Jeremy's identity is in his vessel" in logtext, logtext[-3000:]
    # Jeremy is not a chat bot (Josie, 2026-12-15): he never answers on any model, and his identity is never sent
    # to one. Changed by Claude Opus 5.5 (AI, Anthropic), 2026-12-15.
    assert "RoomConductor registered character: jeremy" not in logtext
    for s in FakeOllama.seen:
        assert s["body"].get("model") != "google_gemma-3-1b-it-Q4_K_L:latest", s
        assert "conversational conscience and context broker" not in json.dumps(s["body"])

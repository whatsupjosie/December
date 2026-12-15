"""An authored cartridge's character reaches the model on every turn, and its memories stay with its creator.

Ported from pre-dec feat/pubpartner-cartridge-context-2026-11-22 (test blob 870abc9) and rebuilt on the real
pieces: the cartridge is made through the authenticated cartridge route (CartridgeStudio, init_cartridge), turns
go through PubPartnerSpine.run_turn, and the model is reached over HTTP at a local server that speaks Ollama's
API and records exactly what it was sent. No loader, spine or provider is replaced.
"""
from __future__ import annotations

import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx
import pytest
import yaml
from fastapi import FastAPI
from fastapi.testclient import TestClient

from modules.auth import create_access_token
from modules.pubpartner_cartridge_context import CartridgeContextBridge, CartridgeContextError
from modules.pubpartner_cartridges import create_pubpartner_cartridge_router
from modules.pubpartner_core import PubPartnerSpine
from modules.pubpartner_profiles import PubPartnerProfileStore
from modules.smollm_prompt import render_chat
from pubpartner.cartridge import load_cartridge

ROOT = Path(__file__).resolve().parents[1]
MODEL = "cartridge-check:latest"
SYNTH = "Nova once found a rare synth in her grandmother's attic."


def _auth(user: str) -> dict:
    return {"Authorization": "Bearer " + create_access_token({"sub": user, "role": "owner"})}


def _make(data_dir: Path, owner: str = "author") -> Path:
    """Create Nova the way PubPartner does (File > New cartridge), then author more of her by hand."""
    app = FastAPI()
    app.include_router(create_pubpartner_cartridge_router(data_dir))
    with TestClient(app) as client:
        r = client.post("/api/pubpartner/cartridges", headers=_auth(owner),
                        json={"name": "Nova", "summary": "A curious late-night radio host",
                              "cadence": "slow and crisp", "vocabulary": "radio slang"})
        assert r.status_code == 201, r.text
    folder = data_dir / "pubpartner" / "cartridges" / "nova"
    character = yaml.safe_load((folder / "character.yaml").read_text(encoding="utf-8"))
    character.update(values=["Never invent a guest's history"], boundaries=["Do not fabricate memories"],
                     tendencies=["Asks about the music people grew up with"])
    (folder / "character.yaml").write_text(yaml.safe_dump(character, sort_keys=False), encoding="utf-8")
    voice = yaml.safe_load((folder / "voice_profile.yaml").read_text(encoding="utf-8"))
    voice.update(verbal_tics=["Signs off with 'stay tuned'"], formality="casual")
    (folder / "voice_profile.yaml").write_text(yaml.safe_dump(voice, sort_keys=False), encoding="utf-8")
    appearance = yaml.safe_load((folder / "appearance.yaml").read_text(encoding="utf-8"))
    appearance.update(description="Silver headphones, a cardigan, ink on her fingers")
    (folder / "appearance.yaml").write_text(yaml.safe_dump(appearance, sort_keys=False), encoding="utf-8")
    with load_cartridge(folder) as cartridge:
        cartridge.memory.add(SYNTH, "episodic", importance=0.9)
    return folder


class _OllamaRecorder(BaseHTTPRequestHandler):
    """Answers the three Ollama calls PubPartner makes and keeps every /api/generate body."""

    def log_message(self, *args):  # keep test output clean
        pass

    def _send(self, payload: dict) -> None:
        body = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._send({"models": [{"name": MODEL}]} if self.path == "/api/tags" else {"ok": True})

    def do_POST(self):
        # BaseHTTPRequestHandler normalizes leading slashes in self.path.
        # Check the actual request target to model a strict Ollama endpoint.
        if self.requestline.split()[1] != "/api/generate":
            self.send_error(404)
            return
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.generated.append(body)
        self._send({"response": "Evening. Stay tuned."})


@pytest.fixture()
def ollama():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _OllamaRecorder)
    server.generated = []
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server
    server.shutdown()
    server.server_close()


async def _turn(spine, ollama, *, user, message, room="pubpartner", session="s1"):
    provider = {"provider": "ollama", "host": f"http://127.0.0.1:{ollama.server_port}", "model": MODEL}
    before = len(ollama.generated)
    result = await spine.run_turn(user_id=user, session_id=session, message=message, friend="nova",
                                  room_id=room, provider=provider, allow_fallback=False)
    assert result["provider_result"]["provider"] == "ollama" and result["provider_result"]["ok"], result["provider_result"]
    assert len(ollama.generated) == before + 1
    return result, ollama.generated[-1]["prompt"]


@pytest.mark.asyncio
async def test_character_reaches_the_model_on_every_turn_and_edits_reach_the_next(tmp_path, ollama):
    folder = _make(tmp_path)
    spine = PubPartnerSpine(tmp_path, companion_advisory_enabled=False)
    for message in ("Tell me about the synth", "What should we play next?"):
        result, prompt = await _turn(spine, ollama, user="author", message=message)
        assert result["cartridge_context"]["status"] == "ok"
        cartridge_line = next(line for line in prompt.splitlines() if line.startswith("cartridge="))
        sent = json.loads(cartridge_line[len("cartridge="):])
        assert sent["name"] == "Nova" and sent["summary"] == "A curious late-night radio host"
        assert sent["values"] == ["Never invent a guest's history"]
        assert sent["boundaries"] == ["Do not fabricate memories"]
        assert sent["voice"]["cadence"] == "slow and crisp" and sent["voice"]["vocabulary"] == "radio slang"
        assert sent["voice"]["verbal_tics"] == ["Signs off with 'stay tuned'"] and sent["voice"]["formality"] == "casual"
        assert sent["appearance"]["description"].startswith("Silver headphones")
        assert "cartridge when present" in prompt                       # the voice contract points the model at it
        f = json.loads(next(line for line in prompt.splitlines() if line.startswith("f="))[2:])
        assert "Value: Never invent a guest's history" in f["law"] and "Do not fabricate memories" in f["bound"]
        assert sum(c.casefold() == "vocabulary: radio slang" for c in f["cad"]) == 1   # not added twice
    assert SYNTH in prompt                                              # the creator's private turn recalls her memory

    character = yaml.safe_load((folder / "character.yaml").read_text(encoding="utf-8"))
    character["values"].append("Plays every request at least once")
    (folder / "character.yaml").write_text(yaml.safe_dump(character, sort_keys=False), encoding="utf-8")
    _, prompt = await _turn(spine, ollama, user="author", message="Anything new?")
    assert "Plays every request at least once" in prompt               # read fresh, no restart


@pytest.mark.asyncio
@pytest.mark.parametrize("user,room", [("stranger", "pubpartner"), ("author", "studio_stage")])
async def test_others_and_shared_rooms_get_the_character_but_not_her_memories(tmp_path, ollama, user, room):
    _make(tmp_path)
    spine = PubPartnerSpine(tmp_path, companion_advisory_enabled=False)
    result, prompt = await _turn(spine, ollama, user=user, message="Tell me about the synth", room=room)
    assert result["cartridge_context"]["status"] == "ok" and "cartridge=" in prompt
    assert "Never invent a guest's history" in prompt
    assert SYNTH not in prompt
    assert not any(m.get("src") == "cartridge_memory" for m in result["fcp1"]["m"])


@pytest.mark.asyncio
async def test_creator_check_holds_when_only_the_profile_is_changed(tmp_path, ollama):
    _make(tmp_path)
    profiles = PubPartnerProfileStore(tmp_path)
    profile = profiles.load_profile("friend", "nova", fallback_id="friend")
    profile["cartridge"]["created_by"] = "intruder"                    # appearance.yaml still says "author"
    profiles.save_profile("friend", "nova", profile)
    spine = PubPartnerSpine(tmp_path, companion_advisory_enabled=False)
    result, prompt = await _turn(spine, ollama, user="intruder", message="Tell me about the synth")
    assert SYNTH not in prompt and "Never invent a guest's history" in prompt


@pytest.mark.asyncio
async def test_local_chat_models_get_the_character_too(tmp_path):
    _make(tmp_path)
    spine = PubPartnerSpine(tmp_path, companion_advisory_enabled=False)
    turn = await spine.build_turn_packet(user_id="author", session_id="s1", message="Tell me about the synth",
                                         friend="nova", log_turn=False, prompt_mode="full")
    for profile in ("full", "compact"):
        _, system, _, _ = render_chat(turn, profile=profile)
        assert "Character: " in system and "Never invent a guest's history" in system
        assert "Character voice: " in system and "radio slang" in system and "stay tuned" in system
        assert "Character appearance: " in system and "Silver headphones" in system
        assert "Companion self-concept: A curious late-night radio host" in system


@pytest.mark.asyncio
async def test_broken_cartridge_is_reported_and_the_turn_still_saves_her_words(tmp_path):
    folder = _make(tmp_path)
    (folder / "character.yaml").write_text("name: Nova\n", encoding="utf-8")      # summary is required
    spine = PubPartnerSpine(tmp_path, companion_advisory_enabled=False)
    turn = await spine.build_turn_packet(user_id="author", session_id="s1", message="Still there?",
                                         friend="nova", log_turn=False)
    assert turn["cartridge_context"]["status"] == "error" and "summary" in turn["cartridge_context"]["error"]
    assert "cartridge" not in turn["fcp1"]
    restored = spine.vault.load(user_id="author", session_id="s1", source_id=turn["source"]["id"])
    assert restored.text == "Still there?"


def test_unregistered_friends_and_unsafe_registrations(tmp_path):
    bridge = CartridgeContextBridge(tmp_path)
    assert bridge.resolve("alex") is None and bridge.resolve("../nova") is None
    profiles = PubPartnerProfileStore(tmp_path)
    profiles.save_profile("friend", "bad", {"id": "bad", "cartridge": {
        "id": "nova", "format": "pubpartner-cartridge", "path": "../nova"}})
    with pytest.raises(CartridgeContextError, match="registration mismatch"):
        bridge.resolve("bad")


def test_reading_a_character_never_writes_to_the_cartridge(tmp_path):
    folder = _make(tmp_path)
    (folder / "memories.db").unlink()
    assert CartridgeContextBridge(tmp_path).resolve("nova")["name"] == "Nova"
    assert not (folder / "memories.db").exists()


def test_rejects_symlinked_cartridge_files(tmp_path):
    folder = _make(tmp_path)
    (tmp_path / "elsewhere.yaml").write_text((folder / "voice_profile.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    (folder / "voice_profile.yaml").unlink()
    (folder / "voice_profile.yaml").symlink_to(tmp_path / "elsewhere.yaml")
    with pytest.raises(CartridgeContextError, match="symlink"):
        CartridgeContextBridge(tmp_path).resolve("nova")



def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _launch(data_dir: Path, port: int, secret: str, *, inherited_dirs: dict[str, str] | None = None) -> subprocess.Popen:
    env = {**os.environ, "PUBCAST_JWT_SECRET": secret}
    for key in ("PUBPARTNER_DATA_DIR", "PUBCAST_DATA_DIR", "PUBCAST_ENFORCE_AUTH"):
        env.pop(key, None)
    if inherited_dirs:
        env.update(inherited_dirs)
    log = tempfile.TemporaryFile()      # a file, not a pipe: an unread pipe fills and stops the launcher
    proc = subprocess.Popen([sys.executable, "run_pubpartner.py", "--no-browser", "--port", str(port),
                             "--data-dir", str(data_dir)], cwd=ROOT, env=env,
                            stdout=log, stderr=subprocess.STDOUT)
    deadline = time.time() + 90
    while time.time() < deadline:
        if proc.poll() is not None:
            log.seek(0)
            raise AssertionError("PubPartner did not start:\n" + log.read().decode("utf-8", "replace"))
        try:
            if httpx.get(f"http://127.0.0.1:{port}/pubpartner", timeout=2).status_code == 200:
                return proc
        except httpx.HTTPError:
            time.sleep(0.3)
    proc.terminate()
    raise AssertionError("PubPartner did not answer within 90 seconds")


def _quit(proc: subprocess.Popen) -> None:
    proc.terminate()
    try:
        proc.wait(timeout=30)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()


def test_launcher_uses_selected_folder_for_vessel_and_auth(tmp_path, monkeypatch):
    import modules.auth as auth

    secret = secrets.token_urlsafe(48)
    monkeypatch.setattr(auth, "_SECRET_KEY", secret)
    selected = tmp_path / "selected"
    old_partner = tmp_path / "old-partner"
    old_cast = tmp_path / "old-cast"
    port = _free_port()
    proc = _launch(selected, port, secret, inherited_dirs={
        "PUBPARTNER_DATA_DIR": str(old_partner),
        "PUBCAST_DATA_DIR": str(old_cast),
    })
    try:
        policy = f"http://127.0.0.1:{port}/api/pubmanager/policy"
        assert httpx.get(policy, timeout=10).status_code == 401
        assert httpx.get(policy, headers=_auth("author"), timeout=10).status_code == 200
        assert (selected / "pubpartner" / "preflight_latest.json").is_file()
        assert (selected / "pubpartner" / "vessels" / "alex.pubpartner").is_file()
        assert (selected / "users.db").is_file()
        assert not old_partner.exists()
        assert not old_cast.exists()
    finally:
        _quit(proc)


def test_signed_in_turns_through_the_launched_program_carry_the_character_and_survive_a_restart(tmp_path, ollama, monkeypatch):
    """run_pubpartner.py as she starts it, sign-in enforced: make Nova, talk to her, quit, start again, talk again."""
    import modules.auth as auth

    secret = secrets.token_urlsafe(48)
    monkeypatch.setattr(auth, "_SECRET_KEY", secret)          # sign test tokens with the launched program's secret
    port = _free_port()
    base = f"http://127.0.0.1:{port}/api/pubpartner"
    provider = {"provider": "ollama", "host": f"http://127.0.0.1:{ollama.server_port}", "model": MODEL}
    body = {"session_id": "s1", "friend": "nova", "provider": provider, "allow_fallback": False}
    proc = _launch(tmp_path, port, secret)
    try:
        assert httpx.post(f"{base}/turns/live", json={**body, "message": "hi"}, timeout=30).status_code == 401
        r = httpx.post(f"{base}/cartridges", headers=_auth("author"), timeout=30,
                       json={"name": "Nova", "summary": "A curious late-night radio host",
                             "cadence": "slow and crisp", "vocabulary": "radio slang"})
        assert r.status_code == 201, r.text
        r = httpx.post(f"{base}/turns/live", headers=_auth("author"), json={**body, "message": "Who are you?"}, timeout=60)
        assert r.status_code == 200, r.text
        assert r.json()["cartridge_context"]["status"] == "ok" and r.json()["reply"]
    finally:
        _quit(proc)
    first = ollama.generated[-1]["prompt"]
    assert '"name":"Nova"' in first and '"vocabulary":"radio slang"' in first
    proc = _launch(tmp_path, port, secret)                       # quit and start again
    try:
        r = httpx.post(f"{base}/turns/live", headers=_auth("author"), json={**body, "message": "Still you?"}, timeout=60)
        assert r.status_code == 200, r.text
    finally:
        _quit(proc)
    assert len(ollama.generated) == 2
    line = lambda prompt: next(l for l in prompt.splitlines() if l.startswith("cartridge="))
    assert line(ollama.generated[-1]["prompt"]) == line(first)


def test_signed_in_ollama_diagnostic_accepts_host_with_trailing_slash(tmp_path, ollama, monkeypatch):
    import modules.auth as auth

    secret = secrets.token_urlsafe(48)
    monkeypatch.setattr(auth, "_SECRET_KEY", secret)
    port = _free_port()
    base = f"http://127.0.0.1:{port}/api/pubpartner"
    provider = {"provider": "ollama", "host": f"http://127.0.0.1:{ollama.server_port}/", "model": MODEL}
    headers = _auth("author")
    proc = _launch(tmp_path, port, secret)
    try:
        status = httpx.get(f"{base}/providers/status", params=provider, headers=headers, timeout=15)
        assert status.status_code == 200 and status.json()["model_available"]
        response = httpx.post(f"{base}/providers/test", headers=headers, timeout=30,
                              json={"provider": provider, "allow_fallback": False})
        assert response.status_code == 200
        result = response.json()
        assert result["ok"], result["provider_result"]
        assert result["provider_result"]["provider"] == "ollama"
        assert [request["model"] for request in ollama.generated] == [MODEL]
    finally:
        _quit(proc)

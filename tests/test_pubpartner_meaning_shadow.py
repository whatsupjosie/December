"""The Contextual Meaning Resolver runs on every PubPartner turn, in shadow.

Added 2026-12-14 by Claude Opus 5.5 (piece 38). Turns go through the real
PubPartnerSpine; the model is reached over HTTP at a local server that speaks
Ollama's API and records exactly what it was sent. Shadow means: the reading is
on the turn result and in the turn log (words replaced by refs), and none of it
is in the prompt the model receives.
"""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from modules.pubpartner_core import PubPartnerSpine
from modules.smollm_prompt import render_chat

MODEL = "meaning-check:latest"
MEANING_KEYS = ("ambiguity_remaining", "literal_reading", "information_request", "pubcast.meaning.v1")


class _OllamaRecorder(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, payload):
        body = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._send({"models": [{"name": MODEL}]} if self.path == "/api/tags" else {"ok": True})

    def do_POST(self):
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
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


def _provider(ollama):
    return {"provider": "ollama", "host": f"http://127.0.0.1:{ollama.server_port}", "model": MODEL}


@pytest.mark.asyncio
async def test_every_turn_carries_a_reading_that_never_reaches_the_model(tmp_path, ollama):
    spine = PubPartnerSpine(tmp_path, companion_advisory_enabled=False)
    message = "Why is that doing that?"
    result = await spine.run_turn(user_id="u1", session_id="s1", message=message, friend="alex",
                                  provider=_provider(ollama), allow_fallback=False,
                                  task={"attention": {"current_focus": "Connection Failed dialog", "confidence": .91}})
    assert result["provider_result"]["ok"], result["provider_result"]
    meaning = result["meaning_state"]
    assert meaning["schema"] == "pubcast.meaning.v1" and meaning["influence"] == "none"
    assert meaning["source_ref"] == result["source"]["id"]
    assert meaning["literal_reading"] == message
    assert meaning["referents"][0] == {"surface": "deictic", "target": "Connection Failed dialog",
                                       "confidence": .91, "source": "attention"}
    sent = ollama.generated[-1]["prompt"] + ollama.generated[-1].get("system", "")
    for key in MEANING_KEYS:
        assert key not in sent, key
    assert "meaning" not in result["fcp1"]


@pytest.mark.asyncio
async def test_local_model_prompt_is_unchanged_by_the_reading(tmp_path):
    spine = PubPartnerSpine(tmp_path, companion_advisory_enabled=False)
    turn = await spine.build_turn_packet(user_id="u1", session_id="s1", message="What is that?",
                                         friend="alex", log_turn=False)
    assert turn["meaning_state"]["information_request"]["need"] == "referent"
    for profile in ("full", "compact"):
        _, system, history, _ = render_chat(turn, profile=profile)
        for key in MEANING_KEYS:
            assert key not in system


@pytest.mark.asyncio
async def test_turn_log_keeps_the_reading_but_not_the_words(tmp_path):
    spine = PubPartnerSpine(tmp_path, companion_advisory_enabled=False)
    message = "That pelican in the harbour is enormous"
    await spine.build_turn_packet(user_id="u1", session_id="s1", message=message, friend="alex")
    logged = spine.list_turns(user_id="u1", session_id="s1")["turns"][-1]["meaning_state"]
    assert logged["literal_reading"] == "[source_ref_only]"
    assert logged["source_ref"] and logged["schema"] == "pubcast.meaning.v1"
    assert "pelican" not in json.dumps(logged)


@pytest.mark.asyncio
async def test_a_failing_resolver_never_blocks_a_turn(tmp_path, monkeypatch):
    spine = PubPartnerSpine(tmp_path, companion_advisory_enabled=False)

    def boom(**_):
        raise RuntimeError("broken reader")
    monkeypatch.setattr(spine.meaning_resolver, "resolve", boom)
    turn = await spine.build_turn_packet(user_id="u1", session_id="s1", message="Hello", friend="alex")
    assert turn["ok"] is True
    assert turn["meaning_state"] == {"status": "unavailable", "influence": "none",
                                     "error": "RuntimeError: broken reader"}


@pytest.mark.asyncio
async def test_private_lessons_reach_the_reader_on_private_turns_only(tmp_path):
    spine = PubPartnerSpine(tmp_path, companion_advisory_enabled=False)
    lesson = spine.relationship.add_lesson(user_id="u1", friend_id="alex", text="Call me Sam, never Samuel.",
                                           kind="identity", status="confirmed", confidence=.9)
    lesson_id = lesson["lesson"]["lesson_id"]
    private = await spine.build_turn_packet(user_id="u1", session_id="s1", message="Hi, it's Sam",
                                            friend="alex", log_turn=False)
    shared = await spine.build_turn_packet(user_id="u1", session_id="s2", message="Hi, it's Sam",
                                           friend="alex", room_id="studio-room-1", log_turn=False)
    private_refs = [r for r in private["meaning_state"]["evidence_refs"] if r.startswith("relationship:")]
    assert private_refs, private["meaning_state"]["evidence_refs"]
    assert private_refs == [f"relationship:{lesson_id}"]
    assert not any(r.startswith("relationship:") for r in shared["meaning_state"]["evidence_refs"])


@pytest.mark.asyncio
async def test_scoped_note_is_advisory_and_correctable(tmp_path, ollama):
    def open_store():
        return PubPartnerSpine(tmp_path, scoped_memory=True, companion_advisory_enabled=False)

    async def say(text):
        return await open_store().run_turn(user_id='u1', session_id='s1', message=text,
            friend='alex', room_id='phone', provider=_provider(ollama), allow_fallback=False)

    def save(note):
        return open_store().add_guidance(user_id='u1', kind='personal_meaning', text=note)['guidance']['id']

    first = save('Finch can mean a yacht\nBell can mean my cat')
    result = await say('Finch and Bell')
    state = result['meaning_state']
    assert state['ambiguity_remaining'] and state['influence'] == 'none'
    assert state['selected_meaning'] == 'Finch and Bell'
    assert state['information_request']['need'] == 'discriminating_context'
    assert len({ref for ref in state['evidence_refs'] if first in ref}) == 2
    assert 'yacht' in ollama.generated[-1]['prompt']
    assert 'yacht' not in json.dumps(state)
    second = save('Finch can mean a nickname')
    revised = await say('Finch')
    sent = ollama.generated[-1]['prompt']
    assert 'nickname' in sent and 'yacht' not in sent
    assert second in json.dumps(revised['meaning_state'])
    assert first not in json.dumps(revised['meaning_state'])
    save('forget Finch')
    withdrawn = await say('Finch')
    assert 'nickname' not in ollama.generated[-1]['prompt']
    assert not withdrawn['meaning_state']['ambiguity_remaining']
    assert 'personal_meaning:' not in json.dumps(withdrawn['meaning_state'])

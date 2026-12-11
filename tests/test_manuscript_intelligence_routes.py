"""2i manuscript intelligence routes (modules/manuscript_intelligence.py), 2026-12-11.

These drive the real router through FastAPI's TestClient with the same JSON
2i's writers-room-v22.html sends. Identity comes from a dependency override
keyed by a test header, so two writers can be exercised side by side. The
PubPartner spine is a recording stand-in: the real spine needs a model.
"""
from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

import modules.manuscript_intelligence as mi
from modules.route_security import current_identity

CH1 = [
    'Ana Reyes pushed open the door of the Blackwood Hotel and shook the rain from her coat.',
    '"You are late," said Marcus. He did not look up from the ledger.',
    '"The bridge was out," Ana replied. "I walked."',
    'The lobby smelled of wet wool and old money. Marcus closed the ledger.',
    '"Then you will want the room at the back," he said. "It is the only one left."',
    'Ana counted the keys on the board behind him. There were seven keys.',
]
DRIFT = [
    'Anna Reyes opened the ledger again.',
    '"You came back," said Marcus.',
    'Anna Reyes said nothing at all.',
]


class RecordingSpine:
    def __init__(self, text="First new line.\n\n```\n# heading\nSecond new line."):
        self.text = text
        self.calls = []

    async def run_turn(self, **kw):
        self.calls.append(kw)
        return {"provider_result": {"ok": True}, "friend_response": self.text}


def _identity(request: Request):
    return {"user_id": request.headers.get("x-test-user", "anon"), "role": "owner",
            "authenticated": True, "payload": None}


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(mi, "chosen_or_default", lambda data_dir, user: {"provider": "test", "user": user})
    app = FastAPI()
    router = mi.make_router(tmp_path)
    app.include_router(router)
    app.dependency_overrides[current_identity] = _identity
    spine = RecordingSpine()
    app.state.pubpartner_spine = spine
    client = TestClient(app)
    return client, spine, router, tmp_path


def _as(user):
    return {"x-test-user": user}


def _commit(client, user, chapters, project="novel", force=False):
    return client.post("/api/pubpartner/manuscript/commit", headers=_as(user), json={
        "protocol_version": 1, "user_id": "ignored-body-field", "project_id": project,
        "chapters": chapters, "force_reindex": force, "metadata": {"title": "T", "words": 1},
    })


def test_no_identity_is_refused(env):
    client, *_ = env
    r = client.post("/api/pubpartner/manuscript/commit",
                    json={"project_id": "novel", "chapters": [{"index": 0, "lines": CH1}]})
    assert r.status_code == 401
    assert client.get("/api/pubpartner/manuscript/novel/intelligence").status_code == 401


def test_commit_learns_and_hash_gate_skips_unchanged(env):
    client, *_ = env
    r = _commit(client, "josie", [{"index": 0, "title": "One", "lines": CH1}])
    assert r.status_code == 200, r.text
    assert r.json()["chapters_indexed"] == [0]
    intel = client.get("/api/pubpartner/manuscript/novel/intelligence", headers=_as("josie")).json()
    names = {e["name"] for e in intel["entities"].get("character", [])}
    assert {"Ana Reyes", "Marcus"} <= names, names
    first = intel["entities"]["character"][0]
    assert {"name", "aliases", "provenance"} <= set(first)
    assert {"authority", "confidence"} <= set(first["provenance"])
    health = client.get("/api/pubpartner/manuscript/novel/health", headers=_as("josie")).json()
    assert health["stats"]["entities"] >= 2
    assert health["model_available"] is True
    again = _commit(client, "josie", [{"index": 0, "title": "One", "lines": CH1}]).json()
    assert again["chapters_indexed"] == [] and again["chapters_skipped"] == [0]


def test_writers_are_kept_apart(env):
    client, _, router, tmp_path = env
    _commit(client, "josie", [{"index": 0, "lines": CH1}, {"index": 1, "lines": DRIFT}])
    other = client.get("/api/pubpartner/manuscript/novel/intelligence", headers=_as("guest-2")).json()
    assert other["entities"] == {} and other["flags"] == []
    flags = client.get("/api/pubpartner/manuscript/novel/intelligence", headers=_as("josie")).json()["flags"]
    assert flags, "the Ana/Anna drift should open a continuity flag"
    fid = flags[0]["flag_id"]
    assert {"flag_id", "message", "severity"} <= set(flags[0])
    assert client.post(f"/api/pubpartner/manuscript/novel/flags/{fid}/resolve",
                       headers=_as("guest-2")).status_code == 404
    assert client.post(f"/api/pubpartner/manuscript/novel/flags/{fid}/resolve",
                       headers=_as("josie")).json() == {"ok": True, "flag_id": fid}
    files = sorted(p.name for p in (tmp_path / "writers_room" / "intelligence").glob("*.sqlite3"))
    assert files == sorted(hashlib.sha256(u.encode()).hexdigest()[:32] + ".sqlite3"
                           for u in ("josie", "guest-2"))
    assert router.pipeline_for("josie").store is not router.pipeline_for("guest-2").store


def test_bad_input_is_refused_before_storage(env):
    client, *_ = env
    assert _commit(client, "josie", [{"index": 0, "lines": CH1}], project="../x").status_code == 422
    assert _commit(client, "josie", [{"index": 0, "lines": ["a"]}, {"index": 0, "lines": ["b"]}]).status_code == 422
    assert _commit(client, "josie", [{"index": 0, "lines": ["x" * 10001]}]).status_code == 413
    assert _commit(client, "josie", [{"index": 0, "lines": ["x"] * (mi.MAX_LINES + 1)}]).status_code == 413
    assert _commit(client, "josie", [{"index": True, "lines": ["x"]}]).status_code == 422
    r = client.post("/api/pubpartner/manuscript/commit", headers=_as("josie"), content=b"not json")
    assert r.status_code == 400
    health = client.get("/api/pubpartner/manuscript/novel/health", headers=_as("josie")).json()
    assert health["stats"]["chapters"] == 0


def test_removed_chapter_is_forgotten(env):
    client, *_ = env
    _commit(client, "josie", [{"index": 0, "lines": CH1}, {"index": 1, "lines": DRIFT}])
    h = client.get("/api/pubpartner/manuscript/novel/health", headers=_as("josie")).json()
    assert h["stats"]["chapters"] == 2 and h["stats"]["flags_open"] >= 1
    _commit(client, "josie", [{"index": 0, "lines": CH1}])
    h = client.get("/api/pubpartner/manuscript/novel/health", headers=_as("josie")).json()
    assert h["stats"]["chapters"] == 1
    assert h["stats"]["flags_open"] == 0


def test_voice_signal_builds_profile(env):
    client, *_ = env
    r = client.post("/api/pubpartner/manuscript/voice-signal", headers=_as("josie"), json={
        "project_id": "novel", "type": "rewritten", "ai_text": "She walked slowly to the door.",
        "human_text": "She went to the door.", "chapter_index": 0})
    assert r.status_code == 200, r.text
    # sample_count is weighted: the engine counts a rewrite as three samples.
    assert r.json()["sample_count"] == 3
    health = client.get("/api/pubpartner/manuscript/novel/health", headers=_as("josie")).json()
    assert health["stats"]["voice_signals"] == 1
    bad = client.post("/api/pubpartner/manuscript/voice-signal", headers=_as("josie"),
                      json={"project_id": "novel", "type": "liked", "ai_text": "x"})
    assert bad.status_code == 422


def test_generate_sends_intelligence_through_the_spine(env):
    client, spine, *_ = env
    _commit(client, "josie", [{"index": 0, "lines": CH1}])
    r = client.post("/api/pubpartner/manuscript/generate", headers=_as("josie"), json={
        "project_id": "novel", "context_lines": CH1[-2:], "current_chapter": 0,
        "instruction": "Marcus admits he lied."})
    assert r.status_code == 200, r.text
    assert r.json()["lines"] == ["First new line.", "Second new line."]
    call = spine.calls[-1]
    assert call["user_id"] == "josie" and call["room_id"] == "2i"
    # The writer's chosen AI, with the prose pace's reply length (modules/writing_pace.py, 2026-12-11).
    assert call["provider"] == {"provider": "test", "user": "josie", "max_tokens": 448}
    assert r.json()["pace"] == "prose"
    assert "Ana Reyes" in call["message"] and "Marcus admits he lied." in call["message"]
    assert "There were seven keys." in call["message"]


def test_generate_without_spine_or_with_bad_input(env):
    client, spine, *_ = env
    assert client.post("/api/pubpartner/manuscript/generate", headers=_as("josie"), json={
        "project_id": "novel", "context_lines": ["x"], "instruction": ""}).status_code == 422
    assert client.post("/api/pubpartner/manuscript/generate", headers=_as("josie"), json={
        "project_id": "novel", "context_lines": ["x"] * 51}).status_code == 422
    client.app.state.pubpartner_spine = None
    assert client.post("/api/pubpartner/manuscript/generate", headers=_as("josie"), json={
        "project_id": "novel", "context_lines": ["x"]}).status_code == 503


def test_correct_and_merge(env):
    client, *_ = env
    _commit(client, "josie", [{"index": 0, "lines": CH1}, {"index": 1, "lines": DRIFT}])
    chars = client.get("/api/pubpartner/manuscript/novel/intelligence",
                       headers=_as("josie")).json()["entities"]["character"]
    by = {c["name"]: c for c in chars}
    ana, anna = by["Ana Reyes"], by["Anna Reyes"]
    r = client.post("/api/pubpartner/manuscript/novel/correct", headers=_as("josie"),
                    json={"entity_id": ana["entity_id"], "attributes": {"role": "investigator"}})
    assert r.status_code == 200, r.text
    assert r.json()["entity"]["attributes"]["role"] == "investigator"
    assert r.json()["entity"]["provenance"]["authority"] == "user"
    corrected = r.json()["entity"]["entity_id"]
    assert corrected != ana["entity_id"], "a correction supersedes the old record"
    # The replaced id can no longer be corrected, so it cannot fork a second live record.
    assert client.post("/api/pubpartner/manuscript/novel/correct", headers=_as("josie"),
                       json={"entity_id": ana["entity_id"], "name": "Ana R."}).status_code == 404
    assert client.post("/api/pubpartner/manuscript/novel/correct", headers=_as("guest-2"),
                       json={"entity_id": corrected, "name": "X"}).status_code == 404
    m = client.post("/api/pubpartner/manuscript/novel/merge", headers=_as("josie"),
                    json={"survivor_id": corrected, "absorbed_id": anna["entity_id"]})
    assert m.status_code == 200, m.text
    assert "Anna Reyes" in m.json()["entity"]["aliases"]
    live = client.get("/api/pubpartner/manuscript/novel/intelligence",
                      headers=_as("josie")).json()["entities"]["character"]
    assert [c["name"] for c in live].count("Ana Reyes") == 1
    assert "Anna Reyes" not in [c["name"] for c in live]


def test_earlier_store_voice_signals_are_carried_and_left_unchanged(tmp_path, monkeypatch):
    legacy = tmp_path / "writers_room" / "intelligence.sqlite3"
    legacy.parent.mkdir(parents=True)
    db = sqlite3.connect(legacy)
    db.executescript(
        "CREATE TABLE signals(owner TEXT, project TEXT, id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT,"
        " ai_text TEXT, human_text TEXT, chapter_idx INTEGER, created REAL);"
        "CREATE TABLE chapters(owner TEXT, project TEXT, idx INTEGER, title TEXT, content TEXT, digest TEXT,"
        " updated REAL, PRIMARY KEY(owner,project,idx));")
    db.execute("INSERT INTO signals(owner,project,kind,ai_text,human_text,chapter_idx,created)"
               " VALUES('josie','novel','accepted','A line.',NULL,0,1.0)")
    db.execute("INSERT INTO signals(owner,project,kind,ai_text,human_text,chapter_idx,created)"
               " VALUES('someone-else','novel','rejected','Their line.',NULL,0,2.0)")
    db.commit()
    db.close()
    before = hashlib.sha256(legacy.read_bytes()).hexdigest()
    router = mi.make_router(tmp_path)
    store = router.pipeline_for("josie").store
    signals = store.list_voice_signals("novel")
    assert [s.ai_text for s in signals] == ["A line."]
    assert store.get_style_profile("novel").sample_count == 1
    assert store.get_meta("legacy_intelligence_sqlite3_imported") == "1"
    assert hashlib.sha256(legacy.read_bytes()).hexdigest() == before
    # A second router (a restart) does not import the same signals twice.
    again = mi.make_router(tmp_path).pipeline_for("josie").store
    assert len(again.list_voice_signals("novel")) == 1

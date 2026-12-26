"""Connect the existing three stores to the existing owner-only catalog (§9.5)."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient

from modules.auth import create_access_token
from modules.character_service import CharacterTranscriptStore, _private_thread
from modules.memory_engine import record_event
from modules.pubpartner_calibration import CalibrationStore
from modules.pubpartner_memory_map import build_memory_map


EXPECTED = {"calibration_interviews", "studio_memory_events", "private_character_transcripts"}
PRIVATE = ("fixture-account-zq", "fixture-character-zq", "fixture-thread-zq", "fixture-secret-zq")


def _populate(root):
    owner, character, label, secret = PRIVATE
    interviews = CalibrationStore(root)
    interview = interviews.start(user_id=owner, partner_id=character, mode="user")
    interviews.record(user_id=owner, interview_id=interview["id"], action="main_question", text=secret)
    interviews.save_audio(user_id=owner, interview_id=interview["id"], data=b"sample-fixture", content_type="audio/wav")
    characters = CharacterTranscriptStore(root)
    characters.register_thread(owner, character, label)
    thread = _private_thread(owner, character, label)
    characters.append(thread, owner, secret)
    characters.append(thread, character, "reply fixture")
    # A legacy thread can have messages without metadata: count it, never guess its owner.
    characters.append("fixture-legacy-thread", owner, secret)
    for kind in ("studio_event", "personal_ai"):
        record_event(root, session_id=label, project_id="pubcast", user_id=owner, room_id=label,
                     feature_id=kind, event_type="fixture", summary=secret, payload={"secret": secret})


def _snapshot(root: Path):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*")
            if p.is_file() and not p.name.endswith(("-shm", "-wal"))}


def _assert_catalog(report):
    stores = {s["id"]: s for s in report["stores"]}
    assert EXPECTED <= stores.keys()
    assert stores["calibration_interviews"]["counts"] == {"interviews": 1, "audio_samples": 1}
    assert stores["studio_memory_events"]["counts"] == {"events": 2}
    assert stores["private_character_transcripts"]["counts"] == {
        "messages": 3, "registered_threads": 1, "unregistered_message_threads": 1}
    assert all(stores[k]["ok"] for k in EXPECTED)
    for secret in (*PRIVATE, "fixture-legacy-thread", "reply fixture", "sample-fixture"):
        assert secret not in json.dumps(report)


def test_real_writers_and_read_only_catalog(tmp_path):
    _populate(tmp_path)
    before = _snapshot(tmp_path)
    _assert_catalog(build_memory_map(tmp_path))
    assert _snapshot(tmp_path) == before


def test_missing_damaged_legacy_and_linked_stores(tmp_path):
    empty = build_memory_map(tmp_path)
    stores = {s["id"]: s for s in empty["stores"]}
    assert EXPECTED <= stores.keys()
    assert all(stores[k]["ok"] is None and not stores[k]["exists"] for k in EXPECTED)
    assert not any(tmp_path.iterdir())
    path = tmp_path / "private_character_transcripts" / "conversations.sqlite3"
    path.parent.mkdir()
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE messages (thread_id TEXT NOT NULL, text TEXT)")
        db.execute("INSERT INTO messages VALUES (?, ?)", (PRIVATE[2], PRIVATE[3]))
    calibration = tmp_path / "pubpartner" / "calibration" / PRIVATE[0]
    calibration.mkdir(parents=True)
    (calibration / ("a" * 32 + ".json")).write_text(PRIVATE[3], encoding="utf-8")
    outside = tmp_path.parent / (tmp_path.name + "-outside")
    outside.mkdir()
    (outside / "pubcast_memory.db").write_text(PRIVATE[3], encoding="utf-8")
    (tmp_path / "memory").symlink_to(outside, target_is_directory=True)
    (calibration / "audio").symlink_to(outside, target_is_directory=True)
    report = build_memory_map(tmp_path)
    stores = {s["id"]: s for s in report["stores"]}
    assert stores["private_character_transcripts"]["counts"] == {
        "messages": 1, "registered_threads": None, "unregistered_message_threads": None}
    assert stores["private_character_transcripts"]["ok"] is True
    assert stores["calibration_interviews"]["ok"] is False
    assert stores["calibration_interviews"]["problems"] == [
        "1 damaged interview record(s) skipped", "1 file or folder(s) could not be safely read"]
    assert stores["studio_memory_events"]["ok"] is False
    assert not report["ok"]
    for secret in PRIVATE:
        assert secret not in json.dumps(report)
    assert str(outside) not in json.dumps(report)


def test_owner_catalog_on_standalone_host_and_startup(tmp_path, monkeypatch):
    import pubpartner_app
    _populate(tmp_path)
    monkeypatch.setattr(pubpartner_app, "DATA_DIR", tmp_path)
    monkeypatch.setattr(pubpartner_app, "TWOI_DIR", tmp_path / "no-2i")
    monkeypatch.setenv("PUBCAST_ENFORCE_AUTH", "1")
    with TestClient(pubpartner_app.app) as client:
        assert client.get("/api/pubpartner/memory").status_code == 401
        guest = create_access_token({"sub": "guest", "role": "guest"})
        owner = create_access_token({"sub": "owner", "role": "owner"})
        assert client.get("/api/pubpartner/memory", headers={"Authorization": f"Bearer {guest}"}).status_code == 403
        response = client.get("/api/pubpartner/memory", headers={"Authorization": f"Bearer {owner}"})
        assert response.status_code == 200, response.text
        _assert_catalog(response.json())
        status = json.loads((tmp_path / "pubpartner" / "memory_status.json").read_text())
        _assert_catalog(status)

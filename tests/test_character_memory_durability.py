"""A saved-memory acknowledgement requires a committed row on real storage."""
from contextlib import contextmanager

from fastapi import FastAPI
from starlette.testclient import TestClient

from modules import memory_routes
from modules.auth import create_access_token
from modules.universal_memory_system import UniversalMemorySystem


@contextmanager
def memory_client(system, monkeypatch):
    previous = memory_routes._memory_system
    monkeypatch.setenv("PUBCAST_ENFORCE_AUTH", "1")
    memory_routes.set_memory_instance(system)
    app = FastAPI()
    app.include_router(memory_routes.router)
    try:
        with TestClient(app) as client:
            yield client
    finally:
        memory_routes.set_memory_instance(previous)


def owner_headers():
    return {"Authorization": "Bearer " + create_access_token({"sub": "memory-test-owner", "role": "owner"})}


def test_unwritable_destination_is_not_acknowledged_or_recalled_as_saved(tmp_path, monkeypatch):
    # An ordinary file where the memory directory belongs makes the real SQLite
    # write fail. No store, HTTP response, or persistence result is mocked.
    blocker = tmp_path / "memory"
    blocker.write_text("Preserve this existing file.", encoding="utf-8")
    system = UniversalMemorySystem(data_dir=tmp_path)
    body = {"character_id": "stage-character", "content": "Keep the original blue lighting cue."}
    with memory_client(system, monkeypatch) as client:
        failed = client.post("/api/memory/store", headers=owner_headers(), json=body)
        assert failed.status_code == 503, failed.text
        assert "not saved" in failed.json()["detail"].lower()
        assert system.get_recent(body["character_id"]) == []
        assert blocker.read_text(encoding="utf-8") == "Preserve this existing file."
        blocker.rename(tmp_path / "preserved-obstruction.txt")
        saved = client.post("/api/memory/store", headers=owner_headers(), json=body)
        assert saved.status_code == 200, saved.text
        assert saved.json()["status"] == "stored"
        assert len(system.get_recent(body["character_id"])) == 1

    restarted = UniversalMemorySystem(data_dir=tmp_path)
    assert restarted.load_from_db() == 1
    rows = restarted.get_recent(body["character_id"])
    assert rows[0]["content"] == body["content"]
    assert rows[0]["memory_id"] == saved.json()["entry_id"]


def test_failed_save_cannot_evict_an_existing_durable_memory(tmp_path, monkeypatch):
    system = UniversalMemorySystem(max_entries_per_bank=1, data_dir=tmp_path)
    original = system.store("stage-character", "The confirmed cue remains blue.", importance=0.2)
    (tmp_path / "memory").rename(tmp_path / "preserved-memory")
    (tmp_path / "memory").write_text("Storage unavailable", encoding="utf-8")
    with memory_client(system, monkeypatch) as client:
        response = client.post("/api/memory/store", headers=owner_headers(), json={
            "character_id": "stage-character", "content": "An unsaved replacement cue.", "importance": 1.0,
        })
        assert response.status_code == 503, response.text
        memories = system.get_recent("stage-character")
        assert len(memories) == 1
        assert memories[0]["memory_id"] == original
        assert memories[0]["content"] == "The confirmed cue remains blue."


def test_api_cannot_claim_durable_storage_for_an_ephemeral_bank(monkeypatch):
    system = UniversalMemorySystem()
    with memory_client(system, monkeypatch) as client:
        response = client.post("/api/memory/store", headers=owner_headers(), json={
            "character_id": "stage-character", "content": "Requires durable memory.",
        })
        assert response.status_code == 503, response.text
        assert system.get_recent("stage-character") == []


def test_mounted_host_reports_failed_save_and_recovers_on_real_storage(tmp_path):
    from tests.host_lifespan_helpers import run_isolated_host

    run_isolated_host(r'''
import os
os.environ['PUBCAST_ENFORCE_AUTH'] = '1'
from pathlib import Path
from starlette.testclient import TestClient
from modules.auth import create_access_token
from modules.universal_memory_system import UniversalMemorySystem
import main

root = Path(os.environ['PUBCAST_DATA_DIR'])
headers = {'Authorization': 'Bearer ' + create_access_token({'sub': 'durability-owner', 'role': 'owner'})}
body = {'character_id': 'durability-character', 'content': 'The saved cue survives restart.'}
with TestClient(main.app) as client:
    before = client.post('/api/memory/store', headers=headers, json=body)
    assert before.status_code == 200, before.text
    memory_dir = root / 'memory'
    retained_dir = root / 'memory-before-unavailability'
    memory_dir.rename(retained_dir)
    memory_dir.write_text('Temporary storage obstruction', encoding='utf-8')
    try:
        failed = client.post('/api/memory/store', headers=headers, json={
            'character_id': body['character_id'], 'content': 'The retry must be durably stored once.'})
        assert failed.status_code == 503, failed.text
        assert 'not saved' in failed.json()['detail'].lower()
        assert client.get('/health').status_code == 200
        recent = client.get('/api/memory/durability-character/recent', headers=headers)
        assert recent.status_code == 200, recent.text
        assert recent.json()['count'] == 1
        assert recent.json()['memories'][0]['content'] == body['content']
    finally:
        memory_dir.rename(root / 'preserved-storage-obstruction.txt')
        retained_dir.rename(memory_dir)
    retry = client.post('/api/memory/store', headers=headers, json={
        'character_id': body['character_id'], 'content': 'The retry must be durably stored once.'})
    assert retry.status_code == 200, retry.text

restarted = UniversalMemorySystem(data_dir=root)
restarted.load_from_db()
rows = restarted.get_recent(body['character_id'])
assert len(rows) == 2, rows
assert {row['memory_id'] for row in rows} == {before.json()['entry_id'], retry.json()['entry_id']}
''', tmp_path)

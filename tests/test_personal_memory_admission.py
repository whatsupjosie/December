"""Authenticated private handoffs use the existing event store without fanout."""
import asyncio
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from starlette.testclient import TestClient

from modules import memory_engine, personal_ai_memory_api as api
from modules.alex_core import AlexCore
from modules.auth import create_access_token
from modules.context_block import ContextBlock, ContextKind, ContextSource
from modules.context_retriever import ContextRetriever
from modules.jeremy_cricket import JeremyCricket
from modules.memory_ingestor import MemoryIngestor
from modules.universal_memory_system import MemoryEntry, UniversalMemorySystem


def headers(user):
    return {"Authorization": "Bearer " + create_access_token({"sub": user, "role": "viewer"})}


@pytest.fixture
def private_host(tmp_path, monkeypatch):
    monkeypatch.setenv("PUBCAST_ENFORCE_AUTH", "1")
    previous = (api._data_dir, api._memory_system, api._ingestor, api._retriever)
    alex = AlexCore(user_id="default", data_dir=tmp_path / "alex")
    system = UniversalMemorySystem(data_dir=tmp_path)
    system.get_or_create_bank("pete")
    cricket = JeremyCricket("pete", tmp_path / "jeremy")
    asyncio.run(cricket.init())
    ingestor = MemoryIngestor(tmp_path, memory_system=system, alex=alex,
                             cricket_registry={"pete": cricket}, project_id="pubcast")
    api.configure_personal_memory_api(data_dir=tmp_path, memory_system=system, ingestor=ingestor)
    app = FastAPI()
    app.include_router(api.router)
    try:
        with TestClient(app) as client:
            yield SimpleNamespace(client=client, data=tmp_path, alex=alex, system=system,
                                  cricket=cricket, ingestor=ingestor)
    finally:
        api._data_dir, api._memory_system, api._ingestor, api._retriever = previous
        alex.shutdown()
        asyncio.run(cricket.close())


def post(host, user, text, **fields):
    return host.client.post("/api/personal-memory/write", headers=headers(user), json={
        "content": text, "memory_type": "emotion", "importance": .9,
        "project_id": "alpha", "room_id": "studio", "session_id": "one", **fields,
    })


def test_authenticated_private_emotional_imports_do_not_enter_other_memory_owners(private_host):
    host = private_host
    assert host.client.post("/api/personal-memory/write", json={"content": "No identity"}).status_code == 401
    for user in ("alice", "bob", "pete"):
        literal = user + " private emotional witness"
        response = post(host, user, literal, user_id="forged-owner")
        assert response.status_code == 200 and response.json()["accepted"] is True
        assert response.json()["scoped_user_id"] == user
        rows = memory_engine.recent_for_user(host.data, user_id=user)
        assert len(rows) == 1 and rows[0]["summary"] == literal
        assert rows[0]["payload"]["source_metadata"]["scoped_user_id"] == user
        assert rows[0]["payload"]["source_metadata"]["declared_user_id"] == "forged-owner"
    assert not [m for day in host.alex.memory._diary.values() for m in day]
    assert host.system.get_recent("pete") == []
    assert asyncio.run(host.cricket.count()) == 0
    assert memory_engine.recent_for_user(host.data, user_id="forged-owner") == []


def test_full_literal_and_private_project_scope_survive_fresh_adapters(private_host):
    host = private_host
    literal = "  Private witness café\n" + "same precise detail " * 850 + "FINAL_LITERAL_TAIL  "
    assert 800 < len(literal) <= 20000
    assert post(host, "alice", literal).json()["accepted"] is True
    assert post(host, "alice", "Private witness from another project", project_id="beta").json()["accepted"] is True
    assert post(host, "bob", "Private witness from another person").json()["accepted"] is True
    api.configure_personal_memory_api(data_dir=host.data,
                                     ingestor=MemoryIngestor(host.data, project_id="pubcast"))
    result = host.client.get("/api/personal-memory/query", headers=headers("alice"),
                             params={"query": "private witness", "project_id": "alpha"})
    assert result.status_code == 200
    assert [m["content"] for m in result.json()["memories"]] == [literal]
    recent = host.client.get("/api/personal-memory/recent", headers=headers("alice"), params={"project_id": "alpha"})
    assert [row["summary"] for row in recent.json()["memories"]] == [literal]
    other = host.client.get("/api/personal-memory/query", headers=headers("charlie"),
                            params={"query": "private witness", "project_id": "alpha"})
    assert other.json()["count"] == 0
    shared = memory_engine.context_summary(host.data, user_id="alice", project_id="alpha",
                                           session_id="one", room_id="studio")
    assert shared["recent_room_events"] == shared["recent_user_events"] == []
    assert ContextRetriever(host.data).retrieve("private witness", "alice", "alpha") == []


def test_private_context_cannot_borrow_a_named_characters_bank_or_project(private_host):
    host = private_host
    host.system.store("pete", "The public cast witness cue is indigo", importance=.9)
    post(host, "alice", "My private witness cue is blue")
    post(host, "alice", "My private witness cue belongs to beta", project_id="beta")
    result = host.client.get("/api/personal-memory/context", headers=headers("alice"),
                             params={"query": "witness cue", "project_id": "alpha", "character": "pete"})
    assert result.status_code == 200
    context = result.json()["context"]
    assert context.startswith("You are this user's assistant.")
    assert "cue is blue" in context and "beta" not in context and "indigo" not in context


def test_actual_storage_failure_is_not_accepted_or_cached_and_exact_retry_commits_once(private_host):
    host = private_host
    blocker = host.data / "memory"
    blocker.write_text("Preserve the obstruction.")
    literal = "The private retry witness remains exact."
    failed = post(host, "alice", literal)
    assert failed.status_code == 503 and "not saved" in failed.json()["detail"].lower()
    assert blocker.read_text() == "Preserve the obstruction."
    assert not [m for day in host.alex.memory._diary.values() for m in day]
    assert host.system.get_recent("pete") == []
    blocker.rename(host.data / "preserved-obstruction.txt")
    retry = post(host, "alice", literal)
    assert retry.status_code == 200 and retry.json()["accepted"] is True
    rows = memory_engine.recent_for_user(host.data, user_id="alice")
    assert len(rows) == 1 and rows[0]["summary"] == literal
    assert rows[0]["payload"]["block_id"] == retry.json()["entry_id"]
    repeat = post(host, "alice", literal)
    assert repeat.status_code == 200 and repeat.json()["accepted"] is False
    assert len(memory_engine.recent_for_user(host.data, user_id="alice")) == 1


def test_private_dedup_preserves_distinct_scope_and_nonascii_witnesses(private_host):
    host = private_host
    literal = "Same private witness in different contexts."
    for project, room, session in (("alpha", "one", "s1"), ("alpha", "two", "s2"), ("beta", "one", "s1")):
        response = post(host, "alice", literal, project_id=project, room_id=room, session_id=session)
        assert response.json()["accepted"] is True
    for text in ("灯りは青です。", "灯りは赤です。"):
        assert post(host, "alice", text).json()["accepted"] is True
    rows = memory_engine.recent_for_user(host.data, user_id="alice", limit=20)
    assert len(rows) == 5
    result = host.client.get("/api/personal-memory/query", headers=headers("alice"),
                             params={"query": "same private witness", "project_id": "alpha"})
    assert [m["content"] for m in result.json()["memories"]] == [literal, literal]


def test_private_retrieval_does_not_collapse_different_tails(private_host):
    prefix = "A private witness with the same opening " * 3
    texts = [prefix + "The ending is blue.", prefix + "The ending is red."]
    for text in texts:
        assert post(private_host, "alice", text).json()["accepted"] is True
    result = private_host.client.get("/api/personal-memory/query", headers=headers("alice"),
                                     params={"query": "private witness", "project_id": "alpha"})
    assert {m["content"] for m in result.json()["memories"]} == set(texts)


@pytest.mark.parametrize("marker", ["feature", "payload", "both"])
def test_legacy_private_markers_stay_out_of_actual_shared_readers_without_deleting_rows(tmp_path, marker):
    private = memory_engine.record_event(tmp_path, session_id="old", project_id="alpha", user_id="alice",
        room_id="studio", feature_id="personal_ai" if marker in {"feature", "both"} else "",
        event_type="context.emotional", summary="The old private witness stays private",
        payload={"source": "personal_ai"} if marker in {"payload", "both"} else {})
    public = memory_engine.record_event(tmp_path, session_id="old", project_id="alpha", user_id="alice",
        room_id="studio", event_type="cue", summary="The public witness cue remains available", payload={})
    before = memory_engine.recent_for_user(tmp_path, user_id="alice")
    assert {r["event_id"] for r in before} == {private["event_id"], public["event_id"]}
    for user in ("alice", "bob"):
        shared = memory_engine.context_summary(tmp_path, session_id="now", project_id="alpha", user_id=user, room_id="studio")
        assert [r["event_id"] for r in shared["recent_room_events"]] == [public["event_id"]]
        assert all(r["event_id"] != private["event_id"] for r in shared["recent_user_events"])
    generic = ContextRetriever(tmp_path).retrieve("witness", "alice", "alpha")
    assert [r.content for r in generic] == [public["summary"]]
    owner = ContextRetriever(tmp_path, private_user_only=True).retrieve("witness", "alice", "alpha")
    assert {r.content for r in owner} == {private["summary"], public["summary"]}
    assert memory_engine.recent_for_user(tmp_path, user_id="alice") == before


def test_nonpersonal_admission_retains_existing_configured_destinations(private_host):
    host = private_host
    block = ContextBlock.new("The stage actor reports a neutral emotional cue.",
        source=ContextSource.CHAT_TURN, kind=ContextKind.EMOTIONAL, author_id="pete",
        session_id="one", room_id="studio", project_id="alpha", importance=.9)
    result = asyncio.run(host.ingestor.ingest(block))
    assert result.accepted
    assert set(result.destination) == {"alex", "jeremy_cricket", "universal_memory", "memory_engine"}
    assert len([m for day in host.alex.memory._diary.values() for m in day]) == 1
    assert len(host.system.get_recent("pete")) == 1
    assert asyncio.run(host.cricket.count()) == 1


def test_shared_context_skips_legacy_private_character_entries(tmp_path):
    system = UniversalMemorySystem()
    bank = system.get_or_create_bank("stage")
    bank.add(MemoryEntry(content="A legacy private witness", source="personal_ai"))
    bank.add(MemoryEntry(content="A public witness cue", source="studio"))
    shared = ContextRetriever(tmp_path, system).retrieve("witness", "reader", "alpha", character_id="stage")
    assert [row.content for row in shared] == ["A public witness cue"]
    assert len(bank.all()) == 2, "The read filter does not delete historical entries"


def test_noncanonical_cricket_adapter_keeps_the_legacy_string_contract(tmp_path):
    class LegacyCricket:
        received = []

        async def remember(self, content, *, memory_type, importance, tags, source):
            self.received.append((content, memory_type, importance, tags, source))
            return 1

    cricket = LegacyCricket()
    block = ContextBlock.new("The ordinary emotional cue has a legacy recipient.",
        source=ContextSource.CHAT_TURN, kind=ContextKind.EMOTIONAL, author_id="stage",
        session_id="one", room_id="studio", project_id="alpha", importance=.9)
    result = asyncio.run(MemoryIngestor(tmp_path, cricket_registry={"stage": cricket}).ingest(block))
    assert result.accepted and "jeremy_cricket" in result.destination
    assert len(cricket.received) == 1 and cricket.received[0][0] == block.content
    assert type(cricket.received[0][1]) is str and cricket.received[0][1] == "emotion"


def test_personal_admission_without_session_still_commits_and_unowned_input_is_rejected(tmp_path):
    ingestor = MemoryIngestor(tmp_path, project_id="alpha")
    unowned = ContextBlock.new("A private witness without an owner", source=ContextSource.PERSONAL_AI,
                              kind=ContextKind.PREFERENCE, importance=.9)
    rejected = asyncio.run(ingestor.ingest(unowned))
    assert not rejected.accepted and rejected.destination == []
    owned = ContextBlock.new("A private witness without a session", source=ContextSource.PERSONAL_AI,
                            kind=ContextKind.PREFERENCE, author_id="alice", project_id="alpha", importance=.9)
    saved = asyncio.run(ingestor.ingest(owned))
    assert saved.accepted and saved.destination == ["memory_engine"]
    assert memory_engine.recent_for_user(tmp_path, user_id="alice")[0]["summary"] == owned.content


def test_mounted_host_private_admission_and_shared_reads_survive_real_storage_failure(tmp_path):
    from tests.host_lifespan_helpers import run_isolated_host

    run_isolated_host(r'''
import json
import os
from pathlib import Path
os.environ['PUBCAST_ENFORCE_AUTH'] = '1'
from starlette.testclient import TestClient
from modules.auth import create_access_token
from modules import memory_engine
import main

root = Path(os.environ['PUBCAST_DATA_DIR'])
def headers(user):
    return {'Authorization': 'Bearer ' + create_access_token({'sub': user, 'role': 'viewer'})}
literal = '  Mounted private admission witness ' + ('exact detail ' * 100) + 'LITERAL_TAIL  '
retry_literal = 'The mounted private retry witness commits once.'
with TestClient(main.app) as client:
    first = client.post('/api/personal-memory/write', headers=headers('alice'), json={
        'user_id': 'bob', 'content': literal, 'memory_type': 'emotion', 'importance': .9,
        'project_id': 'alpha', 'room_id': 'studio', 'session_id': 'one'})
    assert first.status_code == 200 and first.json()['accepted'], first.text
    assert first.json()['scoped_user_id'] == 'alice'
    other_project = client.post('/api/personal-memory/write', headers=headers('alice'), json={
        'content': 'A mounted private admission witness in beta', 'memory_type': 'emotion', 'importance': .9,
        'project_id': 'beta', 'room_id': 'studio', 'session_id': 'two'})
    assert other_project.status_code == 200 and other_project.json()['accepted'], other_project.text
    collision = client.post('/api/personal-memory/write', headers=headers('pete'), json={
        'content': 'The pete account private admission witness', 'memory_type': 'emotion', 'importance': .9,
        'project_id': 'alpha', 'room_id': 'studio', 'session_id': 'three'})
    assert collision.status_code == 200 and collision.json()['accepted'], collision.text
    assert not any('private admission witness' in m.content for day in main.alex_core_instance.memory._diary.values() for m in day)
    assert not any('private admission witness' in row['content'] for row in main.universal_memory_system.get_recent('pete'))
    own = client.get('/api/personal-memory/query', headers=headers('alice'),
        params={'query': 'private admission witness', 'project_id': 'alpha'})
    assert own.status_code == 200 and [m['content'] for m in own.json()['memories']] == [literal], own.text
    other = client.get('/api/personal-memory/query', headers=headers('bob'),
        params={'query': 'private admission witness', 'project_id': 'alpha'})
    assert other.status_code == 200 and other.json()['count'] == 0, other.text
    for user in ('alice', 'bob'):
        shared = client.get('/api/memory/context', headers=headers(user), params={
            'session_id': 'shared', 'project_id': 'alpha', 'room_id': 'studio'})
        assert shared.status_code == 200 and 'private admission witness' not in shared.text, shared.text

    memory_dir = root / 'memory'
    retained = root / 'memory-before-unavailability'
    memory_dir.rename(retained)
    memory_dir.write_text('Preserve the mounted obstruction.', encoding='utf-8')
    body = {'content': retry_literal, 'memory_type': 'emotion', 'importance': .9,
            'project_id': 'alpha', 'room_id': 'studio', 'session_id': 'retry'}
    try:
        failure = client.post('/api/personal-memory/write', headers=headers('alice'), json=body)
        assert failure.status_code == 503 and 'not saved' in failure.json()['detail'].lower(), failure.text
        assert client.get('/health').status_code == 200
        assert memory_dir.read_text() == 'Preserve the mounted obstruction.'
    finally:
        memory_dir.rename(root / 'preserved-mounted-obstruction.txt')
        retained.rename(memory_dir)
    retry = client.post('/api/personal-memory/write', headers=headers('alice'), json=body)
    assert retry.status_code == 200 and retry.json()['accepted'], retry.text

reopened = memory_engine.recent_for_user(root, user_id='alice', project_id='alpha')
assert len(reopened) == 2 and {r['summary'] for r in reopened} == {literal, retry_literal}
assert {r['payload']['block_id'] for r in reopened} == {first.json()['entry_id'], retry.json()['entry_id']}
''', tmp_path)

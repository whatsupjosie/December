"""Character memory: every character's memories survive a restart, and people never
become characters.

Found 2026-12-12 by restarting the real host: only the five built-in characters'
memories came back, and the memory read routes needed no sign-in. Reading the code
then showed that the personal AI memory route filed people's memories in character
banks, which the room conductor treats as characters. See USER_MANUAL.md,
"Character memory", and handoffs/CHARACTER_MEMORY_2026-12-12.md.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import FastAPI
from starlette.testclient import TestClient

from modules import memory_engine, memory_routes
from modules.auth import create_access_token
from modules.context_block import ContextBlock, ContextKind, ContextSource
from modules.memory_ingestor import MemoryIngestor
from modules.universal_memory_system import MemoryEntry, MemoryType, UniversalMemorySystem

BUILT_IN = ("pete", "repeat", "sir_purfluous", "jeremy", "default")


def _contents(system: UniversalMemorySystem, character_id: str) -> set:
    return {item["content"] for item in system.get_recent(character_id, 50)}


def _restart(data_dir: Path) -> UniversalMemorySystem:
    """Start the memory system the way main.py does at startup."""
    system = UniversalMemorySystem(data_dir=data_dir)
    for character_id in BUILT_IN:
        system.get_or_create_bank(character_id)
    system.load_from_db(data_dir)
    return system


def test_restart_brings_back_every_character(tmp_path: Path):
    first = UniversalMemorySystem(data_dir=tmp_path)
    first.store("newcast_character", "Likes the blue stage light", "preference", 0.8)
    first.store("pete", "The opening starts with music", "preference", 0.8)

    second = _restart(tmp_path)

    assert _contents(second, "newcast_character") == {"Likes the blue stage light"}
    assert _contents(second, "pete") == {"The opening starts with music"}


def test_restart_never_loads_other_events_or_people(tmp_path: Path):
    first = UniversalMemorySystem(data_dir=tmp_path)
    first.store("newcast_character", "Likes the blue stage light", "preference", 0.8)
    # Events filed under a character's id by other features are not its memories.
    memory_engine.record_event(tmp_path, session_id="default", project_id="default", user_id="newcast_character",
                               room_id="lobby", feature_id="sit", event_type="sit", summary="hotspot:sit")
    memory_engine.record_event(tmp_path, session_id="s1", project_id="pubcast", user_id="pete",
                               room_id="studio", feature_id="test", event_type="event",
                               summary="A person whose handle is pete was here")
    # A person's bank as the old code made it: a personal-AI memory, then a room line
    # the conductor saved because the bank existed.
    person = first.get_or_create_bank("ann")
    person.add(MemoryEntry(content="Ann's private note", memory_type=MemoryType.FACT, source="personal_ai"))
    person.add(MemoryEntry(content="Ann said hello in the lobby", memory_type=MemoryType.EPISODIC,
                           tags=["lobby", "conversation"], source="live_room"))

    second = _restart(tmp_path)

    assert _contents(second, "newcast_character") == {"Likes the blue stage light"}
    assert _contents(second, "pete") == set()
    assert second.get_bank("ann") is None
    assert "ann" not in second.character_ids()
    assert "ann" not in memory_engine.character_memory_ids(tmp_path)


def test_reading_never_creates_a_bank(tmp_path: Path):
    system = UniversalMemorySystem(data_dir=tmp_path)
    assert system.get_recent("nobody", 5) == []
    assert system.search("nobody", "anything", 5) == []
    assert system.get_bank("nobody") is None


def test_personal_ai_source_name_matches_the_memory_log():
    assert memory_engine.PERSONAL_AI_FEATURE_ID == ContextSource.PERSONAL_AI.value


def _block(author: str, text: str, *, kind: ContextKind = ContextKind.FACT,
           source: ContextSource = ContextSource.PERSONAL_AI) -> ContextBlock:
    return ContextBlock.new(content=text, source=source, kind=kind, author_id=author,
                            session_id="default", room_id="personal_ai", project_id="pubcast", importance=0.9)


async def test_people_stay_out_of_character_banks(tmp_path: Path):
    system = UniversalMemorySystem(data_dir=tmp_path)
    system.get_or_create_bank("pete")
    ingestor = MemoryIngestor(tmp_path, memory_system=system, project_id="pubcast")
    other_source = next(source for source in ContextSource if source is not ContextSource.PERSONAL_AI)

    person = await ingestor.ingest(_block("ann", "Ann prefers the late show and short cold opens"))
    character = await ingestor.ingest(_block("pete", "Pete keeps the jukebox on the second song", source=other_source))

    assert person.accepted
    assert "universal_memory" not in person.destination
    assert "memory_engine" in person.destination
    assert system.get_bank("ann") is None
    assert any(row["summary"] == "Ann prefers the late show and short cold opens"
               for row in memory_engine.recent_for_user(tmp_path, user_id="ann"))
    assert character.accepted
    assert "universal_memory" in character.destination
    assert "Pete keeps the jukebox on the second song" in _contents(system, "pete")


async def test_a_persons_code_memory_is_still_kept(tmp_path: Path):
    system = UniversalMemorySystem(data_dir=tmp_path)
    ingestor = MemoryIngestor(tmp_path, memory_system=system, project_id="pubcast")

    result = await ingestor.ingest(_block("ann", "def cue_lights():\n    return 'blue'  # Ann's lighting helper",
                                          kind=ContextKind.CODE))

    assert result.accepted
    assert result.destination == ["memory_engine"]
    assert system.get_bank("ann") is None


@pytest.fixture()
def memory_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    system = UniversalMemorySystem(data_dir=tmp_path)
    system.store("pete", "The opening starts with music", "preference", 0.8)
    previous = memory_routes._memory_system
    memory_routes.set_memory_instance(system)
    monkeypatch.setenv("PUBCAST_ENFORCE_AUTH", "1")
    app = FastAPI()
    app.include_router(memory_routes.router)
    try:
        yield TestClient(app), system
    finally:
        memory_routes.set_memory_instance(previous)


def _signed_in(user: str, role: str) -> dict:
    return {"Authorization": f"Bearer {create_access_token({'sub': user, 'role': role})}"}


def test_reading_memories_needs_sign_in(memory_client):
    client, _system = memory_client
    assert client.get("/api/memory/pete/recent").status_code == 401
    assert client.get("/api/memory/pete/search", params={"query": "music"}).status_code == 401


def test_only_owner_and_staff_read_or_add_character_memories(memory_client):
    client, system = memory_client
    viewer = _signed_in("ann", "viewer")

    assert client.get("/api/memory/pete/recent", headers=viewer).status_code == 403
    assert client.get("/api/memory/pete/search", params={"query": "music"}, headers=viewer).status_code == 403
    own = client.get("/api/memory/ann/recent", headers=viewer)
    assert own.status_code == 200 and own.json()["count"] == 0
    refused = client.post("/api/memory/store", headers=viewer,
                          json={"character_id": "ann", "content": "Now I am a character"})
    assert refused.status_code == 403
    assert system.get_bank("ann") is None

    for role in ("mod", "admin", "owner"):
        staff = _signed_in("stage_manager", role)
        recent = client.get("/api/memory/pete/recent", headers=staff)
        assert recent.status_code == 200
        assert recent.json()["memories"][0]["content"] == "The opening starts with music"
        assert client.get("/api/memory/pete/search", params={"query": "music"}, headers=staff).json()["count"] == 1

    owner = _signed_in("stage_manager", "owner")
    stored = client.post("/api/memory/store", headers=owner,
                         json={"character_id": "newcast_character", "content": "Likes the blue stage light"})
    assert stored.status_code == 200
    unknown = client.get("/api/memory/nobody/recent", headers=owner)
    assert unknown.status_code == 200 and unknown.json()["count"] == 0
    assert system.get_bank("nobody") is None

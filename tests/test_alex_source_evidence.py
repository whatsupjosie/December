"""Production evidence paths, with a temporary vessel and private diary."""
import asyncio
import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest

from modules.alex_jeremy_bridge import AlexJeremyBridge
from modules.alex_memory_backup import AlexMemoryBackup, LocalFolderBackend
from modules.emotional_orchestrator import EmotionalOrchestrator
from modules.jeremy_cases import JeremyCases, GREEN
from modules.memory_engine import local_node_id
from modules.pubpartner_vessel import PubPartnerVesselRuntime, VesselConflictError


def test_guess_cannot_confirm_itself_or_survive_withdrawal(tmp_path):
    path = tmp_path / "alex.pubpartner"
    runtime = PubPartnerVesselRuntime.create(path)
    memory = runtime.memory
    def event(kind, text, **kw):
        return memory.record_event(actor_id=kw.pop("actor", "u"), subject_id="u", event_type=kind,
                                   content=text, literalness="literal", **kw)
    turn = event("conversation.user_turn", "I just got home.", source_ref="turn7")
    guess = memory.propose_claim(event_id=turn.event_id, subject_id="u", predicate="mood",
                                 value="worn down", proactive_use=True)
    assistant = event("assistant.reply", "I think you are worn down", actor="alex")
    unsupported = memory.propose_claim(event_id=assistant.event_id, subject_id="u", predicate="guess",
                                       value="worn down", explicit_confirmation=True)
    assert unsupported.confidence == 0 and unsupported.support_count == 0
    parent = turn
    for i in range(20):
        assert not memory.retrieve_claims(subject_id="u", viewer_id="u", query="worn down")
        parent = event("summary", f"Probably worn down {i}", metadata={"source_event_ids": [parent.event_id]})
        assert "turn7" in parent.metadata["source_turn_ids"]
        for item in (parent, turn, event("assistant.reply", "worn down", actor="alex"),
                     event("character.line", "worn down"), event("recall", "worn down"),
                     event("silence", "..."), event("topic_change", "Let's talk about lunch.")):
            result = memory.add_evidence(guess.claim_id, event_id=item.event_id,
                                         independence_key=f"copy-{i}-{item.event_id}", explicit_confirmation=True)
            assert result.confidence == guess.confidence and result.support_count == 1
    with pytest.raises(FileNotFoundError):
        memory.withdraw_source(turn.event_id, subject_id="other")
    stale = tmp_path / "old.pubpartner"
    runtime.store.backup_to(stale)
    changed = memory.withdraw_source(turn.event_id, subject_id="u", replacement="I'm feeling energetic.")
    assert changed["withdrawn"] == 21
    assert memory.event(changed["replacement_id"]).content == "I'm feeling energetic."
    with pytest.raises(VesselConflictError):
        event("conversation.user_turn", "I just got home.", source_ref="turn7")
    restored = tmp_path / "restored.pubpartner"
    runtime.store.backup_to(restored)
    staged = tmp_path / "staged.pubpartner"
    from modules.pubpartner_vessel.__main__ import main
    assert main(["recover", str(stale), str(staged), "--decisions", str(path)]) == 0
    for location in (path, restored, staged):
        with sqlite3.connect(location) as db:
            db.execute("DROP TABLE memory_search_ready_v1")
        reopened = PubPartnerVesselRuntime.open(location)
        assert reopened.store.validate()["ok"]
        assert reopened.memory.claim(guess.claim_id).confidence == 0
        assert not reopened.memory.retrieve_events(subject_id="u", viewer_id="u", query="worn down")
        assert not reopened.memory.retrieve_claims(subject_id="u", viewer_id="u", query="worn down")
        assert reopened.memory.event(parent.event_id).content == ""


def test_two_readers_one_turn_no_boost():
    broker = EmotionalOrchestrator(clock=lambda: 1.0)
    def publish(source, turn):
        broker.publish_secondary(source=source, subject_id="u", session_id="s", event_id=turn,
                                 dimensions={"load": .6}, confidence=.5, provenance="test")
        return broker.adjudicate(subject_id="u", session_id="s")
    first = publish("eq", "a")
    assert publish("alex_affect", "a").confidence == first.confidence
    with pytest.raises(ValueError, match="unregistered"):
        publish("summary", "b")
    assert publish("eq", "b").confidence["load"] > first.confidence["load"]


def test_diary_recovery_and_shared_origin(tmp_path):
    uid = "../a/b"
    bridge = AlexJeremyBridge(tmp_path)
    backup = AlexMemoryBackup(tmp_path, LocalFolderBackend(tmp_path / "backup"))
    alex = bridge.alex_for(uid)
    for role in ("user", "user", "assistant", "character", "summary", "recall"):
        asyncio.run(bridge.process_user_turn(user_id=uid, session_id="s", project_id="p", room_id="r",
            text="I'm exhausted after the marathon", metadata={"source_id": "turn", "role": role}))
    assert alex.get_emotional_summary()["source_turn_ids"] == ["turn"]
    assert len(alex.get_recent_memories()) == 1
    assert backup.backup()["uploaded"] > 0
    node = local_node_id(tmp_path)
    assert backup.read(uid, backup.list_memories(uid)[0])["origin"]["node"] == node
    bridge.alex_backup = backup
    bridge.withdraw_turns(uid, {"turn"})
    assert not alex.get_recent_memories()
    bridge.shutdown()
    target = tmp_path / "other"
    engine = AlexMemoryBackup(target, backup.backend)
    assert engine.restore(uid)["restored"]
    after = AlexJeremyBridge(target)
    assert not after.alex_for(uid).get_recent_memories()
    after.shutdown()
    cases = JeremyCases(tmp_path / "system/system_memory.db")
    case = cases.open_case("test", "ref", "recovery")
    cases.record_try(case["id"], "Restart", GREEN)
    from modules.resident_backup import stage
    staged = stage(tmp_path, tmp_path / "recovery")
    assert local_node_id(staged) == node
    with pytest.raises(FileExistsError):
        stage(tmp_path, staged)
    with sqlite3.connect(staged / "system/system_memory.db") as db:
        assert set(db.execute("SELECT kind,node FROM case_origins")) == {("case", node), ("try", node)}


def test_signal_isolation_clear_and_authority(tmp_path):
    bridge = AlexJeremyBridge(tmp_path, authority_reviewer=lambda s: {"approved": True},
                             blackbox_logger=lambda root, event: None)
    pairs = [("a/b", "u"), ("a?b", "u"), ("a_b", "u"), ("a", "b_u"), ("A", "u"),
             ("a", "u"), ("x"*121, "a"), ("x"*122, "a"), ("cap-session", "cap-user")]
    assert len({str(bridge._signals_path(*pair)).casefold() for pair in pairs}) == len(pairs)
    def signal(uid):
        return bridge.signal_from_jeremy(user_id=uid, session_id="s", reason="private detail",
            room_state="tense", urgency="high", payload={"room_id":"r", "token":"secret-value",
            "requested_action":"freeze_actor", "data_handling":{"classification":"LIMITED"}})
    with ThreadPoolExecutor(2) as workers:
        packet, other = workers.map(signal, ("u", "v"))
    for file in tmp_path.rglob("*.json"):
        assert "private detail" not in file.read_text() and "secret-value" not in file.read_text()
    assert bridge._active_room_context(session_id="s", user_id="u", room_id="other") is None
    assert bridge._packet_expired(dict(packet, generated_at=float("nan")))
    bridge.assert_authority_action_allowed(packet, "freeze_actor")
    bridge.clear_packet(session_id="s", user_id="u")
    with pytest.raises(PermissionError):
        bridge.assert_authority_action_allowed(packet, "freeze_actor")
    bridge.assert_authority_action_allowed(other, "freeze_actor")
    bridge.clear_session(session_id="s")
    assert not list(bridge.bridge_dir.glob("signals_*.json"))
    bridge.shutdown()

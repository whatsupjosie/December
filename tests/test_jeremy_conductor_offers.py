"""Jeremy's conductor offers (modules/room_conductor.py), wired 2026-12-14.

Covers: free-local-only model calls, the two-pass reflection, asking a character
whether to share through BotManager.request_turn, the speaking-slot queue that
delivers a waiting share, memory-based conversation starters, the case memory
record of each offer, the plain-words decision log, and main.py's wiring.
No model, no network: the bot manager here is a stand-in.
Written by Claude Opus 5.5 (AI, Anthropic), 2026-12-14.
"""
import asyncio
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from modules.jeremy_cases import JeremyCases
from modules.models import BotConfig, BotProvider
from modules.room_conductor import (
    BotProviderAdapter, ConversationContribution, ConversationPriority, ConversationTriggerType,
    FreeLocalAdapters, RoomConductor, RoomConductorConfig, RoomSceneState, ScenePhase,
    determine_trigger_type, timing_allows, trigger_priority,
)
from modules.universal_memory_system import MemoryEntry, MemoryType, UniversalMemorySystem

ROOM = "studio"


def _cfg(bot_id, provider, rooms=(ROOM,), **kw):
    return BotConfig(bot_id=bot_id, name=bot_id.title(), provider=provider, model="m", api_key_env="",
                     rooms=list(rooms), system_prompt=f"You are {bot_id}.", **kw)


class FakeBM:
    """Stands in for BotManager: sessions, _call_provider and request_turn."""

    def __init__(self, configs, decision="accept", answers=None):
        self._sessions = {c.bot_id: SimpleNamespace(config=c, busy=False) for c in configs}
        self._background_bursts = {}
        self.decision = decision
        self.answers = list(answers or ["first thought", "deeper thought"])
        self.provider_calls = []
        self.turns = []

    async def _call_provider(self, config, prompt):
        self.provider_calls.append((config.bot_id, config.system_prompt, prompt))
        return self.answers.pop(0) if self.answers else "more"

    async def request_turn(self, bot_id, room, hint, *, actor, required):
        self.turns.append({"bot": bot_id, "room": room, "hint": hint, "actor": actor, "required": required})
        state = {"accept": "completed", "decline": "declined", "defer": "deferred"}[self.decision]
        return {"state": state}

    async def nudge(self, room_id, hint, bot_id=None):
        self.turns.append({"bot": "nudge", "room": room_id, "hint": hint})
        return True


class FakeHub:
    async def get_recent_history(self, room, limit=20):
        return []


def _conductor(bm, tmp_path, **kw):
    mem = UniversalMemorySystem()
    for cid in ("pete", "nova", "jeremy", "default"):
        mem.get_or_create_bank(cid)
    rc = RoomConductor(memory_system=mem, bot_manager=bm, hub=FakeHub(),
                       adapter_registry=FreeLocalAdapters(bm), config=RoomConductorConfig(), **kw)
    rc.set_case_memory(JeremyCases(tmp_path / "cases.db"))
    return rc


async def _settle(rc):
    for _ in range(20):
        await asyncio.sleep(0)
    if rc._tasks:
        await asyncio.gather(*list(rc._tasks))


LONG = "I keep wondering whether the new lighting rig will be ready before the show on Friday night"


def test_free_local_registry_excludes_billing_providers_and_jeremy():
    bm = FakeBM([_cfg("nova", BotProvider.OLLAMA), _cfg("pete", BotProvider.ANTHROPIC),
                 _cfg("jeremy", BotProvider.OLLAMA)])
    reg = FreeLocalAdapters(bm)
    assert reg.keys() == ["nova"]
    assert reg.get("pete") is None and reg.get("jeremy") is None and "nova" in reg


def test_adapter_refuses_a_billing_provider_and_offline_answers():
    bm = FakeBM([_cfg("pete", BotProvider.ANTHROPIC), _cfg("nova", BotProvider.OLLAMA)])
    assert asyncio.run(BotProviderAdapter(bm, "pete").complete([{"role": "user", "content": "hi"}])) == ""
    assert bm.provider_calls == []
    out = asyncio.run(BotProviderAdapter(bm, "nova").complete([{"role": "user", "content": "hi"}], "Be brief."))
    assert out == "first thought"
    bot, system_prompt, prompt = bm.provider_calls[0]
    assert system_prompt == "You are nova.\n\nBe brief."      # the character's own voice comes first
    assert prompt.endswith("You:") and "Jeremy Cricket: hi" in prompt

    from modules.bots import REPLY_WAS_OFFLINE

    class OfflineBM(FakeBM):
        async def _call_provider(self, config, prompt):
            REPLY_WAS_OFFLINE.set(True)
            return "canned line"
    assert asyncio.run(BotProviderAdapter(OfflineBM([_cfg("nova", BotProvider.OLLAMA)]), "nova")
                       .complete([{"role": "user", "content": "hi"}])) == ""


def test_reflection_takes_two_passes_and_the_character_is_asked_before_sharing(tmp_path):
    bm = FakeBM([_cfg("nova", BotProvider.OLLAMA), _cfg("pete", BotProvider.ANTHROPIC)])
    rc = _conductor(bm, tmp_path)

    async def go():
        result = await rc.process_conversation_turn(LONG, {"room_id": ROOM, "user_id": "u1"})
        await _settle(rc)
        return result
    result = asyncio.run(go())
    assert result["reflections_facilitated"] == 1
    assert [c[0] for c in bm.provider_calls] == ["nova", "nova"]        # pete bills: never called
    r = rc._reflections["nova"][0]
    assert (r.ai_initial_response, r.ai_reflection) == ("first thought", "deeper thought")
    assert len(bm.turns) == 1
    turn = bm.turns[0]
    assert turn["bot"] == "nova" and turn["actor"] == "system:jeremy" and turn["required"] is False
    assert "deeper thought" in turn["hint"] and "completely up to you" in turn["hint"]
    assert r.share_outcome == "completed" and r.wants_to_share and r.sharing_approved
    assert rc.orchestrator.state.active_speaker is None                 # slot given back
    tries = rc._cases.odds("reflection share offer to nova")["courses"]
    assert tries[0]["worked"] == 1
    assert any("asked nova whether it wants to share" in d["what"] for d in rc._decisions)


def test_a_declined_share_stays_private(tmp_path):
    bm = FakeBM([_cfg("nova", BotProvider.OLLAMA)], decision="decline")
    rc = _conductor(bm, tmp_path)

    async def go():
        await rc.process_conversation_turn(LONG, {"room_id": ROOM})
        await _settle(rc)
    asyncio.run(go())
    r = rc._reflections["nova"][0]
    assert r.share_outcome == "declined" and not r.wants_to_share and not r.sharing_approved
    assert rc._cases.odds("reflection share offer to nova")["courses"][0]["failed"] == 1


def test_a_share_waits_for_the_speaking_slot_then_the_watcher_delivers_it(tmp_path):
    bm = FakeBM([_cfg("nova", BotProvider.OLLAMA)])
    rc = _conductor(bm, tmp_path)

    async def go():
        busy = ConversationContribution("x", "pete", "talking", ConversationPriority.USER_DIRECTED, 1.0,
                                        estimated_duration=30)
        assert (await rc.orchestrator.request_speaking_slot(busy))[0]
        result = await rc.process_conversation_turn(LONG, {"room_id": ROOM})
        assert result["share_offers"] == [{"character": "nova", "queued": True}]
        await rc._drain_queue()
        await _settle(rc)
        assert bm.turns == []                                             # still pete's turn
        rc.orchestrator.state.speaking_until = time.time() - 1            # pete's slot runs out
        await rc._drain_queue()
        await _settle(rc)
    asyncio.run(go())
    assert [t["bot"] for t in bm.turns] == ["nova"]


def test_no_room_or_billing_character_means_no_share_offer(tmp_path):
    bm = FakeBM([_cfg("nova", BotProvider.OLLAMA, rooms=("greenroom",)), _cfg("pete", BotProvider.OPENAI)])
    rc = _conductor(bm, tmp_path)
    result = asyncio.run(rc.process_conversation_turn(LONG, {"room_id": ROOM}))
    assert result["reflections_facilitated"] == 0 and bm.provider_calls == [] and bm.turns == []


# ── starters ────────────────────────────────────────────────────────────────

def _mem(text, tags=(), mtype=MemoryType.FACT, importance=0.9, age_days=0.0, source="manual"):
    return MemoryEntry(content=text, memory_type=mtype, importance=importance, tags=list(tags),
                       source=source, created_at=time.time() - age_days * 86400)


def test_trigger_types_priority_and_timing_follow_the_older_file():
    assert determine_trigger_type(_mem("x", ["project"])) is ConversationTriggerType.PROJECT_CHECK_IN
    assert determine_trigger_type(_mem("x", ["success"])) is ConversationTriggerType.CELEBRATION_PROMPT
    assert determine_trigger_type(_mem("x", ["problem"])) is ConversationTriggerType.CONCERN_CHECK
    assert determine_trigger_type(_mem("x", mtype=MemoryType.EPISODIC)) is ConversationTriggerType.MEMORY_FOLLOW_UP
    assert determine_trigger_type(_mem("x", ["idea"])) is ConversationTriggerType.CREATIVE_INSPIRATION
    assert determine_trigger_type(_mem("x")) is ConversationTriggerType.RANDOM_MEMORY_SHARE
    # (0.4 + 0.9*0.3 + 0.2) * 0.9 for a concern from today
    assert trigger_priority(_mem("x", ["problem"]), ConversationTriggerType.CONCERN_CHECK) == pytest.approx(0.783)
    assert trigger_priority(_mem("x", age_days=3), ConversationTriggerType.RANDOM_MEMORY_SHARE) == pytest.approx(0.231)
    assert timing_allows("immediate", ScenePhase.RISING) and not timing_allows("immediate", ScenePhase.CLIMAX)
    assert timing_allows("next_break", ScenePhase.FALLING) and not timing_allows("next_break", ScenePhase.RISING)
    assert timing_allows("when_appropriate", ScenePhase.SILENCE) and not timing_allows("when_appropriate", ScenePhase.FALLING)


def test_quiet_room_offers_the_strongest_starter_as_a_choice_and_records_it(tmp_path):
    bm = FakeBM([_cfg("nova", BotProvider.OLLAMA), _cfg("pete", BotProvider.ANTHROPIC, rooms=(ROOM, "greenroom"))])
    rc = _conductor(bm, tmp_path)
    nova = rc.memory._banks["nova"]
    nova.add(_mem("the lighting rig was failing", ["problem", ROOM]))
    nova.add(_mem("a private thought", ["reflection"], source="jeremy_reflection", importance=1.0))
    nova.add(_mem("greenroom gossip", ["problem", "greenroom"]))
    rc.memory._banks["pete"].add(_mem("pete's big win", ["success"]))       # pete bills: never offered
    state = RoomSceneState(room_id=ROOM, phase=ScenePhase.SILENCE)

    outcome = asyncio.run(rc._offer_starter(state))
    assert outcome == "completed"
    assert len(bm.turns) == 1 and bm.turns[0]["bot"] == "nova"
    hint = bm.turns[0]["hint"]
    assert "the lighting rig was failing" in hint and "ask them rather than telling them" in hint
    assert "only a suggestion" in hint
    assert bm.provider_calls == []                       # the choice itself is made inside request_turn
    assert rc._cases.odds("conversation starter offer to nova")["courses"][0]["course"] == "offer a concern check starter"
    assert any("strongest" in d["why"] for d in rc._decisions)
    # the same memory is not offered twice; the private reflection and the other room's line never are
    assert asyncio.run(rc._offer_starter(state)) is None


def test_a_starter_waits_for_its_timing(tmp_path):
    bm = FakeBM([_cfg("nova", BotProvider.OLLAMA)])
    rc = _conductor(bm, tmp_path)
    rc.memory._banks["nova"].add(_mem("finish the set build", ["project"]))   # next_break
    assert asyncio.run(rc._offer_starter(RoomSceneState(room_id=ROOM, phase=ScenePhase.RISING))) is None
    assert asyncio.run(rc._offer_starter(RoomSceneState(room_id=ROOM, phase=ScenePhase.FALLING))) == "completed"


def test_tick_offers_a_starter_before_a_generic_nudge(tmp_path):
    bm = FakeBM([_cfg("nova", BotProvider.OLLAMA)])
    rc = _conductor(bm, tmp_path)
    rc.memory._banks["nova"].add(_mem("we finished the pilot episode", ["success"]))
    state = RoomSceneState(room_id=ROOM)
    state.opened_at = state.last_message_at = time.time() - 600            # long quiet room
    asyncio.run(rc._tick(state))
    assert [t["bot"] for t in bm.turns] == ["nova"] and state.last_nudge_at > 0
    state.last_nudge_at = 0
    asyncio.run(rc._tick(state))                                           # nothing left to offer
    assert bm.turns[-1]["bot"] == "nudge"
    stats = rc.get_stats()
    assert stats["free_local_characters"] == ["nova"] and stats["case_memory"] is True
    assert stats["starters_offered"][0]["kind"] == "celebration"


def test_main_wires_the_conductor_offers():
    src = (Path(__file__).resolve().parents[1] / "main.py").read_text(encoding="utf-8")
    assert "adapter_registry = FreeLocalAdapters(bot_manager)" in src
    assert "case_memory      = jeremy_cases" in src
    assert "conductor.schedule_conversation_turn(" in src
    assert "not bot_manager._is_machine(_uid)" in src


def test_running_app_has_the_free_local_registry_and_case_memory(main_module):
    rc = main_module.app.state.room_conductor
    assert isinstance(rc._adapters, FreeLocalAdapters)
    stats = rc.get_stats()
    assert stats["case_memory"] is True
    assert "jeremy" not in stats["free_local_characters"]

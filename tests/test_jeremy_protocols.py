"""Jeremy's protocols (modules/jeremy_protocols.py) and the Cases path in the manual map, 2026-12-15.

Her words, "Fix both": the starting library showed "Jeremy's protocols": 0 because nothing in this program wrote any,
and Show me could not find "Jeremy → Cases". Built by Claude Opus 5.5 (AI, Anthropic)."""
from __future__ import annotations

import asyncio
import re
from pathlib import Path

from modules.jeremy_protocols import PROTOCOLS, protocol_text, seed_protocols
from modules.system_memory import SystemMemory

ROOT = Path(__file__).resolve().parents[1]


def _entries() -> dict:
    text = (ROOT / "USER_MANUAL.md").read_text(encoding="utf-8")
    parts = re.split(r"^(#{1,4} .*)$", text, flags=re.M)
    out: dict = {}
    for i in range(1, len(parts), 2):
        title = parts[i].lstrip("#").strip().replace("**", "")
        out[title] = out.get(title, "") + parts[i + 1].replace("**", "").replace("`", "")
    return out


def test_every_protocol_sentence_is_still_in_the_manual_entry_it_names():
    """The protocols are worded from today's manual. When an entry changes, this says which protocol to update."""
    entries = _entries()
    stale = []
    for protocol in PROTOCOLS:
        for title, sentence in protocol["sentences"]:
            body = next((v for k, v in entries.items() if k == title or k.startswith(title)), None)
            if body is None or sentence not in body:
                stale.append((protocol["topic"], title, sentence[:60]))
    assert stale == []


def test_each_protocol_fits_what_the_starting_library_keeps():
    """case_library keeps the first 400 characters of a protocol; none is cut."""
    topics = [p["topic"] for p in PROTOCOLS]
    assert len(topics) == len(set(topics))
    assert all(0 < len(protocol_text(p)) <= 400 for p in PROTOCOLS)
    assert "proving_ground" not in topics and "avatar" not in topics


def test_a_fresh_start_seeds_them_once_and_keeps_an_owners_own(tmp_path):
    async def run():
        memory = SystemMemory(data_dir=tmp_path / "system")
        await memory.init()
        await memory.store_protocol(topic="timeout", content="The owner's own time-out rule.")
        first = await seed_protocols(memory)
        second = await seed_protocols(memory)
        timeout = await memory.get_protocols(topic="timeout", max_results=5)
        everything = await memory.get_protocols(max_results=50)
        return first, second, timeout, everything
    first, second, timeout, everything = asyncio.run(run())
    assert "timeout" in first["already_there"] and len(first["added"]) == len(PROTOCOLS) - 1
    assert second["added"] == []
    assert [p.content for p in timeout] == ["The owner's own time-out rule."]
    assert len(everything) == len(PROTOCOLS)


def test_the_starting_library_lists_jeremys_protocols(tmp_path):
    from modules.case_library import from_protocols

    async def run():
        memory = SystemMemory(data_dir=tmp_path / "system")
        await memory.init()
        await seed_protocols(memory)
    asyncio.run(run())
    listed = from_protocols(tmp_path / "system" / "system_memory.db")
    assert len(listed) == len(PROTOCOLS)
    assert all(r["source"] == "Jeremy's protocols" and r["situation"].startswith("protocol: ") for r in listed)


def test_a_path_label_is_found_when_every_step_is_on_the_page():
    from modules.manual_map import _holds

    page = "<button>Jeremy</button> section('cricketJeremy', 'Cases')"
    assert _holds(page, "Jeremy → Cases")
    assert not _holds("<button>Jeremy</button>", "Jeremy → Cases")
    assert _holds(page, "Jeremy") and not _holds(page, "Ban someone for good")


def test_the_automatic_security_entry_no_longer_sends_people_to_positions_for_the_cases():
    from modules.manual_map import ManualMap

    rows = [r for r in ManualMap().copy() if r["title"].startswith("Automatic security")]
    assert rows
    assert all(not (r["page"] == "/positions" and any("Cases" in c["label"] for c in r["controls"])) for r in rows)


# ---- Answering from them (2026-12-15) -------------------------------------------------------------------------------
import pytest  # noqa: E402

from modules.jeremy_protocols import AUTO_SECURITY_TOPICS, held_rule, rule_question  # noqa: E402


@pytest.mark.parametrize("words,topic", [
    ("How long does a day ban last?", "day_ban"),
    ("Why was I timed out without a warning?", "timeout"),
    ("Can someone freeze me without warning me first?", "warnings"),
    ("is the host allowed to boot me?", "warnings"),
    ("Who can ban someone?", "conduct"),
    ("what can a moderator do", "session_roles"),
    ("Who lets people in from the waiting room?", "entry"),
    ("Do I have to consent to being recorded?", "consent"),
    ("Can they still talk in the waiting room?", "waiting_room_chat"),
])
def test_rule_questions_find_their_protocol(words, topic):
    assert rule_question(words) == topic


@pytest.mark.parametrize("words", [
    "the characters keep forgetting what I told them", "my camera is black", "How do I share my screen?",
    "I was banned for no reason", "the lights in the bar flicker", "",
])
def test_anything_else_is_not_a_rule_question(words):
    assert rule_question(words) is None


def test_every_topic_the_matcher_names_is_a_protocol():
    from modules.jeremy_protocols import _CUES
    topics = {p["topic"] for p in PROTOCOLS}
    assert set(_CUES) == topics and set(AUTO_SECURITY_TOPICS.values()) <= topics


def test_the_answer_is_the_protocol_as_it_stands_in_his_store(tmp_path):
    async def run():
        memory = SystemMemory(data_dir=tmp_path / "system")
        await memory.init()
        await memory.store_protocol(topic="day_ban", content="The owner's own day-ban rule.")
        await seed_protocols(memory)
        return await held_rule(memory, "day_ban"), await held_rule(memory, None), await held_rule(None, "day_ban")
    own, none, no_store = asyncio.run(run())
    assert own["content"] == "The owner's own day-ban rule." and none is None and no_store is None


def test_jeremys_first_look_keeps_the_rule_that_applies_with_the_intake_item(tmp_path, monkeypatch):
    import main

    async def run():
        memory = SystemMemory(data_dir=tmp_path / "system")
        await memory.init()
        await seed_protocols(memory)
        monkeypatch.setattr(main, "system_memory", memory)
        burst = await main._jeremy_rule_for({"id": "J-1", "subject": "automatic security: burst ana",
                                             "summary": "One account sent 9 mutes, boots or other disciplinary commands"})
        signin = await main._jeremy_rule_for({"id": "J-2", "subject": "automatic security: guessing_address 1.2.3.4",
                                              "summary": "One connection failed to sign in 9 times"})
        crash = await main._jeremy_rule_for({"id": "J-3", "subject": "request R-1",
                                             "summary": "Asked for help; Jeremy Cricket's reading: the system itself may be failing."})
        return burst, signin, crash
    burst, signin, crash = asyncio.run(run())
    assert burst["topic"] == "warnings" and "Only after both can staff freeze them" in burst["content"]
    assert signin is None and crash is None


def test_the_conductor_keeps_the_rules_from_its_briefing(tmp_path):
    from modules.room_conductor import RoomSceneState
    assert RoomSceneState(room_id="studio").rules == []

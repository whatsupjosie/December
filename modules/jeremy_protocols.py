"""Jeremy's protocols: the rules he holds, seeded into his SystemMemory at every start.

Where they come from. The only place in her repositories that ever wrote Jeremy's protocols is The-Prime's
governance_waiting_room.py (August 2026), ``seed_default_protocols``: "GAP 4 — Protocol seed: seed_default_protocols()
populates SystemMemory on first boot so Jeremy can answer rule questions immediately." December kept SystemMemory and
the starting library that reads its protocols (blueprint 9.3: "Jeremy's protocols"), but not that seed, so a fresh
start had none.

What changed from The-Prime. Its eight rules were written for the program as it was in August, and several no longer
match it (a five-minute first time-out, the host and security as the only authorities, waiting-room chat kept apart).
Seeding them as written would give Jeremy rules the program does not follow. So each protocol here keeps The-Prime's
topic where the topic still exists, and its words are sentences copied from the user manual entry that holds that rule
today. tests/test_jeremy_protocols.py checks that every sentence is still in the entry it names, so when an entry
changes, the test says which protocol to bring up to date.

Left out, and why:
  - "proving_ground" (AIs walking a course before entry): no such course in this program and no manual entry.
  - "avatar" (customising in the waiting room lounge): no manual entry says this today.

Seeding adds a protocol only for a topic that has none yet, so a protocol the owner changed or added is never replaced,
and nothing is deleted. No AI. No network.

Built by Claude Opus 5.5 (AI, Anthropic), 2026-12-15.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List

logger = logging.getLogger("pubcast.jeremy.protocols")

# Each protocol: its topic, importance (The-Prime's where the topic is the same), tags, and its sentences, each with the
# manual entry it is copied from. Bold marks are left out of the sentences; nothing else is changed.
PROTOCOLS: List[Dict[str, Any]] = [
    {"topic": "entry", "importance": 9, "tags": ["entry", "waiting_room", "door", "airlock"],
     "sentences": [
         ("Joining a production as a visitor",
          "Sir Purfluous welcomes you and shows the host’s entry contract."),
         ("Letting people in from the waiting room",
          "People ask to come in on the waiting room page (address ending /airlock)."),
         ("Letting people in from the waiting room",
          "The owner and moderator accounts open their Cricket, then Waiting to be let in."),
         ("Letting people in from the waiting room", "Press Let in or Turn away."),
     ]},
    {"topic": "consent", "importance": 8, "tags": ["consent", "recording", "microphone", "airlock"],
     "sentences": [
         ("Joining a production as a visitor",
          "On the Airlock page, the required consent choices let you continue once the contract loads."),
         ("Sending your microphone to a production (participant audio)",
          "\"Consent to send and record your microphone is required\": tick the agreement box first."),
     ]},
    {"topic": "warnings", "importance": 9, "tags": ["warnings", "discipline", "freeze", "boot"],
     "sentences": [
         ("Warnings from the system",
          "Only after both can staff freeze them, send them to the waiting room for a time-out or a talking-to, "
          "or boot them."),
         ("Warnings from the system",
          "The owner, and anyone given Ban someone for good, can act without them."),
         ("Warnings from the system",
          "The count starts again each day, by the clock of the computer running PubCast."),
     ]},
    {"topic": "timeout", "importance": 9, "tags": ["timeout", "discipline", "cooldown", "waiting_room"],
     "sentences": [
         ("The waiting room for someone already inside",
          "Warnings come first for a time-out or a talking-to: both system warnings, the same day."),
         ("The waiting room for someone already inside", "A tune-up needs none."),
         ("The waiting room for someone already inside",
          "A time-out with a typed warning counts as a warning."),
         ("The waiting room for someone already inside",
          "Bring back (press twice in the Cricket) or End waiting room on the host panel ends a time-out or a "
          "tune-up early."),
     ]},
    {"topic": "day_ban", "importance": 9, "tags": ["ban", "discipline", "cooldown"],
     "sentences": [
         ("Banning for a day",
          "It opens only after all three, on the same day: a warning, a cool-down in the waiting room that they sat "
          "out (five minutes or more, not cut short), and then another warning."),
         ("Banning for a day", "It ends by itself after 24 hours."),
         ("Banning for a day",
          "The owner, and anyone given Ban someone for good, need no warnings first."),
     ]},
    {"topic": "conduct", "importance": 8, "tags": ["conduct", "rules", "removal", "pub_manager"],
     "sentences": [
         ("Crickets, the Cricket network and Jeremy: a working guide",
          "Kicking and banning are only ever done by a person; muting, holding and freezing are done automatically "
          "only with Pub Manager's approval."),
         ("What each position can do", "Ban someone from chat belongs to no position, like banning for good."),
     ]},
    {"topic": "session_roles", "importance": 8, "tags": ["roles", "positions", "permissions"],
     "sentences": [
         ("What each position can do",
          "Director: boot, let back in, mute, open a production, answer help requests, answer requests for whoever "
          "is in charge."),
         ("What each position can do", "Host: the same as the director, except opening a production."),
         ("What each position can do",
          "Security manager: boot, let back in, mute, answer security flags, read the log."),
         ("What each position can do", "Moderator: boot, mute, answer help requests."),
     ]},
    {"topic": "waiting_room_chat", "importance": 7, "tags": ["chat", "waiting_room", "microphone"],
     "sentences": [
         ("The waiting room for someone already inside",
          "the waiting room does not silence chat or microphones yet."),
         ("The waiting room for someone already inside", "Use Muted for chat and the microphone."),
     ]},
]


def protocol_text(protocol: Dict[str, Any]) -> str:
    """The protocol's words, as Jeremy holds them."""
    words = " ".join(sentence for _entry, sentence in protocol["sentences"])
    return words[:1].upper() + words[1:]


async def seed_protocols(system_memory: Any) -> Dict[str, Any]:
    """Add each protocol whose topic has none in SystemMemory yet. Returns what was added and what was already there."""
    added: List[str] = []
    there: List[str] = []
    for protocol in PROTOCOLS:
        if await system_memory.get_protocols(topic=protocol["topic"], max_results=1):
            there.append(protocol["topic"])
            continue
        await system_memory.store_protocol(topic=protocol["topic"], content=protocol_text(protocol),
                                           importance=protocol["importance"], tags=list(protocol["tags"]))
        added.append(protocol["topic"])
    return {"ok": True, "added": added, "already_there": there,
            "left_out": {"proving_ground": "no such course in this program", "avatar": "no manual entry says it"}}

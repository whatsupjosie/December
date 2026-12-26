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

Answering from them (2026-12-15). A rule question that reaches Jeremy is answered from the matching protocol, as it
stands in his store (so an owner's own wording is the one used), with no model: ``rule_question`` decides whether the
words ask about a rule and which topic, by the cue lists below, and ``held_rule`` reads that protocol. Where they are
used: the Cricket line (modules/cricket_line.py, Help me and Ask for Jeremy), Jeremy's first look at an intake item and
automatic security (main.py), and the conductor's room briefing (modules/room_conductor.py). The cue lists are
Claude's [C]; add to them.

Seeding adds a protocol only for a topic that has none yet, so a protocol the owner changed or added is never replaced,
and nothing is deleted. No AI. No network.

Built by Claude Opus 5.5 (AI, Anthropic), 2026-12-15.
"""
from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional, Tuple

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
         ("What each position can do",
          "Only the owner has it, until the owner gives it with Also give them…."),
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
    """Seed only a topic with no history; never reactivate a withdrawn or unresolved rule."""
    from .system_memory import ProtocolRevisionConflict
    added: List[str] = []
    there: List[str] = []
    for protocol in PROTOCOLS:
        if await system_memory.get_protocol_history(topic=protocol["topic"]):
            there.append(protocol["topic"])
            continue
        try:
            await system_memory.store_protocol(topic=protocol["topic"], content=protocol_text(protocol),
                                               importance=protocol["importance"], tags=list(protocol["tags"]),
                                               operation="establish", expected_revision=0,
                                               source=f"manual_seed:{protocol['topic']}")
        except ProtocolRevisionConflict:
            # Another startup or an owner wrote this topic after the read. Their history wins.
            there.append(protocol["topic"])
            continue
        added.append(protocol["topic"])
    return {"ok": True, "added": added, "already_there": there,
            "left_out": {"proving_ground": "no such course in this program", "avatar": "no manual entry says it"}}


# ---- Answering a rule question from the protocols -------------------------------------------------------------------
# [C] Claude's cue lists, 2026-12-15. Each cue is (pattern, weight); a topic needs a score of 2 or more, so one loose
# word is not enough. A phrase that names the rule outright weighs 2.
_CUES: Dict[str, List[Tuple[str, int]]] = {
    "day_ban": [(r"ban(?:ned)? for (?:a|the|one) day|day[- ]ban|banned (?:for )?24 hours|24[- ]hour ban", 2),
                (r"\bban(?:ned|s)?\b", 1), (r"\b(?:how long|when does it end|24 hours|tomorrow)\b", 1)],
    "timeout": [(r"time[- ]?outs?\b|timed out|cool[- ]?down|talking[- ]to|tune[- ]?up", 2),
                (r"\bbring (?:me|them|him|her|someone) back\b|\bsent (?:me|them|him|her) to the waiting room", 2),
                (r"\bwaiting room\b", 1), (r"\bhow long\b", 1)],
    "warnings": [(r"\bwarn(?:ing|ings|ed)?\b", 2), (r"\bfr(?:eeze|oze|ozen)\b", 1),
                 (r"\b(?:allowed to|can (?:they|he|she|staff|the host|a host|security)) (?:boot|freeze|kick)\b", 2),
                 (r"\bboot(?:ed|s)?\b|\bkick(?:ed|s)? (?:me|them|him|her|someone) out\b", 1)],
    "entry": [(r"\blets? (?:(?:me|us|them|him|her|people|someone) )?in\b|\bwaiting to be let in\b|\bturn(?:ed)? away\b", 2),
              (r"\bcan (?:i|we|they|people) (?:come|get) in\b", 2),
              (r"\bairlock\b|\bentry contract\b|\bget in(?:side)?\b|\bcome in\b|\bjoin (?:a|the) production\b", 1),
              (r"\bdoor\b|\bwho (?:lets|can let)\b", 1)],
    "consent": [(r"\bconsent\b|\bagreement box\b", 2),
                (r"\brecord(?:ed|ing)? (?:me|my)\b|\bsend my (?:mic|microphone)\b|\bcontract\b", 1)],
    "session_roles": [(r"\bsecurity manager\b|\bwhat (?:can|does) (?:a|the) (?:director|host|moderator)\b", 2),
                      (r"\b(?:director|host|moderator|position|positions)\b", 1),
                      (r"\bwho (?:can|may|is allowed to) (?:boot|mute|let|open|answer)\b", 2)],
    "conduct": [(r"\bwho (?:can|may|is allowed to) (?:kick|ban)\b|\bpub manager\b", 2),
                (r"\bautomatic(?:ally)? (?:mute|muted|hold|held|freeze|frozen)\b|\bban(?:ned)? from chat\b", 2),
                (r"\bkick(?:ed)?\b|\bban(?:ned)?\b|\bmuted\b", 1)],
    "waiting_room_chat": [(r"\b(?:chat|talk|be heard|microphone|mic)\b.{0,40}\bwaiting room\b", 2),
                          (r"\bwaiting room\b.{0,40}\b(?:chat|talk|heard|microphone|mic|mute|silence)\b", 2)],
}
_COMPILED = {topic: [(re.compile(p, re.I), w) for p, w in cues] for topic, cues in _CUES.items()}
# A question about how things are done here, not a report that something happened or a request for an action.
_ASKS = re.compile(r"\?\s*$|^\s*(?:can|may|could|is|are|am|do|does|did|will|would|should|who|what|when|why|how|"
                   r"where|which)\b|\b(?:allowed|rule|rules|policy|supposed to|how long|what happens|is it ok)\b", re.I)
# Automatic security's findings (modules/auto_security.py) and the rule each one touches.
AUTO_SECURITY_TOPICS = {"burst": "warnings", "chat_flood": "warnings"}


def rule_topic(words: str) -> Optional[str]:
    """The protocol topic these words are about, or None. Highest score wins; a tie goes to the topic listed first in
    the cue lists (the more particular rule)."""
    text = " ".join(str(words or "").replace("’", "'").split())
    best, best_score = None, 1
    for topic, cues in _COMPILED.items():
        score = sum(w for pattern, w in cues if pattern.search(text))
        if score > best_score:
            best, best_score = topic, score
    return best


def rule_question(words: str) -> Optional[str]:
    """The topic, when the words ask a question about a rule; None for anything else."""
    text = " ".join(str(words or "").split())
    if not text or not _ASKS.search(text):
        return None
    return rule_topic(text)


async def held_rule(system_memory: Any, topic: Optional[str]) -> Optional[Dict[str, Any]]:
    """The protocol Jeremy holds for a topic, as it stands in his store (the owner's own wording if they changed it)."""
    if system_memory is None or not topic:
        return None
    try:
        view = await system_memory.get_protocol_view(topic)
    except Exception:
        logger.exception("Jeremy's protocol %s could not be read", topic)
        return None
    if view["status"] != "active":
        return None
    return {"topic": topic, "content": view["content"], "id": max(view["active_ids"]),
            "source_ids": view["source_ids"], "revision": view["revision"], "scope": view["scope"],
            "legacy_intent": view["legacy_intent"]}


def protocol_situation(topic: str) -> str:
    """The same situation the starting library uses for a protocol (modules/case_library.from_protocols)."""
    return f"protocol: {topic}"


def protocol_course(content: str) -> str:
    """The same bounded identity the starting library uses, without cutting off rule qualifications."""
    from .system_memory import protocol_course_text
    return protocol_course_text(content)


def answer_text(rule: Dict[str, Any]) -> str:
    return (f"The rule on this, from Jeremy: {rule['content']} If that doesn't answer it, write back and a person will "
            "pick it up.")


__all__ = ["PROTOCOLS", "protocol_text", "seed_protocols", "rule_topic", "rule_question", "held_rule",
           "protocol_situation", "protocol_course", "answer_text", "AUTO_SECURITY_TOPICS"]

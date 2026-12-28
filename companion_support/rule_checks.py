"""Shared, offline Jeremy rule recognition for Cricket, PubPartner and Horizon."""
import json
import re
from typing import Dict, List, Optional, Tuple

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


TOPICS = frozenset(_CUES)
PREFIX = "jeremy_rule:"


def requested_topic(message, kind):
    # Cricket's topic recognizer also handles fragments. In conversation require
    # a direct question and a venue cue so ordinary personal questions stay private.
    if (kind != "message" or len(message) > 1000 or "`" in message
            or not re.match(r"^\s*(?:(?:alex|jeremy)[,:]?\s+)?(?:how|who|what|why|when|where|which|can|may|does|do|is|are|will)\b", message, re.I)
            or not re.search(r"\b(?:pubcast|pub manager|waiting room|day[- ]ban|24[- ]hour ban|entry contract|airlock|session roles?|security manager|automatic mute)\b", message, re.I)):
        return None
    topic = rule_question(message)
    return topic if topic in TOPICS else None


def request_on_horizon(node, topic):
    """Coalesce the same question by topic. No private words or executable requests."""
    if topic not in TOPICS or node.identity.role != "portable":
        raise ValueError("Invalid portable consultation")
    with node.store.transaction():
        node.store.db.execute("INSERT OR REPLACE INTO meta VALUES(?,?)",
                              (PREFIX + topic, json.dumps({"topic": topic, "status": "pending"})))


def briefings(node):
    with node.store.lock:
        return [json.loads(row[1]) for row in node.store.db.execute(
            "SELECT key,value FROM meta WHERE key GLOB ? ORDER BY key", (PREFIX + "*",))
            if row[0][len(PREFIX):] in TOPICS]

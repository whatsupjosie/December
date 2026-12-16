"""The stepping-stone shape of a case in Jeremy's memory, and how close two cases are.

Josie's words this is built on:

    2026-12-12: "Higher end it can still be programmatic. It can just be programmed to basically try to operate through
    metaphor, logicking its way through accurate examples, determining a best probabilistic course."

    2026-11-27: recall should be "a proximity search", not "just a word search", "like a series of Venn diagrams".
    "Every memory is a stepping stone to and from somewhere."

The blueprint (START_HERE/HEART_AND_MIND_BLUEPRINT_2026-12-12.md, section 9.3): "The shape is her stepping stones. Who,
what, where, when, why and how, with unknowns kept as unknowns."

What this does
--------------
``shape_of`` reads a case's situation (always the program's own words) and, where the program wrote one, its detail
(for example E-Pete's account of what the engine is doing), and answers the six questions. A question nobody answered
stays unknown; it is never filled in.

  who    the part of the program or the character it is about (e_pete, a Cadet by name, Alex, a person's Cricket)
  what   the kind of matter and the thing itself (a how-to and its manual entry, twin engine health, a rule question)
  where  the place or piece of equipment named (a room, a mic, a camera, the renderer) [C: the list is Claude's]
  when   not recorded anywhere yet, so always unknown
  why    the reason the program gave (an automatic security rule, Jeremy Cricket's reading of a request)
  how    what is happening, in the program's own account (the symptom)

``closeness`` is the series of Venn diagrams: each question is a circle, and two cases overlap more the more circles
they share and the rarer the shared details are. The rarity weighting is the stones' own (modules/pubpartner_stones,
``_idf``): a detail every case has ("how-to answered from the manual") tells almost nothing, and a name or an unusual
word tells a lot. A question unknown on either side is left out rather than counted as a difference, so an unknown is
never mistaken for a mismatch. Each answer says why the two are alike or not.

What this is not
----------------
It does not decide anything. It does not read a person's words: the callers pass only what the program wrote. No
model, no network. Built by Claude Opus 5.5 (AI, Anthropic), 2026-12-16.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass, field
from typing import Dict, FrozenSet, Iterable, List, Optional, Sequence, Tuple

from .pubpartner_stone_text import terms as _terms
from .pubpartner_stones import _idf

READER_VERSION = 1
QUESTIONS: Tuple[str, ...] = ("who", "what", "where", "when", "why", "how")

# How much each question counts when two cases are compared. What the matter is counts most; the symptom and the
# place come next; who raised it and the reason given count less, because different parts raise the same trouble.
# [C] Claude's numbers, 2026-12-16, checked against the starting library (handoffs/JEREMY_ANALOGY_2026-12-16.md).
CLOSE_ENOUGH = 0.5        # below this, a case is not alike enough to learn from
CORE_MISS = 0.6           # what the matter is, or what is happening, shares nothing at all
WEIGHT: Dict[str, float] = {"who": 0.6, "what": 1.0, "where": 0.8, "when": 0.4, "why": 0.6, "how": 0.8}

# Places and equipment in PubCast that a case can name. [C] Claude's list, from the user manual and the world map;
# add to it. Two-word places are read before single words.
PLACES: Tuple[str, ...] = (
    "control room", "green room", "dressing room", "waiting room", "parking lot", "projection booth", "pub world",
    "vortex bar", "news desk", "talk show", "green screen", "video switcher", "audio console", "avatar foundry",
)
EQUIPMENT: FrozenSet[str] = frozenset("""
mic microphone camera cam audio sound feed stream renderer engine switcher mixer console fader light lighting screen
monitor speaker headphone keyboard mouse phone laptop network connection door stage studio bar lobby booth theater
hallway office foley corkboard mirror typewriter viewfinder joystick recorder timeline clock
""".split())

_IDS = re.compile(r"\b(?:[A-Za-z]{1,4}[-_][0-9a-f]{4,}|[0-9a-f]{8,})\b")
_NUMBER = re.compile(r"\b\d+(?:[.,]\d+)?\b")
_KIND = "kind:"          # an answer that names a kind of matter, kept apart from ordinary words


@dataclass(frozen=True)
class Shape:
    """The six answers for one case. Each answer is a set of details; an empty set means unknown."""
    answers: Dict[str, FrozenSet[str]] = field(default_factory=dict)

    def known(self, question: str) -> bool:
        return bool(self.answers.get(question))

    def get(self, question: str) -> FrozenSet[str]:
        return self.answers.get(question, frozenset())

    def details(self) -> Iterable[str]:
        for q in QUESTIONS:
            for d in self.get(q):
                yield f"{q}={d}"

    def key(self) -> str:
        """The same six answers always give the same key, so cases of the same shape are counted together."""
        return hashlib.sha1(self.to_json().encode("utf-8")).hexdigest()[:16]

    def to_json(self) -> str:
        return json.dumps({q: sorted(self.get(q)) for q in QUESTIONS if self.get(q)}, sort_keys=True,
                          separators=(",", ":"))

    @classmethod
    def from_json(cls, text: str) -> "Shape":
        raw = json.loads(text or "{}")
        return cls({q: frozenset(raw.get(q) or ()) for q in QUESTIONS})

    def said(self) -> Dict[str, str]:
        """The answers in words, for a person reading why two cases were matched. Unknown questions are left out."""
        return {q: ", ".join(sorted(d[len(_KIND):] if d.startswith(_KIND) else d for d in self.get(q)))
                for q in QUESTIONS if self.get(q)}


def _clean(text: str) -> str:
    """The program's words with ids and numbers taken out, so the next matter of the same kind matches."""
    return " ".join(_NUMBER.sub(" ", _IDS.sub(" ", str(text or ""))).split())


def _words(text: str) -> FrozenSet[str]:
    return frozenset(_terms(_clean(text).replace("_", " ")))


def _places(text: str) -> FrozenSet[str]:
    low = " " + " ".join(_clean(text).casefold().replace("_", " ").split()) + " "
    found = {p for p in PLACES if f" {p} " in low}
    for p in found:
        low = low.replace(f" {p} ", " ")
    found |= {w for w in _terms(low) if w in EQUIPMENT}
    return frozenset(found)


def _kind(words: str) -> str:
    """A kind of matter as one detail, in the program's own words (folded to lower case), so it reads back whole."""
    return _KIND + " ".join(_clean(words).casefold().replace("_", " ").split())


def shape_of(situation: str, detail: str = "") -> Shape:
    """The six answers for a situation, plus the program's own detail when there is one. Never a person's words."""
    situation = " ".join(str(situation or "").split())
    detail = " ".join(str(detail or "").split())
    who: set = set()
    what: set = set()
    why: set = set()
    how: set = set(_words(detail))
    head, sep, rest = situation.partition(": ")

    if head == "how-to answered from the manual" and sep:
        who.add("a person's cricket")
        what.add(_kind("how-to from the manual"))
        what |= _words(rest)
    elif head == "protocol" and sep:
        who.add("jeremy")
        what.add(_kind("rule question"))
        what |= _words(rest)
    elif head == "Alex's moment" and sep:
        # modules/case_library.alex_situation: "<load>[ and what they say about themselves disagrees with the rest],
        # with someone new|with someone Alex knows". Each part is one answer, so "nothing weighing" and "something heavy
        # weighing" are different answers, not two lines sharing most of their words.
        who.add("alex")
        what.add(_kind("alex's moment"))
        load, _, whom = rest.rpartition(", with ")
        gap = " and what they say about themselves disagrees with the rest"
        if load.endswith(gap):
            load = load[: -len(gap)]
            why.add(_kind("what they say disagrees with the rest"))
        if load:
            how.add(_kind(load))
        if whom:
            who.add(_kind(whom))
    elif " offer to " in situation and not sep:
        offer, _, character = situation.rpartition(" offer to ")
        who.add(" ".join(_terms(character)) or character.casefold())
        what.add(_kind(offer + " offer"))
    elif sep and re.fullmatch(r"[a-z_]+", head):
        # "<sender>: <subject>" from Jeremy's intake (modules/jeremy_cases.situation_for_intake)
        who.add(head)
        subject = rest
        if subject.startswith("automatic security"):
            what.add(_kind("automatic security"))
            rule = subject[len("automatic security"):].strip(" :")
            if rule:
                why |= _words(rule)
        elif subject.startswith("request ("):
            kind, _, reading = subject.partition("): ")
            what.add(_kind("request " + kind[len("request ("):].rstrip(")")))
            if reading:
                why |= _words(reading)
        else:
            cadet = re.match(r"Cadet (.+?) could not finish an order$", subject)
            if cadet:
                who.add("cadet")
                who.add(" ".join(_terms(cadet.group(1))) or cadet.group(1).casefold())
                what.add(_kind("cadet could not finish an order"))
            else:
                what.add(_kind(subject))
                what |= _words(subject)
    else:
        what.add(_kind(situation))
        what |= _words(situation)

    where = set(_places(situation + " " + detail))
    answers = {"who": frozenset(who), "what": frozenset(what), "where": frozenset(where), "when": frozenset(),
               "why": frozenset(why), "how": frozenset(how)}
    return Shape(answers)


class Rarity:
    """How rare each detail is among the shapes Jeremy holds (the stones' own weighting, ``_idf``)."""

    def __init__(self, shapes: Sequence[Shape]) -> None:
        self.total = len(shapes)
        counts: Dict[str, int] = {}
        for s in shapes:
            for d in set(s.details()):
                counts[d] = counts.get(d, 0) + 1
        self.counts = counts
        self.top = _idf(self.total, 0)

    def of(self, question: str, detail: str) -> float:
        return _idf(self.total, self.counts.get(f"{question}={detail}", 0))


@dataclass
class Closeness:
    score: float
    same: List[str]
    differ: List[str]
    unknown: List[str]
    partly: List[str] = field(default_factory=list)

    def said(self) -> str:
        parts = []
        if self.same:
            parts.append("same " + ", ".join(self.same))
        if self.partly:
            parts.append("partly the same " + ", ".join(self.partly))
        if self.differ:
            parts.append("different " + ", ".join(self.differ))
        return f"{round(self.score * 100)}% alike" + (f" ({'; '.join(parts)})" if parts else "")


def closeness(a: Shape, b: Shape, rarity: Rarity) -> Closeness:
    """How alike two cases are, from 0 to 1, and why: the series of Venn diagrams.

    For each question both cases answer, the overlap is the rarity-weighted share of details they have in common. Each
    question counts by its weight and by how telling its details are (their average rarity), so a question whose only
    shared detail is one every case has adds little. Questions either case leaves unknown are left out. When what the
    matter is, or what is happening, shares nothing at all, the score is lowered (``CORE_MISS``). Two identical shapes
    are 1; anything else is at most 0.95, so the same matter always counts more than a near one."""
    if a.key() == b.key():
        return Closeness(1.0, [q for q in QUESTIONS if a.known(q)], [], [q for q in QUESTIONS if not a.known(q)])
    num = den = 0.0
    same: List[str] = []
    partly: List[str] = []
    differ: List[str] = []
    unknown: List[str] = []
    core_miss = False
    for q in QUESTIONS:
        x, y = a.get(q), b.get(q)
        if not x or not y:
            if x or y:
                unknown.append(q)
            continue
        union = x | y
        w_union = sum(rarity.of(q, d) for d in union)
        w_shared = sum(rarity.of(q, d) for d in x & y)
        overlap = w_shared / w_union if w_union else 0.0
        telling = (w_union / len(union)) / rarity.top if rarity.top else 0.0
        num += WEIGHT[q] * telling * overlap
        den += WEIGHT[q] * telling
        if q in ("what", "how") and w_shared == 0.0:
            core_miss = True
        if overlap >= 0.5:
            same.append(q)
        elif overlap < 0.2:
            differ.append(q)
        else:
            partly.append(q)
    compared = [q for q in ("what", "how") if a.known(q) and b.known(q)]
    if den == 0.0 or not compared:
        # Nothing to compare what the matter is or what is happening: two cases sharing only who raised them are not alike.
        return Closeness(0.0, same, differ, unknown, partly)
    score = num / den
    if core_miss:
        # What the matter is, or what is happening, has nothing in common: the circles that matter most do not meet,
        # so sharing who raised it and where is not enough to learn from (it stays below CLOSE_ENOUGH).
        score *= CORE_MISS
    return Closeness(min(score, 0.95), same, differ, unknown, partly)


__all__ = ["CLOSE_ENOUGH", "Shape", "shape_of", "Rarity", "Closeness", "closeness", "QUESTIONS", "WEIGHT", "PLACES", "EQUIPMENT",
           "READER_VERSION"]

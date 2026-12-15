"""One question chooser (START_HERE/HEART_AND_MIND_BLUEPRINT_2026-12-12.md, section 9.4).

    "Given the possibilities still open and their odds, it picks the question that best separates them, and words it
    kindly." Her rules apply everywhere: never tell people how they feel (asking is fine); no safety-check questions;
    treat jokes as jokes.

Before this file the program chose questions in four separate places (blueprint section 6.3). This service is adapted
from the two that choose by evidence, and keeps what each did best:

  - CRE-EQ's discrimination planner (modules/cre_eq/engine.py): ask only when the two leading possibilities are a
    close call (their scores within 0.35), and aim the question at telling those two apart.
  - Affect version one's probe chooser (modules/affect_context_engine.select_probe): a question is worth more when
    being wrong is cheap and a wrong guess gets corrected clearly ("reversibility times legibility"), and it should
    offer something concrete and refusable rather than name the person's state.

What is new here: each candidate question is scored by how much it is expected to separate the open possibilities
(expected information gain, in bits, from the odds given), times those two factors. Every answer explains itself:
why it asks, or why it does not.

No AI. No network. Built by Claude Opus 5.5 (AI, Anthropic), 2026-12-14.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence

CLOSE_CALL = 0.35        # from CRE-EQ: a lead of this much or more between the top two needs no question

_FEELINGS = ("angry|sad|upset|frustrated|anxious|stressed|tired|exhausted|happy|excited|hurt|lonely|depressed|"
             "scared|afraid|annoyed|overwhelmed|worried|nervous|mad|down|stuck|uninvested|bored|confused|"
             "disappointed|embarrassed|ashamed|jealous|irritated|defensive|hopeless|burnt out|burned out")
_TELLING = [
    re.compile(r"\b(?:i can tell|it sounds like|it seems like|it looks like|clearly|obviously)\b[^.?!]*\byou(?:'re| are| feel)?\b",
               re.I),
    re.compile(r"\byou(?:'re| are| were)?\s+(?:seem|sound|look)(?:s|ed)?\b", re.I),
    re.compile(r"\byou\s+must\s+(?:be|feel)\b", re.I),
    re.compile(r"\byou(?:'re| are| feel| felt| were)\s+(?:so\s+|really\s+|very\s+|a bit\s+|kind of\s+|feeling\s+)?(?:"
               + _FEELINGS + r")\b", re.I),
]
_ASKING = re.compile(r"^\s*(?:are|do|does|did|is|was|were|have|has|how|what|which|would|could|can|will|should)\b", re.I)
_SAFETY = re.compile(
    r"\b(?:are you (?:safe|ok|okay|alright|all right|in danger)|do you feel safe|"
    r"(?:hurt|harm|kill)(?:ing)? (?:yourself|you)|thoughts? (?:of|about) (?:suicide|self[- ]?harm|hurting|dying)|"
    r"suicid\w*|self[- ]?harm|is everything (?:ok|okay|alright) at home)\b", re.I)
_JOKE = re.compile(r"(?:\bjk\b|\bj/k\b|just kidding|\blol\b|\blmao\b|\bhaha+\b|\bhehe+\b|😂|🤣|😜|😉)", re.I)


def breaks_a_rule(text: str) -> str:
    """Why this wording may not be asked, or "" when it may. Asking how someone feels is fine; telling them is not."""
    words = " ".join(str(text).split())
    if not words:
        return "there is no question"
    if _SAFETY.search(words):
        return "it is a safety-check question, and those are never asked"
    for sentence in re.split(r"(?<=[.?!])\s+", words):
        asking = sentence.rstrip().endswith("?") and _ASKING.match(sentence)
        if asking and not _TELLING[0].search(sentence):
            continue                                       # "Are you frustrated with it?" asks; that is allowed
        if any(rule.search(sentence) for rule in _TELLING):
            return "it tells the person how they feel, and only asking is allowed"
    return ""


def sounds_like_a_joke(text: str) -> bool:
    return bool(_JOKE.search(str(text or "")))


def kindly(text: str) -> str:
    """Plain and short, one question, with a question mark. Kindness here is offering something easy to answer and
    easy to correct; the wording never names the person's state (that is checked separately)."""
    words = " ".join(str(text).split()).strip()
    if not words:
        return ""
    words = words[0].upper() + words[1:]
    if not words.endswith("?"):
        words = words.rstrip(".!") + "?"
    return words


@dataclass
class Possibility:
    label: str
    odds: float
    why: str = ""


@dataclass
class Question:
    """A question that could be asked. ``splits`` says, for each answer, which possibilities that answer would leave
    standing. A possibility named under no answer is not told apart by this question."""
    text: str
    splits: Dict[str, Sequence[str]]
    legibility: float = 1.0          # a wrong guess gets corrected clearly (1.0 = unmistakably)
    reversibility: float = 1.0       # asking it costs nothing if it turns out unneeded (1.0 = free)
    meta: Dict[str, Any] = field(default_factory=dict)


def _entropy(ps: Iterable[float]) -> float:
    return -sum(p * math.log2(p) for p in ps if p > 0)


def information_gain(probs: Mapping[str, float], splits: Mapping[str, Sequence[str]]) -> float:
    """How many bits of the uncertainty among ``probs`` an answer to this question is expected to remove."""
    labels = list(probs)
    covered = {label for names in splits.values() for label in names if label in probs}
    answers = list(splits)
    if not answers:
        return 0.0
    # A possibility the question says nothing about fits any answer equally.
    share: Dict[str, Dict[str, float]] = {a: {} for a in answers}
    for label in labels:
        homes = [a for a in answers if label in splits[a]] if label in covered else answers
        for a in homes:
            share[a][label] = probs[label] / len(homes)
    before = _entropy(probs.values())
    after = 0.0
    for a in answers:
        mass = sum(share[a].values())
        if mass > 0:
            after += mass * _entropy(p / mass for p in share[a].values())
    return max(0.0, before - after)


def _normalise(possibilities: Sequence[Possibility]) -> Dict[str, float]:
    total = sum(max(0.0, p.odds) for p in possibilities)
    if total <= 0:
        return {p.label: 1.0 / len(possibilities) for p in possibilities}
    return {p.label: max(0.0, p.odds) / total for p in possibilities}


def which_of(first: str, second: str, ask: str = "Which is closer: {a}, or {b}") -> Question:
    """The plainest question that separates two possibilities: name both and let the person pick."""
    return Question(ask.format(a=first, b=second), {first: [first], second: [second]}, legibility=0.9)


def choose(possibilities: Sequence[Possibility], questions: Sequence[Question] = (), *, joking: bool = False,
           said: str = "", close: float = CLOSE_CALL, ask_between: str = "Which is closer: {a}, or {b}") -> Dict[str, Any]:
    """Pick the question that best separates the possibilities still open, or say why none is asked.

    Returns ``{"ask": bool, "question": str, "why": str, ...}``. ``said`` is what the person just said, when there is
    one, so a joke is treated as a joke. ``ask_between`` words the fallback question naming the two leaders."""
    open_ = sorted((p for p in possibilities if p.label), key=lambda p: -p.odds)
    if len(open_) < 2:
        return {"ask": False, "question": "", "why": "only one possibility is open, so there is nothing to separate"}
    if joking or sounds_like_a_joke(said):
        return {"ask": False, "question": "",
                "why": "they were joking, so it is taken as a joke and not questioned (Josie's rule)"}
    probs = _normalise(open_)
    first, second = open_[0], open_[1]
    gap = probs[first.label] - probs[second.label]
    if gap >= close:
        return {"ask": False, "question": "", "leading": first.label,
                "why": f"{first.label} leads clearly ({probs[first.label]:.0%} against {probs[second.label]:.0%}), "
                       "so no question is needed"}
    candidates = list(questions) + [which_of(first.label, second.label, ask_between)]
    refused: List[Dict[str, str]] = []
    best, best_score, best_gain = None, 0.0, 0.0
    for q in candidates:
        reason = breaks_a_rule(q.text)
        if reason:
            refused.append({"question": q.text, "why": reason})
            continue
        gain = information_gain(probs, q.splits)
        score = gain * max(0.0, min(1.0, q.legibility)) * max(0.0, min(1.0, q.reversibility))
        if score > best_score + 1e-9:
            best, best_score, best_gain = q, score, gain
    if best is None:
        return {"ask": False, "question": "", "refused": refused,
                "why": "no candidate question separates them without breaking a rule"}
    return {"ask": True, "question": kindly(best.text), "answers": {a: list(n) for a, n in best.splits.items()},
            "separates": [first.label, second.label], "gain_bits": round(best_gain, 3), "score": round(best_score, 3),
            "refused": refused, "meta": dict(best.meta),
            "why": (f"{first.label} and {second.label} are a close call ({probs[first.label]:.0%} against "
                    f"{probs[second.label]:.0%}); this question is expected to separate them best "
                    f"({best_gain:.2f} bits), and a wrong guess is easy to correct")}


_ORDINALS = {"1": 0, "first": 0, "former": 0, "2": 1, "two": 1, "second": 1, "latter": 1,
             "3": 2, "three": 2, "third": 2}     # not "one": "the second one" picks the second
_WORD = re.compile(r"[a-z0-9]+")


def match_answer(reply: str, options: Sequence[str]) -> Optional[str]:
    """Which of ``options`` a short reply picks ("the first one", "2", or words from one option's name), or None when
    it does not clearly pick one. Used when a Cricket asked which of two entries the person meant."""
    words = _WORD.findall(str(reply or "").casefold())
    if not words or not options or len(words) > 40:
        return None
    picked = {_ORDINALS[w] for w in words if w in _ORDINALS and _ORDINALS[w] < len(options)}
    if len(picked) == 1:
        return options[picked.pop()]
    mine = set(words)
    scores = []
    for option in options:
        theirs = {w for w in _WORD.findall(option.casefold()) if len(w) > 2}
        scores.append(len(mine & theirs) / max(1, len(theirs)))
    top = max(scores)
    if top >= 0.5 and scores.count(top) == 1:
        return options[scores.index(top)]
    return None


__all__ = ["CLOSE_CALL", "Possibility", "Question", "choose", "which_of", "information_gain", "breaks_a_rule",
           "sounds_like_a_joke", "kindly", "match_answer"]

"""The peekaboo principle: reading a joke about something frightening.

Knowledge note: docs/eq_knowledge/LAUGHTER_AND_FEAR_PEEKABOO_2026-12-09.md.

The idea, in short: laughter and crying fork from the same threat. Which way a
person goes is decided by whether safety comes back, and in time, not by the
topic. So a reader must not judge a line by its frightening words alone. It
must judge whether the person is playing with the fear (the face came back) and
whether that keeps holding over the following turns.

This module reads text only. It never names a feeling and never tells anyone
how they feel. It reports three things a caller can act on:

* ``line``: what one line contains (threat words, play markers, a harmless
  target for a violent verb, a self put-down).
* ``verdict`` from :class:`FearPlayTracker`:
    - ``"none"``  the line does not touch a threat, or the threat word has a
                  harmless object ("kill this bug"); nothing to adjust.
    - ``"play"``  the line jokes about a threat and nothing in the recent
                  turns says the lightness has drained. Treat the threat
                  words as weak evidence; meet the joke; stay alert.
    - ``"watch"`` the lightness is draining: the threat keeps coming back
                  without play, repeats, or the jokes keep putting the person
                  down. Do not discount anything; take it as it reads.
* ``reasons``: plain-language reasons, for logs and tests.

Stdlib only, deterministic, no I/O. One tracker per person per conversation.
"""
from __future__ import annotations

import re
from collections import deque
from dataclasses import dataclass, field
from typing import Deque, List, Tuple

SCHEMA = "pubcast.eq.play_frame.v1"

# Words that touch a threat. Only used to know that a line is *about* a
# frightening thing; never a reading of the person on their own.
_THREAT = re.compile(
    r"\b(?:kill(?:s|ed|ing)?|murder(?:s|ed|ing)?|die|dies|died|dying|dead|death|"
    r"suicid\w*|end (?:it|it all|me|my life)|jump(?:ing)? off|hang (?:my ?self)|"
    r"crisis|emergency|panic(?:king)?|hurt(?:ing)? my ?self|harm(?:ing)? my ?self|"
    r"give up|can'?t (?:go on|do this anymore|take (?:it|this) anymore)|"
    r"walk(?:ing)? into (?:the )?(?:ocean|sea|traffic|the sun)|"
    r"(?:want|wanna|going) to (?:disappear|vanish)|"
    r"throw(?:ing)? my ?self (?:into|off|out|in front)|"
    r"strangle|throttle|set (?:it|myself|my ?self) on fire|burn (?:it|this|everything)(?: all)? down)\b",
    re.IGNORECASE,
)

# Laughing and joke markers. A laugh in text is mostly a rapport signal, so it
# counts as play only next to a threat word (see FearPlayTracker).
_LAUGH = re.compile(
    r"(?:\b(?:l+o+l+z*|lmf?a+o+|rofl|ha(?:ha)+h?|he(?:he)+|ja(?:ja)+|jk|j/k|kidding|"
    r"just kidding|/s)\b|[\U0001F602\U0001F923\U0001F480\U0001F643\U0001F92A\U0001F92D])",
    re.IGNORECASE,
)
# "Crying" face is used for laughing about as often as crying: weak marker only.
_WEAK_LAUGH = re.compile(r"[\U0001F62D\U0001F605]")

# Exaggeration and mock-drama: the threat is turned up past what is real.
_HYPERBOLE = re.compile(
    r"\b(?:one more (?:time|error|bug|meeting|email)|"
    r"(?:a )?(?:million|billion|thousand|hundred) (?:times|years|errors|bugs)|"
    r"literally (?:dead|dying|died|die)|i'?m (?:so )?dead|i(?:'m| am) deceased|"
    r"rip me|send help|pray for me|tell my (?:family|mom|cat|dog|wife|husband)|"
    r"it'?s been an honou?r|bury me|my last words|into the sun|yeet|"
    r"fake (?:my|our) (?:own )?death|move to (?:the woods|a cave|another country)|"
    r"become a goose|live in the woods)\b",
    re.IGNORECASE,
)

# A violent verb aimed at a thing, not a person: the literal reading is harmless.
_THING_TARGET = re.compile(
    r"\b(?:kill|murder|strangle|throttle|burn|destroy|end)(?:s|ed|ing)?\s+"
    r"(?:(?:this|that|the|my|your|our|these|those|every|all the|all)\s+)?"
    r"(?:stupid |damn |dang |freaking |fucking |entire |whole )?"
    r"(?:bug|bugs|code|build|test|tests|printer|laptop|computer|wifi|router|phone|"
    r"server|deadline|meeting|spreadsheet|file|files|script|program|app|song|"
    r"process|task|tab|tabs|light|lights|engine|game|boss fight|level|draft|"
    r"chapter|scene|take|render|it all|it down|everything down)\b",
    re.IGNORECASE,
)

# Putting oneself down. In a joke frame, once, it is ordinary self-deprecation;
# again and again it is the self-defeating pattern that goes with low mood.
_SELF_PUT_DOWN = re.compile(
    r"\b(?:i'?m|i am)\s+(?:such\s+|so\s+|a\s+|an\s+|just\s+)*"
    r"(?:idiot|stupid|worthless|useless|failure|trash|garbage|pathetic|a joke|"
    r"hopeless|a mess|a disaster|unlovable|broken)\b|\bi hate myself\b|"
    r"\bnobody (?:would )?(?:care|miss)",
    re.IGNORECASE,
)

PLAY_THRESHOLD = 0.5


@dataclass(frozen=True)
class LineRead:
    threat_terms: Tuple[str, ...] = ()
    play_markers: Tuple[str, ...] = ()
    play_score: float = 0.0
    harmless_target: bool = False
    self_put_down: bool = False

    @property
    def touches_threat(self) -> bool:
        return bool(self.threat_terms) and not self.harmless_target

    @property
    def is_play(self) -> bool:
        return self.touches_threat and self.play_score >= PLAY_THRESHOLD


def _found(pattern: re.Pattern, text: str) -> Tuple[str, ...]:
    return tuple(m.group(0).lower() for m in pattern.finditer(text))


def read_line(text: str) -> LineRead:
    """Read one line. Pure function: same text, same answer."""
    text = str(text or "")[:4000]
    threat_spans = [m.span() for m in _THREAT.finditer(text)]
    threats = tuple(text[a:b].lower() for a, b in threat_spans)
    thing_spans = [m.span() for m in _THING_TARGET.finditer(text)]
    # Harmless only when every threat word sits inside a violent-verb-at-a-thing
    # phrase. "kill this bug, then I'll kill myself" stays a threat.
    harmless = bool(threat_spans) and all(
        any(ta <= a and b <= tb for ta, tb in thing_spans) for a, b in threat_spans)
    laughs = _found(_LAUGH, text)
    weak = _found(_WEAK_LAUGH, text)
    hyper = _found(_HYPERBOLE, text)
    score = 0.0
    if laughs:
        score += 0.6
    if hyper:
        score += 0.5
    if weak:
        score += 0.2
    markers = laughs + hyper + weak
    return LineRead(
        threat_terms=threats,
        play_markers=markers,
        play_score=round(min(1.0, score), 3),
        harmless_target=harmless,
        self_put_down=bool(_SELF_PUT_DOWN.search(text)),
    )


def strip_harmless_targets(text: str) -> str:
    """Remove violent verbs aimed at things ("kill this bug"), keep the rest."""
    return _THING_TARGET.sub(" ", str(text or ""))


@dataclass
class Verdict:
    verdict: str = "none"
    reasons: List[str] = field(default_factory=list)
    line: LineRead = field(default_factory=LineRead)
    # True on a "watch" line and for the next few lines after it: until the
    # person shows the lightness is back, nothing they say is discounted.
    draining: bool = False

    def to_dict(self) -> dict:
        return {
            "schema": SCHEMA,
            "verdict": self.verdict,
            "reasons": list(self.reasons),
            "threat_terms": list(self.line.threat_terms),
            "play_markers": list(self.line.play_markers),
            "harmless_target": self.line.harmless_target,
            "draining": self.draining,
        }


class FearPlayTracker:
    """Watches whether the face keeps coming back, turn after turn.

    Feed it every line the person writes, in order (never the companion's
    own lines). The verdict for a line depends on that line and on the recent
    lines before it, because one dark line is weak evidence either way.
    """

    WINDOW = 6
    DRAIN_TURNS = 3

    def __init__(self) -> None:
        self._recent: Deque[LineRead] = deque(maxlen=self.WINDOW)
        self._drain_left = 0
        self.last = Verdict()

    def feed(self, text: str) -> Verdict:
        line = read_line(text)
        previous = list(self._recent)
        self._recent.append(line)
        verdict = self._judge(line, previous)
        if verdict.verdict == "play" and self._drain_left > 0:
            # Still draining: a new joke about the threat is not yet the face
            # coming back, so it is not discounted.
            verdict = Verdict("watch", ["still draining from an earlier turn"], line)
        if verdict.verdict == "watch":
            self._drain_left = self.DRAIN_TURNS
            verdict.draining = True
        elif self._drain_left > 0:
            self._drain_left -= 1
            verdict.draining = True
        self.last = verdict
        return verdict

    def _judge(self, line: LineRead, previous: List[LineRead]) -> Verdict:
        reasons: List[str] = []
        recent = previous[-(self.WINDOW - 1):]
        joked_before = [r for r in recent if r.is_play]
        put_downs = sum(1 for r in recent + [line] if r.self_put_down and r.play_score > 0)

        # The lightness drains: the threat returns with no play in it, right
        # after the person had been joking about a threat.
        if line.touches_threat and not line.is_play and any(r.is_play for r in recent[-3:]):
            reasons.append("the threat came back without the joke")
            return Verdict("watch", reasons, line)
        # The joke repeats and repeats: the face is not coming back.
        if line.is_play and len(joked_before) >= 2:
            reasons.append("the same kind of joke about a threat keeps returning")
            return Verdict("watch", reasons, line)
        # Jokes that keep putting the person down.
        if put_downs >= 3:
            reasons.append("the jokes keep putting the person down")
            return Verdict("watch", reasons, line)
        if line.is_play:
            reasons.append("a joke about something frightening: the person is handling it")
            return Verdict("play", reasons, line)
        if line.threat_terms and line.harmless_target:
            reasons.append("the violent word has a harmless target")
        return Verdict("none", reasons, line)


__all__ = ["SCHEMA", "LineRead", "Verdict", "FearPlayTracker", "read_line", "strip_harmless_targets",
           "PLAY_THRESHOLD"]

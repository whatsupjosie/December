"""What PEQ notices in the line Alex is about to answer, handed to Alex as quiet context.

Owner's direction (2026-12-02), on the proposal that "PEQ passes its reading to Alex as quiet context she
weighs, never as a script she follows": "yes, that's how Alex was supposed to work the entire friggin'
time. Let's do it. Let's test it out."

Why this exists: on 2026-12-02 a live run found PEQ's reading never reached Alex
(modules/pubpartner_core.py had no reference to PEQ). PEQ had flagged "oh great, another error. love that
for me" as sarcasm; Alex answered "I'm glad you think so!". PEQ's watcher (modules/peq_observer.py)
reads the saved chat, which is written after Alex answers, so it cannot be the path for the line in
front of her. This module reads that line at the moment of the turn with the same sign detector
(modules/peq/signs.py), the same population baseline System Alex uses
(modules/eq_population_baseline.py), and, read-only, what PEQ's watcher has already learned about the
person: their usual and the questions it is still waiting on (data/peq/people/<folder>/state.json).

WHAT ALEX RECEIVES: plain labels of what was seen, the typical-person reading of the words, which
earlier open questions this line answers, and a rule: these are possibilities to weigh quietly; never
tell the person what they feel; ask when it matters. No chat text from earlier lines is copied into it.
WHAT IT NEVER DOES: write anything, decide a feeling, diagnose, or call anything a lie.
"""
from __future__ import annotations

import dataclasses
import json
import logging
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence

logger = logging.getLogger("pubcast.peq_live_reading")

SCHEMA = "pubcast.peq.live_reading.v1"
MIN_USUAL_LINES = 8          # the same warm-up PEQ's watcher uses before a usual counts
HISTORY_LINES = 12
MAX_NOTICED = 6

RULE = ("What PEQ noticed in the person's line, read against how typical people write and, once known, "
        "how this person usually writes. These are possibilities, not facts. Weigh them quietly when you "
        "answer: respond to what they most likely meant, not only to the words. Never tell them what they "
        "feel or name these signs to them (no 'you sound...', 'you seem...'); if it matters, ask a natural "
        "question.")
STRAIN_RULE = ("Some signs are strain signs (Chase Hughes's verbal stress indicators). They show stress, "
               "discomfort or uncertainty, which have many causes. They never mean someone is lying. Don't "
               "accuse and don't question them like an interrogator.")

_CHECK_WORDS = {
    "valence_next": "whether the energy earlier was good news or something in the way",
    "length_returns": "whether the short replies earlier were a passing brush-off or a lasting pull-back",
    "clarified": "whether the edge earlier was meant or a joke",
}
_STATE_WORDS = {
    "excitement": "excited or pleased", "frustration": "frustrated", "anger": "annoyed or angry",
    "anxiety": "worried or uneasy", "sadness": "down", "grief": "grieving", "fatigue": "worn out",
}


def _person_state(data_dir: Path, subject_id: str) -> Dict[str, Any]:
    try:
        from modules.peq_observer import NOTES_ROOT, person_folder
        path = Path(data_dir).joinpath(*NOTES_ROOT, person_folder(subject_id), "state.json")
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError, ImportError):
        return {}


def _usual(state: Mapping[str, Any]) -> Dict[str, float]:
    try:
        if int(state.get("lines_seen") or 0) < MIN_USUAL_LINES:
            return {}
    except (TypeError, ValueError):
        return {}
    out: Dict[str, float] = {}
    for name, row in (state.get("usual") or {}).items():
        if isinstance(row, dict):
            try:
                if int(row.get("n") or 0) >= MIN_USUAL_LINES:
                    out[str(name)] = float(row["mean"])
            except (KeyError, TypeError, ValueError):
                continue
    return out


def _prior_user_lines(history: Optional[Sequence[Any]]) -> List[str]:
    lines = [str(r.get("content")) for r in (history or ())
             if isinstance(r, dict) and r.get("role") == "user" and isinstance(r.get("content"), str)
             and r.get("content").strip()]
    return lines[-HISTORY_LINES:]


def _leans(found: Iterable[Any]) -> List[str]:
    totals: Dict[str, float] = {}
    for sign in found:
        for state, weight in dict(sign.directions).items():
            if state != "neutral":
                totals[state] = totals.get(state, 0.0) + sign.strength * float(weight)
    ranked = sorted(((v, k) for k, v in totals.items() if v >= 0.25), reverse=True)
    return [_STATE_WORDS.get(k, k) for _, k in ranked[:2]]


_PLAY_SOFTENED = {"worry_language", "low_hope_language", "tiredness_language"}


def _play_frame(prior: Sequence[str], raw: str):
    """The peekaboo reading of this line against the person's earlier lines (None if unavailable).

    docs/eq_knowledge/LAUGHTER_AND_FEAR_PEEKABOO_2026-12-09.md: a joke about something frightening is
    the person handling it; if the lightness drains over the next lines, nothing is discounted."""
    try:
        from companion_support.play_frame import FearPlayTracker
    except ImportError:
        return None
    tracker = FearPlayTracker()
    for line in prior:
        tracker.feed(line)
    return tracker.feed(raw)


def read_line(*, data_dir: Path | str, subject_id: str, text: str,
              history: Optional[Sequence[Any]] = None) -> Optional[Dict[str, Any]]:
    """PEQ's reading of the line Alex is about to answer, or None when there is nothing to read."""
    raw = (text or "").strip()
    if not raw:
        return None
    from modules.peq import signs as peq_signs
    from modules import eq_population_baseline as population

    state = _person_state(Path(data_dir), subject_id)
    usual = _usual(state)
    prior = _prior_user_lines(history)
    found = peq_signs.detect_signs(raw, prior, SimpleNamespace(**usual) if usual else None, {})
    words = population.read(raw, found)

    answered: List[str] = []
    still_open: List[str] = []
    for q in (state.get("open_questions") or [])[:3]:
        if not isinstance(q, dict) or q.get("check") not in _CHECK_WORDS:
            continue
        result = peq_signs.resolve_followup(q["check"], text=raw, words_now=len(raw.split()),
                                            words_at_open=int(q.get("words_at_open") or 0),
                                            usual_words=usual.get("avg_message_words"))
        if result:
            answered.append(f"{_CHECK_WORDS[q['check']]}: {result['observation']}")
        else:
            still_open.append(_CHECK_WORDS[q["check"]])

    play = _play_frame(prior, raw)
    joking = (play is not None and play.verdict == "play" and not play.draining)
    if joking:
        # Worry, low hope and tiredness said while joking about them count for half.
        found = [dataclasses.replace(s, strength=round(s.strength * 0.5, 4)) if s.sign_id in _PLAY_SOFTENED else s
                 for s in found]
    noticed = [f"{s.label} ({s.observed})" for s in sorted(found, key=lambda s: -s.strength)[:MAX_NOTICED]]
    if joking:
        noticed.insert(0, "a joke about something frightening: the person handling it; meet it as yourself")
    elif play is not None and play.verdict == "watch":
        noticed.insert(0, "the lightness is draining from a joke about something frightening ("
                       + "; ".join(play.reasons) + "); take the words as they read")
    noticed = noticed[:MAX_NOTICED]
    strain = sorted({s.sign_id for s in found if s.sign_id in peq_signs.STRAIN_SIGNS})
    reading: Dict[str, Any] = {
        "schema": SCHEMA,
        "rule": RULE,
        "compared_with": (f"typical people and this person's usual ({int(state.get('lines_seen') or 0)} lines)"
                          if usual else "typical people (this person's usual is not known yet)"),
        "words": {"feel": round(words["valence"], 2), "energy": round(words["arousal"], 2),
                  **({"note": words["adjusted"]} if words["adjusted"] else {})},
        "noticed": noticed,
    }
    leans = _leans(found)
    if leans:
        reading["unconfirmed_possibilities"] = leans
    if play is not None and play.verdict in {"play", "watch"}:
        reading["play_frame"] = "watch" if play.draining else play.verdict
    if strain:
        reading["strain"] = STRAIN_RULE
    if answered:
        reading["answers_earlier"] = answered
    if still_open:
        reading["still_watching"] = still_open
    return reading

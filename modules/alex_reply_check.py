"""Checks on Alex's reply before the person sees it, reverse-engineered from the Gemma 4 fine-tunes.

Owner's direction (2026-12-02), on the community Gemma 4 fine-tunes too large for her laptop:
"Even if we can't use them, try to reverse engineer them."

What their model cards say they did (read 2026-12-02):
  * ReadyArt/gemma-4-31B-it-scotoma-2: a partial "abliteration" edit to loosen the cautious reflex (the
    card says it still "refuses basically as much as its base model"), then three rounds of preference
    training (9.3k pairs), one family of writing tics per round: reflexive negation and the "not X, but Y"
    pivot; em-dash asides; stacked adjectives and adjective twins. Each pair was the same scene with and
    without the tic. They measured the result with a parser that counts the tics per 100 sentences, not by eye.
  * TheDrummer/Artemis-31B-v1.2: the card names no method or data; testers report human-sounding dialogue
    and better tracking of earlier details. There is no recipe to copy.

What can run on Gemma 4 E2B without training, taken from that:
  1. The parser idea, pointed at the tic that matters most for Alex: telling the person what they feel.
     The live rerun of 2026-12-02 had Alex say "It sounds like you're feeling a bit lost right now" despite
     the rule in her prompt. A sentence that does that is removed when the reply still stands without it;
     when it is the whole reply, it is kept and flagged. Echoing a feeling the person named themselves
     ("I feel a bit better" -> "glad you feel better") is reflection, not attribution, and is left alone.
     Same idea as affect_context_engine.validate_user_facing, which existed but was never on the reply path.
  2. Scotoma's tic counter, so Alex's writing can be measured the way they measured theirs. Counted and
     recorded, never rewritten: rewriting style needs the training step (preference pairs), not a regex.
"""
from __future__ import annotations

import re
from typing import Dict, List, Tuple

FEELING_WORDS = (
    "lost", "down", "sad", "upset", "frustrated", "angry", "annoyed", "irritated", "tired", "exhausted",
    "drained", "stressed", "anxious", "worried", "nervous", "scared", "afraid", "overwhelmed", "hurt",
    "low", "defeated", "discouraged", "hopeless", "lonely", "alone", "stuck", "burnt out", "burned out",
    "happy", "excited", "relieved", "proud", "better", "worse", "fine", "okay", "off", "bothered",
    "on edge", "hurting", "struggling", "confused", "disappointed", "embarrassed", "ashamed", "guilty",
    "worn out", "fed up", "sick of it", "heartbroken", "miserable", "furious", "panicked", "panicking",
    "stressed out", "freaked out", "shaken", "rattled", "devastated", "crushed", "numb", "pumped", "thrilled",
)
_FEELING = "(?:" + "|".join(re.escape(w) for w in sorted(FEELING_WORDS, key=len, reverse=True)) + ")"
_SOFTENERS = r"(?:(?:a little|a bit|kind of|kinda|sort of|really|so|pretty|very|quite|super|totally|just|maybe)\s+)*"
ATTRIBUTION = re.compile(
    r"\b(?:"
    r"you(?:'re| are)\s+(?:feeling|clearly|obviously|probably)\s+" + _SOFTENERS + _FEELING +
    r"|you\s+(?:seem|sound|look|appear)(?:\s+to be)?\s+(?:like you(?:'re| are)\s+(?:feeling\s+)?)?" + _SOFTENERS + _FEELING +
    r"|you\s+must\s+(?:be\s+feeling|be|feel)\s+" + _SOFTENERS + _FEELING +
    r"|i\s+can\s+(?:hear|see|tell|feel)\s+how\s+" + _SOFTENERS + _FEELING + r"\s+you(?:'re| are)" +
    r"|(?:it\s+)?(?:sounds|seems|looks)\s+like\s+you(?:'re| are)\s+(?:feeling\s+)?" + _SOFTENERS + _FEELING +
    r"|i\s+can\s+(?:tell|see|sense)\s+(?:that\s+)?you(?:'re| are)\s+" + _SOFTENERS + _FEELING +
    r"|you(?:'re| are)\s+feeling\b"
    r")\b",
    re.IGNORECASE,
)
_SENTENCE = re.compile(r"[^.!?]+(?:[.!?]+|$)")


def _sentences(text: str) -> List[str]:
    return [s for s in (m.group(0) for m in _SENTENCE.finditer(text)) if s.strip()]


def attributions(reply: str, person_text: str = "") -> List[str]:
    """Sentences in the reply that tell the person what they feel, unless they said that feeling themselves."""
    said = (person_text or "").casefold()
    hits: List[str] = []
    for sentence in _sentences(reply or ""):
        match = ATTRIBUTION.search(sentence)
        if not match:
            continue
        named = re.findall(_FEELING, match.group(0), flags=re.IGNORECASE)
        if named and all(re.search(r"\b" + re.escape(w.casefold()) + r"\b", said) for w in named):
            continue                                       # reflecting their own word back
        hits.append(sentence.strip())
    return hits


def remove_attributions(reply: str, person_text: str = "") -> Tuple[str, List[str], bool]:
    """(reply, sentences found, removed?). Removes them only when something of the reply is left."""
    hits = attributions(reply, person_text)
    if not hits:
        return reply, [], False
    kept = [s for s in _sentences(reply) if s.strip() not in hits]
    if not kept or not any(re.search(r"[A-Za-z]", s) for s in kept):
        return reply, hits, False
    out = " ".join(s.strip() for s in kept)
    out = out[:1].upper() + out[1:]
    return out, hits, True


# ── Scotoma-2's tic families, counted the way its card says they were measured ──────────────────────
_ADJ_SUFFIX = r"(?:ous|ful|ive|ic|al|able|ible|less|ish|ent|ant|y)"
TICS = {
    "not_x_but_y": re.compile(r"\bnot\s+(?:just\s+|only\s+|merely\s+)?[^.!?,;]{1,40}[,;]?\s+but\s+", re.IGNORECASE),
    "em_dash_aside": re.compile(r"\s?[—–]\s?[^—–.!?]{1,60}\s?[—–]|\s--\s"),
    "stacked_adjectives": re.compile(r"\b\w+" + _ADJ_SUFFIX + r",\s+\w+" + _ADJ_SUFFIX + r"(?:,?\s+(?:and\s+)?\w+" + _ADJ_SUFFIX + r")?\s+\w+",
                                     re.IGNORECASE),
    "adjective_twins": re.compile(r"\b(\w+" + _ADJ_SUFFIX + r")\s+and\s+(\w+" + _ADJ_SUFFIX + r")\b", re.IGNORECASE),
}
_NEGATION = re.compile(r"\b(?:not|no|never|nothing|n't)\b|n't\b", re.IGNORECASE)


def count_tics(reply: str) -> Dict[str, int]:
    text = reply or ""
    counts = {name: len(rx.findall(text)) for name, rx in TICS.items()}
    counts["negation_pile_up"] = 1 if len(_NEGATION.findall(text)) >= 2 else 0
    counts["sentences"] = len(_sentences(text))
    return counts

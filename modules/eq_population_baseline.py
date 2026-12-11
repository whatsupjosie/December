"""The population baseline: how typical people read a line, before Alex knows this person.

Owner's design (2026-12-02): "the baseline is supposed to be standard, typical, statistically normal
human response." "Our baseline was supposed to be based primarily on the academic models, and our
techniques and understanding were supposed to be shaped and enlightened by Mr. Hughes."
Research and licences: docs/alex_eq_2026-11-10/HUGHES_METHOD_AND_ACADEMIC_BASELINE_2026-12-02.md.

WHAT IT IS
  * Valence comes from VADER (Hutto and Gilbert, 2014; MIT licence; modules/third_party/vader): about
    7,500 words, slang, emoticons and emoji, each rated by ten people, with rules for negation, ALL CAPS,
    "!!!" and degree words. This is the "typical person" reading of the words.
  * Energy (arousal) is read from emphasis that typical chat does not carry: most letters in capitals,
    bursts of ! or ?, stretched letters, plus how strongly the words themselves are felt. These
    thresholds are provisional. No licensed dataset of typical chat style has been measured yet; when one
    is, its numbers replace the constants below (EMPHASIS_*), and nothing else changes.
  * The words can say one thing and the line another. PEQ's sign detector is consulted for that: stock
    sarcasm ("oh great, another error") turns good-sounding words around, and a one-word "fine." is read
    as closing off, not as the mild positive VADER gives the word.

HOW IT HANDS OVER TO THE PERSON'S OWN BASELINE
  The weight of this reading falls as System Alex's personal baseline matures:
  confidence = POPULATION_CONFIDENCE * (1 - maturity). At first contact it leads; once the person's own
  usual is known, their usual leads and this reading drops out (nothing is published at maturity 1).

WHAT IT NEVER DOES
  It never diagnoses, never decides a feeling, and never says why. It is one witness to System Alex,
  with its provenance on it, like every other.
"""
from __future__ import annotations

import re
import threading
from typing import Any, Dict, Iterable, List, Optional

POPULATION_CONFIDENCE = 0.55
SOURCE = "population"
PROVENANCE = ("Population baseline: VADER word norms (Hutto and Gilbert 2014, MIT) "
              "with provisional emphasis thresholds; weight falls as the personal baseline matures")

EMPHASIS_CAPS_SHARE = 0.60     # most letters capitals, in a line with at least MIN_LETTERS letters
EMPHASIS_MIN_LETTERS = 5
EMPHASIS_CAPS = 0.30
EMPHASIS_PER_BURST = 0.15      # each run of !! / ?! / ???
EMPHASIS_BURST_CAP = 0.30
EMPHASIS_STRETCHED = 0.10      # "sooooo", "nooo"
WORD_FEELING_TO_AROUSAL = 0.35  # strongly felt words carry some energy whichever way they lean
SARCASM_FLOOR = 0.30

_STRETCHED = re.compile(r"\b\w*(\w)\1{2,}\w*\b")
_BURSTS = re.compile(r"[!?]{2,}")

_lock = threading.Lock()
_analyzer: Any = None


def _vader() -> Any:
    global _analyzer
    if _analyzer is None:
        with _lock:
            if _analyzer is None:
                from modules.third_party.vader import SentimentIntensityAnalyzer
                _analyzer = SentimentIntensityAnalyzer()
    return _analyzer


def word_valence(text: str) -> float:
    """VADER's compound score, -1..1: how typical people feel about these words, nothing more."""
    if not (text or "").strip():
        return 0.0
    try:
        return float(_vader().polarity_scores(text)["compound"])
    except Exception:
        return 0.0


def _sign_ids(signs: Optional[Iterable[Any]]) -> List[str]:
    out: List[str] = []
    for s in signs or ():
        sid = getattr(s, "sign_id", None) or (s.get("sign") if isinstance(s, dict) else None)
        if sid:
            out.append(str(sid))
    return out


def read(text: str, signs: Optional[Iterable[Any]] = None) -> Dict[str, Any]:
    """The typical-person reading of one line: valence -1..1, arousal 0..1, and what adjusted them."""
    raw = (text or "").strip()
    ids = set(_sign_ids(signs))
    # "to be honest", "honestly", "I swear" vouch for the speaker; they are not feeling words. VADER rates
    # "honest" as positive, which turned "to be honest I don't even know anymore" into +0.51 in the live
    # run of 2026-12-02. The qualifier is read as a strain sign by PEQ, and left out of the word reading.
    words = word_valence(_without_qualifiers(raw) if "vouching_for_themselves" in ids else raw)
    valence = words
    adjusted: List[str] = []
    if "incongruity" in ids and words > 0:
        valence = -max(SARCASM_FLOOR, 0.6 * words)
        adjusted.append("good-sounding words in stock sarcastic phrasing: read as the opposite")
    elif "dismissal" in ids and words > 0 and len(raw.split()) <= 3:
        valence = -0.15
        adjusted.append("a short closing-off line: the word's mild positive is not taken at face value")

    letters = [c for c in raw if c.isalpha()]
    caps = (sum(c.isupper() for c in letters) / len(letters)) if letters else 0.0
    arousal = WORD_FEELING_TO_AROUSAL * abs(words)
    emphasis: List[str] = []
    if len(letters) >= EMPHASIS_MIN_LETTERS and caps >= EMPHASIS_CAPS_SHARE:
        arousal += EMPHASIS_CAPS
        emphasis.append("mostly capitals")
    bursts = len(_BURSTS.findall(raw))
    if bursts:
        arousal += min(EMPHASIS_BURST_CAP, EMPHASIS_PER_BURST * bursts)
        emphasis.append(f"{bursts} burst(s) of !/?")
    if _STRETCHED.search(raw):
        arousal += EMPHASIS_STRETCHED
        emphasis.append("stretched letters")
    return {
        "valence": round(max(-1.0, min(1.0, valence)), 3),
        "arousal": round(max(0.0, min(1.0, arousal)), 3),
        "word_valence": round(words, 3),
        "emphasis": emphasis,
        "adjusted": adjusted,
    }


def _without_qualifiers(text: str) -> str:
    from modules.peq.signs import VOUCHING
    return VOUCHING.sub(" ", text)


def confidence_for(maturity: Any) -> float:
    """How much this reading should count, given how well the person's own baseline is known (0..1)."""
    try:
        m = float(maturity)
    except (TypeError, ValueError):
        m = 0.0
    if m != m:  # NaN
        m = 0.0
    m = max(0.0, min(1.0, m))
    return round(POPULATION_CONFIDENCE * (1.0 - m), 3)

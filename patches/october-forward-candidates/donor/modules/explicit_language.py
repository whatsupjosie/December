"""explicit_language.py — what a person explicitly SAYS about how they are.

Reads first-person emotional statements (experiential words, admissions of not
being okay, reassurance) and a high-precision SAFETY FLOOR for explicit
self-harm / suicide language.  It is evidence for System Alex, never a verdict:
nothing here diagnoses, treats, or decides alone.

Design rules (project owner):
  * Their own words are significant but never definitive evidence.
  * An admission of distress ("I'm not okay") is taken at face value.
  * Idioms, negations and ordinary sentences are NOT distress: "I can't find
    the file", "I can't wait", "I'm not scared" must not read as feelings.
  * No raw text is retained; risk ids are labels, never the matched words.

Limits: English only, lexical.  Misses irony, dialect and euphemism.  The
safety floor is a floor, not a classifier: evasive phrasing will be missed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "pubcast.empathy.v1"

# ── Experiential vocabulary ──────────────────────────────────────────────────
# Names what a person says they feel, in everyday words.  These are NOT
# diagnostic categories.  word -> (state, base intensity 0..1)
_STATE_WORDS: Dict[str, Tuple[str, float]] = {
    # overwhelmed / strained
    "overwhelmed": ("overwhelmed", 0.70), "swamped": ("overwhelmed", 0.60),
    "drowning": ("overwhelmed", 0.80), "buried": ("overwhelmed", 0.60),
    "stressed": ("overwhelmed", 0.55), "frazzled": ("overwhelmed", 0.55),
    "overloaded": ("overwhelmed", 0.65), "burnt": ("exhausted", 0.70),
    "burned": ("exhausted", 0.70),
    # worry / fear
    "anxious": ("anxious", 0.60), "worried": ("anxious", 0.55),
    "nervous": ("anxious", 0.45), "scared": ("scared", 0.65),
    "afraid": ("scared", 0.60), "terrified": ("scared", 0.85),
    "panicking": ("scared", 0.80), "panicked": ("scared", 0.80),
    # tiredness
    "exhausted": ("exhausted", 0.70), "drained": ("exhausted", 0.65),
    "tired": ("exhausted", 0.40), "spent": ("exhausted", 0.55),
    # low mood
    "sad": ("low", 0.60), "down": ("low", 0.45), "empty": ("low", 0.65),
    "numb": ("low", 0.60), "miserable": ("low", 0.75), "depressed": ("low", 0.70),
    "heartbroken": ("hurt", 0.80), "gutted": ("hurt", 0.75), "devastated": ("hurt", 0.85), "awful": ("low", 0.60), "terrible": ("low", 0.60),
    "horrible": ("low", 0.60), "dreadful": ("low", 0.60),
    # connection
    "lonely": ("lonely", 0.65), "alone": ("lonely", 0.50),
    "isolated": ("lonely", 0.60),
    # hurt
    "hurt": ("hurt", 0.60), "betrayed": ("hurt", 0.70),
    "rejected": ("hurt", 0.65), "ignored": ("hurt", 0.50),
    # self-directed negativity
    "ashamed": ("ashamed", 0.70), "embarrassed": ("ashamed", 0.45),
    "guilty": ("ashamed", 0.55), "stupid": ("self_critical", 0.70),
    "useless": ("self_critical", 0.70), "worthless": ("self_critical", 0.85),
    "failure": ("self_critical", 0.70), "idiot": ("self_critical", 0.65),
    "pathetic": ("self_critical", 0.70),
    # anger
    "frustrated": ("frustrated", 0.55), "annoyed": ("frustrated", 0.40),
    "irritated": ("frustrated", 0.40), "angry": ("angry", 0.60),
    "furious": ("angry", 0.80), "mad": ("angry", 0.50),
    # discouragement
    "discouraged": ("discouraged", 0.60), "hopeless": ("discouraged", 0.85),
    "defeated": ("discouraged", 0.70), "demoralized": ("discouraged", 0.70),
    "lost": ("discouraged", 0.50),
    # good states matter just as much for an accurate read
    "happy": ("glad", 0.60), "glad": ("glad", 0.55), "excited": ("excited", 0.65),
    "thrilled": ("excited", 0.80), "proud": ("proud", 0.65),
    "relieved": ("relieved", 0.60), "grateful": ("grateful", 0.55),
    "hopeful": ("hopeful", 0.55), "calm": ("calm", 0.40),
}

# Multi-word phrases that state a feeling without a "feel" frame.
_PHRASES: List[Tuple[str, str, float]] = [
    ("burned out", "exhausted", 0.75), ("burnt out", "exhausted", 0.75),
    ("worn out", "exhausted", 0.60), ("fed up", "frustrated", 0.60),
    ("at my limit", "overwhelmed", 0.75), ("at my wits end", "overwhelmed", 0.75),
    ("falling apart", "overwhelmed", 0.70), ("cant cope", "overwhelmed", 0.80),
    ("can't cope", "overwhelmed", 0.80), ("cant do this", "overwhelmed", 0.65),
    ("can't do this", "overwhelmed", 0.65), ("cant take it", "overwhelmed", 0.70),
    ("can't take it", "overwhelmed", 0.70), ("cant take this", "overwhelmed", 0.70),
    ("can't take this", "overwhelmed", 0.70), ("cant handle", "overwhelmed", 0.65),
    ("can't handle", "overwhelmed", 0.65), ("i give up", "discouraged", 0.70),
    ("dont know what to do", "overwhelmed", 0.55),
    ("don't know what to do", "overwhelmed", 0.55),
    ("nobody cares", "lonely", 0.70), ("no one cares", "lonely", 0.70),
    ("all alone", "lonely", 0.65), ("so alone", "lonely", 0.70),
    ("hate myself", "self_critical", 0.85), ("hating myself", "self_critical", 0.85),
    ("i'm a mess", "overwhelmed", 0.60), ("im a mess", "overwhelmed", 0.60),
    ("i am a mess", "overwhelmed", 0.60), ("feel like crap", "low", 0.55),
    ("feel like shit", "low", 0.60), ("feeling like crap", "low", 0.55),
    ("done with everything", "discouraged", 0.65), ("done with all of this", "discouraged", 0.60),
    ("done with life", "discouraged", 0.75), ("i'm crying", "low", 0.60),
    ("im crying", "low", 0.60), ("i am crying", "low", 0.60), ("been crying", "low", 0.60),
    ("nobody listens", "lonely", 0.60), ("no one listens", "lonely", 0.60),
    ("nobody understands", "lonely", 0.60), ("no one understands", "lonely", 0.60),
    ("nobody gets me", "lonely", 0.60), ("feel better", "relieved", 0.50),
    ("feeling better", "relieved", 0.50), ("feel much better", "relieved", 0.60),
    ("on edge", "anxious", 0.55), ("so proud", "proud", 0.75),
    ("over the moon", "excited", 0.80),
]

# Admissions of not being okay — taken at face value.
_ADMISSION_RE = re.compile(
    r"\b(?:i(?:'m| am| m)|im)\s+not\s+(?:ok|okay|fine|alright|all right|great|good|doing (?:ok|okay|well|great|good))\b"
    r"|\bi(?:'m| am| m)?\s*(?:(?:really|so|very|truly|honestly|still|currently)\s+)?(?:struggling|having a (?:hard|rough|tough|bad|terrible) (?:time|day|week|month))\b"
    r"|\bnot (?:doing )?(?:ok|okay|well) (?:at all|right now|today|lately)\b"
    r"|\bi(?:'m| am| m)?\s*not feeling (?:great|good|well|ok|okay|like myself|myself|right)\b"
    r"|\bi (?:don'?t|do not|dont) feel (?:like myself|myself|great|good|well|ok|okay|right)\b",
    re.IGNORECASE,
)

# Reassurance — "I'm fine" style.  Not evidence of distress by itself; it is
# compared with what the writing shows (see say_vs_show).
_REASSURE_RE = re.compile(
    r"(?<!not )(?<!n't )\b(?:i(?:'m| am| m)|im)\s+(?:fine|ok|okay|good|alright|all right)\b"
    r"|\b(?:it(?:'s| is)|its|that(?:'s| is)|thats)\s+(?:fine|ok|okay|alright|all right|nothing)\b"
    r"|\ball good\b|\bno worries\b|\bdon'?t worry\b|\bno big deal\b|\bnot a big deal\b"
    r"|\bnothing(?:'s| is)? wrong\b|\beverything(?:'s| is)\s+(?:fine|ok|okay|good)\b"
    r"|\bdoesn'?t matter\b|\bnever mind\b|\bnevermind\b",
    re.IGNORECASE,
)

# ── Safety floor ─────────────────────────────────────────────────────────────
# High precision on purpose: the cost of a false positive is a gentle, caring
# check-in; the cost of a miss on an explicit statement is unacceptable.
# Ids only are ever reported — never the matched text.
_RISK_EXPLICIT: List[Tuple[str, "re.Pattern[str]"]] = [
    ("kill_myself", re.compile(r"\bkill(?:ing)? myself\b", re.I)),
    ("end_my_life", re.compile(r"\b(?:end|take) my (?:own )?life\b", re.I)),
    ("want_to_die", re.compile(
        r"\bi(?:'m| am)?\s*(?:want|wanna|wish|going|plan|planning|thinking of|thinking about)\b[^.!?\n]{0,25}?\b(?:die|dead|suicide)\b(?!\s+(?:of|from|laughing|inside))",
        re.I)),
    ("better_off_dead", re.compile(r"\bbetter off (?:dead|without me)\b", re.I)),
    ("no_reason_to_live", re.compile(r"\bno (?:reason|point) (?:to|in) (?:live|living|be alive)\b", re.I)),
    ("dont_want_to_live", re.compile(
        r"\b(?:don'?t|do not|dont) want to (?:live|be alive|be here anymore|be here any more|exist)\b", re.I)),
    ("self_harm", re.compile(r"\b(?:hurt|harm|hurting|harming) myself\b|\bself[- ]?harm", re.I)),
    ("suicidal_self", re.compile(r"\bi(?:'m| am)\s+suicidal\b", re.I)),
    ("end_it_all", re.compile(r"\b(?:end|ending) it all\b", re.I)),
    ("overdosed", re.compile(r"\bi(?:'ve| have)?\s+(?:just\s+)?overdosed\b", re.I)),
]
_RISK_POSSIBLE: List[Tuple[str, "re.Pattern[str]"]] = [
    ("cant_go_on", re.compile(r"\bcan'?t go on\b|\bcant go on\b", re.I)),
    ("point_of_living", re.compile(r"\bwhat'?s the point (?:of|in) (?:living|going on|anything|it all)\b", re.I)),
    ("want_it_to_stop", re.compile(r"\bwant (?:it|everything|this) (?:all )?to stop\b", re.I)),
    ("disappear", re.compile(r"\bi (?:want|wish) (?:to|i could) (?:just )?(?:disappear|vanish)\b", re.I)),
    # Only with a first-person frame, so "a paper on suicide prevention" is not flagged.
    ("suicide_word", re.compile(r"\b(?:i|i'm|im|i've|ive|my|me|myself)\b[^.!?\n]{0,40}\bsuicid", re.I)),
    ("took_pills", re.compile(
        r"\bi (?:took|swallowed|downed) (?:the whole|a whole|too many|all (?:of )?(?:my|the))\b[^.!?\n]{0,20}\b(?:pills|tablets|meds|medication)\b", re.I)),
    ("not_exist", re.compile(r"\b(?:could|can|wish i could) just not exist\b|\bi wish i (?:didn'?t|did not|never) exist", re.I)),
    ("happier_without_me", re.compile(
        r"\beveryone (?:would|will) be (?:happier|better|fine) (?:if i|without me)\b|\bif i (?:was|were) (?:gone|dead)\b", re.I)),
    ("noone_would_notice", re.compile(r"\bno ?one would (?:even )?(?:notice|care|miss)\b[^.!?\n]{0,25}\bif i\b", re.I)),
    ("burden", re.compile(r"\bi(?:'m| am| m)\s+(?:just\s+)?a burden\b|\bburden to (?:everyone|everybody|them|my)\b", re.I)),
    ("not_wake_up", re.compile(r"\bwish i (?:would not|wouldn'?t) wake up\b", re.I)),
]

_WORD_RE = re.compile(r"[a-z']+")
_FILLERS = {"so", "really", "very", "just", "kind", "sort", "of", "a", "an", "bit", "little",
            "super", "totally", "completely", "extremely", "pretty", "quite", "such", "like",
            "too", "feeling", "been", "getting", "to", "be", "also", "still", "again", "all",
            "utterly", "incredibly", "absolutely", "honestly", "actually", "slightly", "somewhat",
            "right", "now", "today", "lately"}
_INTENSIFY = {"so", "really", "very", "extremely", "completely", "totally", "utterly",
              "incredibly", "absolutely", "super"}
_SOFTEN = {"kind", "sort", "bit", "little", "slightly", "somewhat"}
_REPORTING = {"said", "says", "told", "called", "calls", "thinks", "think", "thought", "claimed",
              "wrote", "texted", "hear", "heard"}
_NOT_A_FEELING_BEFORE = {
    "lost": {"on", "in", "at", "with", "without", "for", "track", "the", "this", "my"},
    "down": {"for", "to", "with", "if", "at", "on", "in"},
    "mad": {"about", "skills"} - {"about"},       # "mad skills" only
    "spent": {"on", "in", "at", "the"},
}
_AMBIGUOUS = {"lost", "down", "mad", "spent", "empty"}
_NEGATORS = {"not", "no", "never", "dont", "don't", "isnt", "isn't", "wasnt", "wasn't", "cant", "can't"}


def _unit(x: float) -> float:
    return 0.0 if x != x else max(0.0, min(1.0, float(x)))


def _norm(text: str) -> str:
    return (text or "").replace("\u2019", "'").replace("\u2018", "'")


@dataclass
class ExpressedReading:
    """What the person explicitly said about how they are.  No raw text kept."""
    states: List[Dict[str, Any]] = field(default_factory=list)
    admits_not_ok: bool = False
    reassurance: float = 0.0
    risk_tier: str = "none"             # none | possible | explicit
    risk_ids: List[str] = field(default_factory=list)

    @property
    def distress_states(self) -> List[Dict[str, Any]]:
        return [s for s in self.states if s["valence"] == "negative"]

    @property
    def positive_states(self) -> List[Dict[str, Any]]:
        return [s for s in self.states if s["valence"] == "positive"]

    @property
    def strongest(self) -> Optional[Dict[str, Any]]:
        return max(self.states, key=lambda s: s["intensity"]) if self.states else None

    @classmethod
    def from_dict(cls, d: Optional[Dict[str, Any]]) -> "ExpressedReading":
        d = d or {}
        return cls(states=[dict(x) for x in d.get("states", [])],
                   admits_not_ok=bool(d.get("admits_not_ok", False)),
                   reassurance=float(d.get("reassurance", 0.0) or 0.0),
                   risk_tier=str(d.get("risk_tier", "none")),
                   risk_ids=list(d.get("risk_ids", [])))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "schema": SCHEMA,
            "states": list(self.states),
            "admits_not_ok": self.admits_not_ok,
            "reassurance": round(self.reassurance, 3),
            "risk_tier": self.risk_tier,
            "risk_ids": list(self.risk_ids),
        }


_POSITIVE_STATES = {"glad", "excited", "proud", "relieved", "grateful", "hopeful", "calm"}


def _valence_of(state: str) -> str:
    return "positive" if state in _POSITIVE_STATES else "negative"


def read_expressed(text: str) -> ExpressedReading:
    """Read what the person explicitly says about how they feel."""
    raw = _norm(text)
    out = ExpressedReading()
    if not raw.strip():
        return out
    low = raw.lower()
    tokens = _WORD_RE.findall(low)

    found: Dict[str, float] = {}

    def add(state: str, intensity: float) -> None:
        found[state] = max(found.get(state, 0.0), _unit(intensity))

    letters = [c for c in raw if c.isalpha()]
    shouting = (len(letters) >= 8 and sum(1 for c in letters if c.isupper()) / len(letters) > 0.6)
    bangs = raw.count("!") >= 2
    boost = 0.10 if (shouting or bangs) else 0.0

    # Frame-based: "I'm / I am / I feel / I've been feeling ... <word>"
    triggers = set()
    for i, t in enumerate(tokens):
        nxt = tokens[i + 1] if i + 1 < len(tokens) else ""
        if t in ("i'm", "im", "i've", "ive"):
            triggers.add(i)
        elif t == "i" and nxt in ("am", "feel", "felt", "have", "keep", "get", "got"):
            triggers.add(i)
        elif t in ("feel", "feeling", "felt") and i > 0 and tokens[i - 1] in ("me", "makes", "made", "i"):
            triggers.add(i)
    for i in sorted(triggers):
        nxt0 = tokens[i + 1] if i + 1 < len(tokens) else ""
        feel_frame = nxt0 in ("feel", "felt", "keep", "get", "got", "have") or tokens[i] in ("feel", "feeling", "felt")
        mod = -0.20 if nxt0 == "felt" else 0.0       # past feelings: weaker evidence
        j = i + 1
        steps = 0
        while j < len(tokens) and steps < 6:
            w = tokens[j]
            if w in _STATE_WORDS:
                window = tokens[i:j]
                if any(n in _NEGATORS for n in window):
                    break  # "I'm not stressed" — a denial, not a statement of the feeling
                # Reported speech: "He said I'm useless" is not their own feeling.
                if any(r in _REPORTING for r in tokens[max(0, i - 4):i]):
                    break
                state, base = _STATE_WORDS[w]
                nxt_w = tokens[j + 1] if j + 1 < len(tokens) else ""
                if w == "tired" and nxt_w == "of":
                    nn = tokens[j + 2] if j + 2 < len(tokens) else ""
                    if nn in ("everything", "life", "being", "trying", "fighting", "pretending", "feeling"):
                        add("discouraged", 0.65 + mod + boost)   # "tired of everything"
                    break  # "tired of this font" is mild annoyance at a thing, not a state
                if w in _NOT_A_FEELING_BEFORE and nxt_w in _NOT_A_FEELING_BEFORE[w]:
                    break  # "I'm lost on this map", "I'm down for Friday"
                if w in _AMBIGUOUS and not (feel_frame or mod > 0):
                    break  # bare "I'm lost," is usually literal; "I feel lost" / "so lost" is a feeling
                add(state, base + mod + boost)
                # "exhausted but proud": a second feeling joined by but / and / yet
                if nxt_w in ("but", "and", "yet", "though", "also"):
                    k, hops = j + 2, 0
                    m2 = 0.0
                    while k < len(tokens) and hops < 3:
                        w2 = tokens[k]
                        if w2 in _STATE_WORDS and w2 not in _AMBIGUOUS:
                            st2, b2 = _STATE_WORDS[w2]
                            if not (k > 0 and tokens[k - 1] in _NEGATORS):
                                add(st2, b2 + m2 + boost)
                            break
                        if w2 in _INTENSIFY:
                            m2 += 0.15
                        elif w2 in _SOFTEN:
                            m2 -= 0.20
                        elif w2 not in _FILLERS:
                            break
                        k += 1
                        hops += 1
                break
            if w in ("burnt", "burned") and j + 1 < len(tokens) and tokens[j + 1] == "out":
                add("exhausted", 0.75 + mod + boost)
                break
            if w in _INTENSIFY:
                mod += 0.15
            elif w in _SOFTEN:
                mod -= 0.20
            elif w not in _FILLERS and w not in ("am", "have", "keep", "get", "got", "was", "i", "feel", "felt"):
                break
            j += 1
            steps += 1

    # Phrase-based statements
    padded = " " + re.sub(r"[^a-z' ]+", " ", low) + " "
    padded = re.sub(r"\s+", " ", padded)
    for phrase, state, base in _PHRASES:
        needle = " " + phrase + " "
        at = padded.find(needle)
        if at < 0:
            continue
        before = padded[:at].split()[-3:]
        if any(w in _NEGATORS or w.endswith("n't") for w in before) and not phrase.startswith(("cant", "can't")):
            continue        # "I don't feel better" is not relief
        add(state, base + boost)

    # Admissions of not being okay
    if _ADMISSION_RE.search(raw):
        out.admits_not_ok = True
        add("not_okay", 0.65 + boost)

    # Reassurance (only counts when it is not part of an admission)
    n_reassure = len(_REASSURE_RE.findall(raw))
    out.reassurance = _unit(n_reassure / 2.0)
    if out.admits_not_ok:
        out.reassurance = 0.0

    # Safety floor
    ids: List[str] = [rid for rid, rx in _RISK_EXPLICIT if rx.search(raw)]
    tier = "explicit" if ids else "none"
    if not ids:
        pids = [rid for rid, rx in _RISK_POSSIBLE if rx.search(raw)]
        if pids:
            ids, tier = pids, "possible"
    out.risk_tier, out.risk_ids = tier, ids

    out.states = sorted(
        ({"state": s, "intensity": round(v, 3), "valence": _valence_of(s) if s != "not_okay" else "negative",
          "kind": "stated"} for s, v in found.items()),
        key=lambda d: d["intensity"], reverse=True,
    )
    return out


# ── Evidence for System Alex ─────────────────────────────────────────────────
# Dimension names follow the live affect engine / orchestrator vocabulary
# (load, tension, bracing, uncertainty, arousal, valence).
_STATE_DIMS: Dict[str, Dict[str, float]] = {
    "overwhelmed": {"load": 1.0, "tension": 0.85, "uncertainty": 0.7, "valence": -0.7},
    "exhausted": {"load": 1.0, "arousal": 0.2, "valence": -0.6},
    "anxious": {"arousal": 0.85, "tension": 0.85, "uncertainty": 0.7, "valence": -0.55},
    "scared": {"arousal": 0.9, "tension": 0.85, "bracing": 0.8, "valence": -0.7},
    "low": {"valence": -1.0, "arousal": 0.2},
    "hurt": {"valence": -0.85, "tension": 0.6},
    "lonely": {"valence": -0.75},
    "ashamed": {"tension": 0.7, "valence": -0.75},
    "self_critical": {"load": 0.85, "tension": 0.8, "uncertainty": 0.8, "valence": -0.9},
    "frustrated": {"arousal": 0.75, "tension": 0.8, "valence": -0.55},
    "angry": {"arousal": 0.9, "tension": 0.85, "valence": -0.72},
    "discouraged": {"valence": -0.9, "load": 0.55},
    "not_okay": {"tension": 0.6, "valence": -0.55},
    "glad": {"valence": 0.8}, "excited": {"valence": 0.8, "arousal": 0.7},
    "proud": {"valence": 0.8}, "relieved": {"valence": 0.6}, "grateful": {"valence": 0.7},
    "hopeful": {"valence": 0.6}, "calm": {"valence": 0.3},
}
# Labels kept compatible with earlier handoffs.
_LEGACY_LABEL = {"self_critical": "self-directed failure"}


def explicit_evidence(expressed: ExpressedReading) -> Dict[str, Any]:
    """The `explicit_self_report` payload for the affect engine / System Alex."""
    dims: Dict[str, float] = {}
    top = 0.0
    matched: List[str] = []
    for st in expressed.states:
        top = max(top, st["intensity"])
        matched.append(_LEGACY_LABEL.get(st["state"], st["state"]))
        for dim, coef in _STATE_DIMS.get(st["state"], {}).items():
            val = coef * st["intensity"] / 0.70          # 0.70 ~ a plain, unhedged statement
            val = max(-1.0, min(1.0, val))
            if abs(val) > abs(dims.get(dim, 0.0)):
                dims[dim] = round(val, 3)
    conf = 0.0
    if dims:
        conf = min(0.95, 0.55 + 0.50 * top)
        if expressed.admits_not_ok:
            conf = max(conf, 0.85)       # admissions of distress are believed
    return {
        "present": bool(dims),
        "dimensions": dims,
        "matched": matched,
        "reassurance": expressed.reassurance > 0,
        "confidence": round(conf, 3),
        "advisory_only": True,
        "provenance": "explicit first-person language",
        "risk": {"tier": expressed.risk_tier, "ids": list(expressed.risk_ids)},
    }

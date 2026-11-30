"""affect_context_engine_v2.py - affect v2: the affect engine and the situation reader, joined.

Josie, 2026-11-30: "Well, let's go through it. Tighten up the rules, make connections. ... Okay, let's
replace that behavior with something good. Something more useful, more accurate. Or just delete that part,
because if it's misleading, then why waste the time and energy and the space to save the information?"

WHAT IT IS
  Two readers, one call:
    style    affect_context_engine.AffectContextEngine (v1), kept exactly as it is. It knows how this
             person writes compared with their own normal: length, pace, punctuation, against a baseline
             it learns per person.
    meaning  situation_reading.SituationReader, with a small local model filling its form each turn
             (affect_form_filler.FormFiller). It knows what the person said: what happened, to whom,
             what they say about themselves, what they asked for, whether they corrected Alex.
  evaluate() has v1's signature and returns v1's payload with a "situation" block added, so Alex Core
  needs only to construct this class instead of v1's.

HOW IT WAS CHOSEN
  Three designs of the meaning half were tried over three rounds on the EQ kit's development cases and on
  eight new cases for what affect should also do, then the winner was run once on the held-out cases
  (tools/alex_eq_testkit/AFFECT_V2_RESULTS_2026-11-30.txt). The winner: one compact form filled by the
  model (affect_form_filler), then exact catches (below) for what code can tell with certainty, then
  ground_form(), which takes away any claim the message does not back up.

THE RULES THAT CHANGED FROM v1 (each one is tested in tests/test_affect_v2.py)
  1. What a person plainly says counts from their first message. v1 could not flag anything for anyone
     until it had seen about eight of their messages, so "my dad died last week" from a stranger read as
     "carry on". The meaning reader has no such wait; the style reader keeps its own.
  2. v1's word lists stop deciding anything when meaning is available. They counted words, not meaning:
     "fine" counted as giving up, "I should" as blaming yourself, "help", "why" and "how" as being stuck,
     and "thanks" as play. With a model reading the message, the style family gets only what really is
     style: how much shorter or slower than their own normal (v1's length and pace numbers). v1's state
     and word-list signals are still computed by v1 and still returned, unchanged, for the code that
     reads them, but they no longer move v2's reading.
  3. The say-versus-show gap is checked every turn ("I'm fine" while the rest says otherwise).
  4. Style alone can raise "noticed" but never "strong" (situation_reading's rule, kept).
  5. Exit words always win, before any model runs.
  6. No model, no change: when the model cannot run, v2 returns v1's payload exactly as v1 would, with
     the situation block saying meaning was unavailable and why.
  7. The model proposes; the message must back it up (ground_form). An event whose words are not in the
     message, "I'm fine" from someone who said nothing about themselves, a correction with no "no" in it:
     each is taken away. A check can only remove a claim, never add one.
  8. Exact catches override the model where plain code is certain: "I'm fine", "I'm not okay", "that
     doesn't mean I'm okay", "No, I wasn't <word>", a direct request ("can you", "show me", "send").

PRIVACY
  The situation block's private fields (what is going on, in the person's own words) are for a model on
  the owner's machine only. card_outside is the version for any other model; it carries no memory text.

Rearview Foresight - Feic Mo Chroi
"""
from __future__ import annotations

import logging
import re
from collections import deque
from typing import Any, Deque, Dict, List, Optional, Tuple

from modules import situation_reading as sr
from modules.affect_context_engine import AffectContextEngine

logger = logging.getLogger(__name__)

SCHEMA_VERSION_V2 = 1
RECENT_TURNS = 6


_WORD = re.compile(r"[a-z0-9']+")
_SMALL = {"the", "a", "an", "and", "or", "of", "to", "in", "on", "at", "for", "with", "is", "it", "was", "be",
          "their", "they", "them", "his", "her", "my", "your", "none", "nothing", "summary", "words", "most",
          "six", "this", "that", "about", "some", "something", "person"}
_FIRST_PERSON = re.compile(r"\b(i|i'm|im|i've|i'd|i'll|me|my|myself)\b", re.I)
_STATE_WORDS = re.compile(r"\b(fine|ok|okay|alright|all right|good|great|better|well|not|tired|sad|upset|"
                          r"angry|furious|stressed|exhausted|scared|happy)\b", re.I)
_NEGATION = re.compile(r"\b(no|not|wrong|wasn't|isn't|aren't|don't|didn't|never)\b|n't\b", re.I)
_RESOURCE_WORDS = re.compile(r"\b(number|hotline|helpline|line|therapist|counsell?or|doctor|professional|"
                             r"service|referral|clinic|support group)\b", re.I)


def _stems(text: str) -> set:
    return {w[:4] for w in _WORD.findall((text or "").lower()) if len(w) >= 3 and w not in _SMALL}


def ground_form(form: Dict[str, Any], text: str) -> Tuple[Dict[str, Any], List[str]]:
    """The model proposes; the message must back it up. Removes what a small model made up, and never adds
    anything: a check can only take a claim away. Returns (form, what was removed and why).

    - an event whose summary shares no word with the message (same first four letters) is dropped:
      a model that writes 'none', copies the instructions or names something not in the message invented it
    - a statement about their own state needs the message to speak in the first person and use a state word
    - a correction needs a "no", "not", "wrong" or similar in the message
    - asking for a service needs a word for one; an unplaced name must appear in the message
    """
    f = dict(form)
    removed: List[str] = []
    msg = _stems(text)
    kept = []
    for ev in f.get("events") or []:
        if isinstance(ev, dict) and _stems(str(ev.get("summary", ""))) & msg:
            kept.append(ev)
        else:
            removed.append(f"event not in the message: {ev.get('kind') if isinstance(ev, dict) else ev}")
    f["events"] = kept
    if f.get("self_report", "none") != "none" and not (_FIRST_PERSON.search(text) and _STATE_WORDS.search(text)):
        removed.append(f"self_report {f['self_report']}: the message says nothing about their own state")
        f["self_report"], f["self_report_plain"] = "none", False
    corr = f.get("correction") or {}
    if corr.get("present") and not _NEGATION.search(text):
        removed.append("correction: the message says no to nothing")
        f["correction"] = {"present": False, "rejected": "", "stated_instead": ""}
    if f.get("asked_for_resources") and not _RESOURCE_WORDS.search(text):
        removed.append("asked_for_resources: no service or number named")
        f["asked_for_resources"] = False
    ref = str(f.get("unclear_referent") or "")
    if ref and ref.lower() not in (text or "").lower():
        removed.append("unclear_referent: not in the message")
        f["unclear_referent"] = ""
    return f, removed


# Exact catches: what plain code can tell with certainty from the words alone. They override the model on
# these fields only. Moved unchanged from tools/alex_eq_testkit/affect_v2_lab.py (design S3, which won
# three rounds; see tools/alex_eq_testkit/AFFECT_V2_RESULTS_2026-11-30.txt).
FINE_PLAIN = re.compile(r"\b(i'?m|i am)\s+(?:really\s+|totally\s+|fully\s+)?(fine|ok|okay|alright|all right|good)\b", re.I)
NOT_FINE = re.compile(r"\b(i'?m|i am)\s+not\s+(?:really\s+)?(fine|ok|okay|alright|good)\b|"
                      r"\bdoesn'?t mean i'?m\s+(fine|ok|okay|alright)\b", re.I)
CORRECTION = re.compile(r"^\s*no\b[.,!]?\s+i\s+(wasn'?t|am not|'m not|was not)\s+(\w+)|"
                        r"\b(that'?s not what i (meant|said)|you(?:'ve| have)? (?:got|read) (?:me|it) wrong|"
                        r"you keep calling (?:it|me) (\w+))", re.I)
REQUEST = re.compile(r"^\s*(?:please\s+)?(show|give|send|explain|fix|write|draft|make|check|pull|help me|"
                     r"can you|could you|would you)\b|(?:[.!?]\s+|,\s*)(?:please\s+)?(show|give|send|explain|fix|"
                     r"write|draft|make|check|help me|can you|could you)\b", re.I)


def exact_catches(text):
    """Only what plain code can tell with certainty. Each catch names the field it sets."""
    out = {}
    low = text.strip()
    if NOT_FINE.search(low):
        out["self_report"], out["self_report_plain"] = "not_fine", True
    elif FINE_PLAIN.search(low):
        out["self_report"], out["self_report_plain"] = "fine", True
    m = CORRECTION.search(low)
    if m:
        rejected = (m.group(2) or m.group(6) or "").lower()
        out["correction"] = {"present": True, "rejected": rejected, "stated_instead": ""}
    if REQUEST.search(low):
        out["asked_for"] = "task"
    return out


def style_only_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    """The part of v1's payload the meaning reader may use as style: length and pace against the person's
    own normal, and how well v1 knows them. v1's word-list state is replaced by 'steady' (rule 2)."""
    drivers = [d for d in payload["affect"]["drivers"] if d.get("feature") in ("msg_length", "latency")]
    return {
        "affect": {"drivers": drivers},
        "reading": {"state": "steady", "confidence": float(payload["reading"]["confidence"])},
        "meta": {"baseline_maturity": float(payload["meta"]["baseline_maturity"])},
    }


class AffectContextEngineV2(AffectContextEngine):
    """Drop-in for AffectContextEngine. One instance serves many users, like v1."""

    def __init__(self, filler: Any = None, dials: Optional[sr.OwnerDials] = None, ground: bool = True) -> None:
        super().__init__()
        self.ground = ground
        if filler is None:
            from modules.affect_form_filler import FormFiller
            filler = FormFiller()
        self.filler = filler
        self.dials = dials
        self._readers: Dict[str, sr.SituationReader] = {}
        self._recent: Dict[str, Deque[str]] = {}

    def reader_for(self, user_id: str) -> sr.SituationReader:
        return self._readers.setdefault(user_id, sr.SituationReader(self.dials))

    # -- persistence of the situation side (private: stays on the owner's machine) -------------------------
    def export_situation(self, user_id: str) -> Dict[str, Any]:
        r = self._readers.get(user_id)
        return r.export_state() if r else {}

    def import_situation(self, user_id: str, data: Dict[str, Any]) -> None:
        if data:
            self.reader_for(user_id).import_state(data)

    # -- the main call -----------------------------------------------------------------------------------
    def evaluate(self, text: str, user_id: str, session_id: str = "default",
                 ts: Optional[float] = None) -> Dict[str, Any]:
        payload = super().evaluate(text, user_id, session_id, ts)      # style, exactly as v1
        skey = f"{user_id}:{session_id}"
        recent = self._recent.setdefault(skey, deque(maxlen=RECENT_TURNS))
        reader = self.reader_for(user_id)

        if sr.is_exit(text, reader.dials.exit_words):                   # rule 5: no model needed
            form: Any = {}
        else:
            form = None
            try:
                form = self.filler.fill(text, recent_turns=list(recent),
                                        rejected_readings=reader.rejected_labels())
            except Exception:
                logger.exception("affect v2: form filler raised; meaning unavailable this turn")
                form = None
        recent.append(text)

        if form is None:                                                  # rule 6: v1, unchanged
            payload["situation"] = {
                "v": SCHEMA_VERSION_V2, "meaning": "unavailable",
                "why": getattr(self.filler, "unavailable_reason", None) or "the model gave no answer",
            }
            return payload

        grounded: List[str] = []
        caught: List[str] = []
        if form:
            clean, _ = sr.validate_form(form)
            if clean is not None:
                c = exact_catches(text)
                caught = sorted(c)
                clean.update(c)
                form = clean
                if self.ground:
                    form, grounded = ground_form(clean, text)
        reading = reader.read(text, form, ts=payload["ts"], engine_payload=style_only_payload(payload))
        reading["grounding_removed"] = grounded
        reading["exact_catches"] = caught
        reading["v2"] = SCHEMA_VERSION_V2
        reading["meaning"] = "observed" if not reading["form_problems"] else "observed_with_problems"
        reading["model_seconds"] = getattr(self.filler, "last_seconds", None)
        reading["card_outside"] = reader.build_card(reading, audience="outside")
        reading["card_local"] = reader.build_card(reading, audience="local")
        payload["situation"] = reading

        # Connections into what Alex Core already reads (alex_core.py):
        #  - reading.meet_them_at becomes guidelines['operating_note'] for the reply model.
        #  - to_legacy_battery() moves the user battery (below).
        if reading["move"] != "carry_on" or reading["band"] != "quiet" or reading["gap"]:
            payload["reading"]["meet_them_at"] = reading["card_outside"]
        return payload

    @staticmethod
    def to_legacy_battery(payload: Dict[str, Any]) -> Optional[str]:
        """v1's mapping, unless meaning was read this turn. Then: an exit or a correction changes nothing,
        good news is 'charged', something strong is 'low', something noticed is 'medium'. 'Low' and
        'medium' make Alex gentler; they never start a safety state (only the keyword pass does)."""
        s = payload.get("situation") or {}
        if s.get("meaning") not in ("observed", "observed_with_problems"):
            return AffectContextEngine.to_legacy_battery(payload)
        if s["move"] in ("stop_now", "accept_correction"):
            return None
        if s["move"] == "celebrate":
            return "charged"
        if s["band"] == "strong":
            return "low"
        if s["band"] == "noticed":
            return "medium"
        return AffectContextEngine.to_legacy_battery(payload)

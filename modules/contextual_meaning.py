"""Contextual Meaning Resolver (CMR).

Canonical, provider-independent meaning state.  CMR resolves rather than
classifies: witnesses contribute bounded evidence, ambiguity is preserved, and
later evidence may revise a state without rewriting the immutable source turn.

Provenance: recovered from PubPartner_FORWARD_INTEGRATION_2026-10-06.zip,
pubcast_agent_continue/modules/contextual_meaning.py (SHA-256
fc61327eb196535668daf64e5eee04715cb59d11f22fed03f15a0ad9c04a5837), staged in
parts-assembly by ChatGPT (OpenAI) on 2026-12-13 (commit 9c136c7).

Changes from the donor, Claude Opus 5.5, 2026-12-14 (each found by running the
donor, each covered by tests/test_contextual_meaning.py):
- A message with only its surface reading is no longer flagged ambiguous. The
  donor marked every plain sentence ambiguous (0.55 < 0.60) and its information
  request then claimed "multiple readings remain materially plausible" when
  only one reading existed. Confidence 0.55 still says "surface only".
- Witness and attention confidences must be finite numbers in [0, 1]. The
  donor raised on text (which would end the turn) and turned NaN into 1.0, so
  a broken witness outranked everything. Invalid input is now skipped and
  noted in ``annotations``.
- Contradictions must be a list; the donor split a plain string into letters.
  Claims and referents must be dicts. Witness count is bounded.
- An empty utterance is recorded as empty, not as an ambiguity to resolve.
- resolution_depth counts evidence actually used (the donor counted any
  non-empty argument, rejected or not).
- ref_only() is the donor's FCP1 source-custody compaction, as a function.
Algorithm, weights, thresholds, deictic rule and schema are otherwise the donor's.
"""
from __future__ import annotations

import math, re, time, uuid
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Sequence

SCHEMA = "pubcast.meaning.v1"
MAX_WITNESSES = 24
_DEICTIC = re.compile(r"\b(this|that|these|those|there|it)\b", re.I)


def _clip(v: Any, n: int = 360) -> str:
    s = str(v or "").strip()
    return s if len(s) <= n else s[: n-1] + "…"


def _confidence(value: Any, default: Optional[float] = None) -> Optional[float]:
    """A finite number in [0, 1], else None. Missing values take ``default``."""
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    value = float(value)
    if not math.isfinite(value) or value < 0.0 or value > 1.0:
        return None
    return value


def _rows(value: Any) -> List[Any]:
    return list(value) if isinstance(value, (list, tuple)) else []

@dataclass
class MeaningCandidate:
    meaning: str
    confidence: float
    evidence_refs: List[str] = field(default_factory=list)
    contradictions: List[str] = field(default_factory=list)
    claims: List[Dict[str, Any]] = field(default_factory=list)

@dataclass
class MeaningState:
    meaning_id: str
    source_ref: str
    raw_utterance_ref: str
    literal_reading: str
    candidate_meanings: List[Dict[str, Any]]
    selected_meaning: str
    secondary_meanings: List[str]
    confidence: float
    ambiguity_remaining: bool
    referents: List[Dict[str, Any]] = field(default_factory=list)
    active_frame: str = ""
    speech_act: str = "statement"
    evidence_refs: List[str] = field(default_factory=list)
    contradictions: List[str] = field(default_factory=list)
    resolution_depth: int = 0
    revision_status: str = "current"
    claims: List[Dict[str, Any]] = field(default_factory=list)
    annotations: List[str] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)
    schema: str = SCHEMA
    def to_dict(self) -> Dict[str, Any]: return asdict(self)

class ContextualMeaningResolver:
    """Evidence-fed resolver with graceful ignorance and no private user model."""
    def resolve(self, *, utterance: str, source_ref: str, history: Sequence[Dict[str, Any]] = (),
                relationship_guidance: Sequence[Dict[str, Any]] = (), witnesses: Sequence[Dict[str, Any]] = (),
                active_frame: str = "", attention: Optional[Dict[str, Any]] = None) -> MeaningState:
        text = str(utterance or "").strip()
        evidence, contradictions, referents, annotations = [], [], [], []
        candidates: List[MeaningCandidate] = []
        # Candidate 1 is always literal/surface. We never destroy it.
        candidates.append(MeaningCandidate(_clip(text), .55 if text else 0.0, ["surface:text"]))
        evidence.append("surface:text")
        if not text:
            annotations.append("empty_utterance")
        # Witnesses are the extension seam for syntax, host/UI, vision, System Alex,
        # world state, and stronger-model adjudication. They do not become authority.
        witness_rows = _rows(witnesses)
        if len(witness_rows) > MAX_WITNESSES:
            annotations.append(f"witnesses_truncated:{len(witness_rows)}>{MAX_WITNESSES}")
        used_witnesses = False
        for i, w in enumerate(witness_rows[:MAX_WITNESSES]):
            if not isinstance(w, dict): continue
            ref = _clip(w.get("ref") or f"witness:{i}", 120)
            conf = _confidence(w.get("confidence"), .5)
            if conf is None:
                annotations.append(f"witness_rejected:{ref}:confidence")
                continue
            if w.get("contradictions") is not None and not isinstance(w.get("contradictions"), (list, tuple)):
                annotations.append(f"witness_rejected:{ref}:contradictions")
                continue
            w_contradictions = [_clip(x, 180) for x in _rows(w.get("contradictions")) if str(x or "").strip()]
            w_claims = [x for x in _rows(w.get("claims")) if isinstance(x, dict)]
            if w.get("meaning") and isinstance(w["meaning"], str):
                candidates.append(MeaningCandidate(_clip(w["meaning"]), conf, [ref], w_contradictions, w_claims))
            used_witnesses = True
            evidence.append(ref)
            contradictions.extend(w_contradictions)
            referents.extend(x for x in _rows(w.get("referents")) if isinstance(x, dict))
        # Shared/relationship context is a bounded prior, never a hard-coded phrase dictionary.
        rel_refs=[]
        for row in _rows(relationship_guidance):
            if isinstance(row,dict) and row.get("text"):
                rel_refs.append(str(row.get("id") or row.get("lesson_id") or "relationship"))
        if rel_refs: evidence.extend(f"relationship:{r}" for r in rel_refs[:6])
        # Deictic language with no supplied referent is explicitly unresolved.
        deictic = bool(_DEICTIC.search(text))
        attention_used = isinstance(attention, dict) and bool(attention)
        if deictic and not referents and attention_used:
            target=attention.get("current_focus") or attention.get("selected")
            if target:
                focus_conf = _confidence(attention.get("confidence"), .65)
                if focus_conf is None:
                    annotations.append("attention_rejected:confidence")
                else:
                    referents.append({"surface":"deictic","target":_clip(target,180),"confidence":focus_conf,"source":"attention"})
                    evidence.append("attention:current_focus")
        speech="question" if text.endswith("?") else ("request" if re.match(r"^(please\s+)?(show|tell|find|make|build|fix|send|look|check|remind)\b",text,re.I) else "statement")
        # Rank supplied interpretations. Surface wins only when nothing stronger exists.
        candidates.sort(key=lambda c:c.confidence, reverse=True)
        chosen=candidates[0]
        second=[c.meaning for c in candidates[1:3] if c.meaning and c.meaning != chosen.meaning]
        competing = len(candidates) > 1
        gap=(chosen.confidence - candidates[1].confidence) if competing else chosen.confidence
        # Ambiguity needs a reason: an unresolved referent, or rival readings that
        # are close or weak. A lone surface reading is low-depth, not ambiguous.
        unresolved=bool(text) and ((deictic and not referents) or (competing and (gap < .15 or chosen.confidence < .60)))
        confidence=min(chosen.confidence, .59) if deictic and not referents else chosen.confidence
        return MeaningState(
            meaning_id=f"meaning_{uuid.uuid4().hex[:12]}", source_ref=source_ref, raw_utterance_ref=source_ref,
            literal_reading=_clip(text), candidate_meanings=[asdict(c) for c in candidates[:6]], selected_meaning=chosen.meaning,
            secondary_meanings=second, confidence=round(confidence,3), ambiguity_remaining=unresolved,
            referents=referents[:12], active_frame=_clip(active_frame,180), speech_act=speech,
            evidence_refs=list(dict.fromkeys(evidence))[:30], contradictions=list(dict.fromkeys(contradictions))[:12],
            resolution_depth=1 if used_witnesses or rel_refs or attention_used else 0, claims=chosen.claims[:12],
            annotations=annotations[:12])

    @staticmethod
    def information_request(state: MeaningState) -> Optional[Dict[str, Any]]:
        if not state.ambiguity_remaining: return None
        if _DEICTIC.search(state.literal_reading) and not state.referents:
            return {"need":"referent","best_sources":["attention","host_state","visual_frame"],"reason":"surviving meaning depends on what the deictic expression refers to","cost_preference":"structured_before_visual"}
        return {"need":"discriminating_context","best_sources":["recent_conversation","active_frame","relationship_context","stronger_reasoning"],"reason":"multiple readings remain materially plausible","cost_preference":"least_expensive_sufficient"}


def ref_only(state: Dict[str, Any]) -> Dict[str, Any]:
    """Copy of a meaning-state dict with the user's own words replaced by refs.

    From the donor's FCP1Packet._compact_meaning: places that keep pointers,
    not text (turn logs), must not hold a second copy of the source message.
    The exact words live only in the VerbatimVault, restored by source_ref.
    """
    import json
    data = json.loads(json.dumps(state, ensure_ascii=False, default=str))
    literal = state.get("literal_reading")
    data["literal_reading"] = "[source_ref_only]"
    if literal and data.get("selected_meaning") == literal:
        data["selected_meaning"] = "[surface_reading_ref_only]"
    for candidate in data.get("candidate_meanings") or []:
        if literal and candidate.get("meaning") == literal:
            candidate["meaning"] = "[surface_reading_ref_only]"
    data["secondary_meanings"] = ["[surface_reading_ref_only]" if literal and m == literal else m
                                  for m in data.get("secondary_meanings") or []]
    return data

"""Contextual Meaning Resolver (CMR).

Canonical, provider-independent meaning state.  CMR resolves rather than
classifies: witnesses contribute bounded evidence, ambiguity is preserved, and
later evidence may revise a state without rewriting the immutable source turn.
"""
from __future__ import annotations

import re, time, uuid
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Sequence

SCHEMA = "pubcast.meaning.v1"


def _clip(v: Any, n: int = 360) -> str:
    s = str(v or "").strip()
    return s if len(s) <= n else s[: n-1] + "…"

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
        evidence, contradictions, referents = [], [], []
        candidates: List[MeaningCandidate] = []
        # Candidate 1 is always literal/surface. We never destroy it.
        candidates.append(MeaningCandidate(_clip(text), .55 if text else 0.0, ["surface:text"]))
        evidence.append("surface:text")
        # Witnesses are the extension seam for syntax, host/UI, vision, System Alex,
        # world state, and stronger-model adjudication. They do not become authority.
        for i, w in enumerate(witnesses):
            if not isinstance(w, dict): continue
            ref = str(w.get("ref") or f"witness:{i}")
            if w.get("meaning"):
                candidates.append(MeaningCandidate(_clip(w["meaning"]), max(0.0,min(1.0,float(w.get("confidence",.5)))), [ref], list(w.get("contradictions") or []), list(w.get("claims") or [])))
            evidence.append(ref)
            contradictions.extend(_clip(x,180) for x in (w.get("contradictions") or []))
            referents.extend(x for x in (w.get("referents") or []) if isinstance(x,dict))
        # Shared/relationship context is a bounded prior, never a hard-coded phrase dictionary.
        rel_refs=[]
        for row in relationship_guidance:
            if isinstance(row,dict) and row.get("text"):
                rel_refs.append(str(row.get("id") or row.get("lesson_id") or "relationship"))
        if rel_refs: evidence.extend(f"relationship:{r}" for r in rel_refs[:6])
        # Deictic language with no supplied referent is explicitly unresolved.
        deictic = bool(re.search(r"\b(this|that|these|those|there|it)\b", text, re.I))
        if deictic and not referents and attention:
            target=attention.get("current_focus") or attention.get("selected")
            if target:
                referents.append({"surface":"deictic","target":_clip(target,180),"confidence":float(attention.get("confidence",.65)),"source":"attention"})
                evidence.append("attention:current_focus")
        speech="question" if text.endswith("?") else ("request" if re.match(r"^(please\s+)?(show|tell|find|make|build|fix|send|look|check|remind)\b",text,re.I) else "statement")
        # Rank supplied interpretations. Surface wins only when nothing stronger exists.
        candidates.sort(key=lambda c:c.confidence, reverse=True)
        chosen=candidates[0]
        second=[c.meaning for c in candidates[1:3] if c.meaning and c.meaning != chosen.meaning]
        gap=(chosen.confidence - candidates[1].confidence) if len(candidates)>1 else chosen.confidence
        unresolved=(deictic and not referents) or (len(candidates)>1 and gap < .15) or chosen.confidence < .60
        confidence=min(chosen.confidence, .59) if deictic and not referents else chosen.confidence
        return MeaningState(
            meaning_id=f"meaning_{uuid.uuid4().hex[:12]}", source_ref=source_ref, raw_utterance_ref=source_ref,
            literal_reading=_clip(text), candidate_meanings=[asdict(c) for c in candidates[:6]], selected_meaning=chosen.meaning,
            secondary_meanings=second, confidence=round(confidence,3), ambiguity_remaining=unresolved,
            referents=referents[:12], active_frame=_clip(active_frame,180), speech_act=speech,
            evidence_refs=list(dict.fromkeys(evidence))[:30], contradictions=list(dict.fromkeys(contradictions))[:12],
            resolution_depth=1 if witnesses or relationship_guidance or attention else 0, claims=chosen.claims[:12])

    @staticmethod
    def information_request(state: MeaningState) -> Optional[Dict[str, Any]]:
        if not state.ambiguity_remaining: return None
        if re.search(r"\b(this|that|these|those|there|it)\b", state.literal_reading, re.I) and not state.referents:
            return {"need":"referent","best_sources":["attention","host_state","visual_frame"],"reason":"surviving meaning depends on what the deictic expression refers to","cost_preference":"structured_before_visual"}
        return {"need":"discriminating_context","best_sources":["recent_conversation","active_frame","relationship_context","stronger_reasoning"],"reason":"multiple readings remain materially plausible","cost_preference":"least_expensive_sufficient"}

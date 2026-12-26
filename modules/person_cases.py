"""Cases inside one person's book (START_HERE/HEART_AND_MIND_BLUEPRINT_2026-12-12.md, section 9.3).

    "Two homes, chosen by who the case belongs to, not new databases. Cases inside one person's book (Alex's moves
    with this person, what helped them) live in the vessel's EvidenceMemory. It already keeps observations apart from
    conclusions, with evidence and corrections."

This is that home. It adds no tables: each try is an observation (a memory event) about the person, and "this course
helped this person with this kind of matter" is a claim with evidence for or against it. A green result is evidence
for, a partial result half, a red result evidence against, and a result not known yet is no evidence. The vessel's own
ladder then gives the confidence band (tentative, corroborated, confirmed), counting separate occasions rather than
repetition, because each case is its own independent occasion.

What is kept is in the program's own words: the kind of matter and the course (a manual entry's title, for instance).
Never the person's words. Every record is private to the relationship (visibility private_relationship), and nothing
here goes up to the whole copy: the whole-copy home (modules/jeremy_cases.py) gets the situation, the course and the
result, without the person.

The first live user is the Cricket line (modules/cricket_line.py): when a manual entry did not get a person there,
their own Cricket does not offer them the same entry again. Which vessel holds these cases is decided where it is
wired (main.py); see the handoff for the choice and the alternative.

No AI. No network. Built by Claude Opus 5.5 (AI, Anthropic), 2026-12-15.
"""
from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional, Set

from .case_shape import READER_VERSION, Shape, shape_of
from .jeremy_cases import GREEN, PARTIAL, RED, RESULT_WORDS, RESULTS, UNKNOWN, course_key

logger = logging.getLogger(__name__)

PREDICATE = "case_course"
BANDS = {"tentative": "once so far, so only a first sign",
         "corroborated": "on two or more separate occasions",
         "confirmed": "on three or more separate occasions, or confirmed outright"}


class PersonCases:
    """One person's cases in a vessel's EvidenceMemory. ``keeper`` is who keeps the book (the actor on the events)."""

    def __init__(self, memory: Any, keeper: str = "jeremy_cricket") -> None:
        self.memory = memory
        self.keeper = str(keeper)

    @staticmethod
    def _case_shape(situation: str) -> Dict[str, Any]:
        """Use the whole-copy shape contract, on the existing program-authored situation only.

        Person identifiers, raw requests and explanations do not enter the shape.
        Old claims are projected on read; immutable observations are never rewritten.
        """
        situation = str(situation or "")[:200]
        shape = shape_of(situation) if situation.strip() else Shape()
        return {"case_shape": json.loads(shape.to_json()), "case_shape_key": shape.key(),
                "case_shape_reader": READER_VERSION}

    @staticmethod
    def _text(situation: str, course: str) -> str:
        return f"{' '.join(str(situation).split())[:200]} | {course_key(course)[:200]}"

    def tried(self, person: str, situation: str, course: str, ref: str) -> Dict[str, Any]:
        """A course was tried for this person. The observation only; it says nothing about whether it helped."""
        from .pubpartner_vessel.models import Literalness
        event = self.memory.record_event(
            actor_id=self.keeper, subject_id=str(person), event_type="case_try",
            content=f"Tried {course} for: {situation}"[:1000], source_kind="case",
            literalness=Literalness.LITERAL.value, source_ref=f"{ref}:tried"[:300],
            metadata={"situation": situation[:200], "course": course[:400], "ref": str(ref)[:80],
                      **self._case_shape(situation)})
        return event.to_dict() if hasattr(event, "to_dict") else {"event_id": event.event_id}

    def result(self, person: str, situation: str, course: str, result: str, ref: str, how: str = "") -> Optional[Dict[str, Any]]:
        """How it turned out for this person. Returns the claim with its band, or None for a result not known yet."""
        if result not in RESULTS:
            raise ValueError("The result is green, red, partial or unknown.")
        if result == UNKNOWN:
            return None
        from .pubpartner_vessel.models import EvidencePolarity, Literalness
        event = self.memory.record_event(
            actor_id=self.keeper, subject_id=str(person), event_type="case_result",
            content=f"{course}: {RESULT_WORDS[result]} ({how or 'no reason given'})"[:1000], source_kind="case",
            literalness=Literalness.LITERAL.value, source_ref=f"{ref}:result:{result}"[:300],
            metadata={"situation": situation[:200], "course": course[:400], "ref": str(ref)[:80], "result": result,
                      **self._case_shape(situation)})
        polarity = EvidencePolarity.CONTRADICT.value if result == RED else EvidencePolarity.SUPPORT.value
        claim = self.memory.propose_claim(
            event_id=event.event_id, subject_id=str(person), predicate=PREDICATE,
            value={"situation": situation[:200], "course": course[:400]},
            normalized_text=self._text(situation, course), claim_type="case", scope="global", salience=0.4,
            proactive_use=False, evidence_polarity=polarity, evidence_weight=0.5 if result == PARTIAL else 1.0,
            independence_key=f"case:{ref}"[:300], metadata={"kept_by": self.keeper, **self._case_shape(situation)})
        return self._shape(claim)

    @staticmethod
    def _shape(claim: Any) -> Dict[str, Any]:
        d = claim.to_dict() if hasattr(claim, "to_dict") else dict(claim)
        value = d.get("value") or {}
        helped, missed = int(d.get("support_count", 0)), int(d.get("contradiction_count", 0))
        if helped == 0 and missed:
            band = f"did not help them ({missed} time{'s' if missed > 1 else ''})"
        else:
            band = f"helped them {BANDS.get(d.get('status', ''), d.get('status', ''))}"
        return {"situation": value.get("situation", ""), "course": value.get("course", ""),
                "status": d.get("status"), "confidence": round(float(d.get("confidence", 0.0)), 3),
                "helped": helped, "did_not": missed, "band": band, "claim_id": d.get("claim_id"),
                **PersonCases._case_shape(value.get("situation", ""))}

    def for_person(self, person: str, situation: str = "") -> List[Dict[str, Any]]:
        """What has been tried for this person and how it went, with the band, optionally for one kind of matter."""
        out = []
        for claim in self.memory.list_claims(subject_id=str(person), limit=500):
            if claim.predicate != PREDICATE:
                continue
            shaped = self._shape(claim)
            if situation and shaped["situation"] != " ".join(str(situation).split())[:200]:
                continue
            out.append(shaped)
        return out

    def failed_for(self, person: str, situation: str = "") -> Set[str]:
        """Courses that did not help this person and never have (by course key), so they are not offered again."""
        try:
            return {course_key(c["course"]) for c in self.for_person(person, situation) if c["helped"] == 0 and c["did_not"]}
        except Exception:
            logger.exception("A person's cases could not be read")
            return set()


__all__ = ["PersonCases", "PREDICATE", "BANDS"]

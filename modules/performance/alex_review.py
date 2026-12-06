"""Advisory performance consultations using the existing Alex contract.

No actor identity, private EQ baseline, raw camera footage or personal memory
is needed. Consult at scene beats, not video frame rate. A caller supplies
the actual Alex consultation resolver; this module never impersonates Alex.
"""
from __future__ import annotations

import asyncio
import json
import math
from typing import Awaitable, Callable, Mapping

from modules.emotional_consultation import (
    ConsultationKind, ConsultationRequest, ConsultationResult,
)

STAGES = {
    "intent": "What is the character feeling, why, what is at stake, and what might they conceal?",
    "capture": "Which observed cues carry the dramatic intent, which are ambiguous, and which are missing?",
    "retarget": "Which cues must survive avatar retargeting? Where might exaggeration or smoothing alter meaning?",
    "delivery": "How might voice, gaze, posture, timing and stillness express or contradict the character's intent?",
    "review": "Compare the intended beat with the observed performance. Suggest alternatives and state uncertainty.",
}

Resolver = Callable[[ConsultationRequest], Awaitable[ConsultationResult]]


class AlexPerformanceReview:
    """Read-only, explicitly invoked, per-beat advisory review."""
    def __init__(self, resolver: Resolver, timeout: float = 30.0):
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("positive finite consultation timeout required")
        self.resolver = resolver
        self.timeout = timeout

    async def review(self, *, stage: str, character_id: str, session_id: str,
                     beat_id: str, scene_context: str,
                     observations: Mapping[str, float] | None = None,
                     room_id: str = "") -> ConsultationResult:
        if stage not in STAGES:
            raise ValueError("unknown review stage")
        if not beat_id or not scene_context.strip() or len(scene_context) > 4000:
            raise ValueError("bounded scene context and beat ID required")
        cues = {}
        for key, value in (observations or {}).items():
            # Only numeric summaries, no private profiles or unbounded frame arrays.
            if isinstance(key, str) and len(key) <= 80 and isinstance(value, (int, float)):
                if math.isfinite(value):
                    cues[key] = float(value)
            if len(cues) >= 64:
                break
        question = (
            "Fictional character performance consultation; not a diagnosis or "
            "reading of the human performer. Do not assume observed cues reveal "
            "inner emotion. Respect the director's intent, identify ambiguity, "
            "and give advice rather than commands. "
            + STAGES[stage]
            + "\nScene context: " + scene_context
            + "\nNumeric cue summaries (omitted means unknown): "
            + json.dumps(cues, sort_keys=True)
        )
        request = ConsultationRequest(
            kind=ConsultationKind.MEANING_INTERPRETATION,
            subject_id=character_id, session_id=session_id,
            requester="performance_review", consultant="alex",
            question=question, room_id=room_id, event_id=beat_id,
            max_depth=1,
        )
        result = await asyncio.wait_for(self.resolver(request), timeout=self.timeout)
        if not isinstance(result, ConsultationResult) or result.request != request:
            raise ValueError("unmatched Alex consultation response")
        if not math.isfinite(result.confidence) or not 0 <= result.confidence <= 1:
            raise ValueError("invalid consultation confidence")
        return result

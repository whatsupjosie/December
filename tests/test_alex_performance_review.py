import asyncio
from dataclasses import replace

import pytest

from modules.emotional_consultation import ConsultationResult
from modules.performance.alex_review import AlexPerformanceReview, STAGES


def test_each_stage_uses_existing_consultation_contract():
    seen = []
    async def resolver(request):
        seen.append(request)
        return ConsultationResult(request, {"arousal": .4}, .7, "Advisory only")
    async def scenario():
        review = AlexPerformanceReview(resolver)
        for stage in STAGES:
            result = await review.review(
                stage=stage, character_id="fictional-pete", session_id="scene-1",
                beat_id=stage, scene_context="Pete hides his relief.",
                observations={"mouthSmileLeft": .2, "missing": float("nan")},
            )
            assert result.confidence == .7
    asyncio.run(scenario())
    assert len(seen) == 5
    assert len({r.correlation_id for r in seen}) == 5
    assert all(r.consultant == "alex" and r.max_depth == 1 for r in seen)
    assert all("not a diagnosis" in r.question and '"missing"' not in r.question for r in seen)
    assert all(STAGES[r.event_id] in r.question for r in seen)


def test_rejects_unmatched_consultation():
    async def resolver(request):
        return ConsultationResult(replace(request, event_id="different"), {}, .5)
    with pytest.raises(ValueError, match="unmatched"):
        asyncio.run(AlexPerformanceReview(resolver).review(
            stage="intent", character_id="fictional-pete", session_id="scene",
            beat_id="beat", scene_context="Pete is relieved.",
        ))


def test_timeout_does_not_fabricate_advice():
    async def resolver(request):
        await asyncio.sleep(1)
    with pytest.raises(asyncio.TimeoutError):
        asyncio.run(AlexPerformanceReview(resolver, timeout=.001).review(
            stage="review", character_id="fictional-pete", session_id="scene",
            beat_id="beat", scene_context="Pete is relieved.",
        ))

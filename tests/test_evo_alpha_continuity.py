"""Real Affect Dynamics and EVO actor direction regression tests."""
from dataclasses import replace
import pytest
from modules.evo.actor_continuity import ActorContinuity
from modules.evo.actor_performance import ActorIntent
from modules.evo.evo_integration import EVOOrchestrator
from modules.evo.voice_characters import get_character_profile
from modules.emotional_orchestrator import EmotionalOrchestrator

def test_performer_has_continuity_and_other_sessions_do_not_inherit_it():
    now=[0.]
    c=ActorContinuity(clock=lambda:now[0])
    a=("owner","scene","alpha-one")
    b=("owner","scene","alpha-two")
    grief=ActorIntent("pete","grief",1,"cry")
    calm=ActorIntent("pete","neutral",0,"silent")
    c.observe(grief,scope=a,event_id="loss")
    now[0]=24.
    _,out=c.observe(grief,scope=a,event_id="loss")
    assert not out["new_event"]
    assert out["display"]["intensity"]>0
    continued,p=c.observe(calm,scope=a,event_id="next")
    independent,q=c.observe(calm,scope=b,event_id="next")
    assert p["previous_residual"]>q["previous_residual"]
    assert continued.valence<independent.valence
    assert p["source"]=="director_intent"
    with pytest.raises(ValueError):
        c.observe(grief,scope=a,event_id="next")

def test_only_matching_standard_alex_judgment_is_accepted():
    broker=EmotionalOrchestrator()
    broker.publish_secondary(source="participant_self_report",subject_id="pete",session_id="scene",
        dimensions={"valence":-.5,"arousal":.5},confidence=.9,provenance="fictional self-report",event_id="cue")
    judgment=broker.adjudicate(subject_id="pete",session_id="scene")
    c=ActorContinuity()
    intent=ActorIntent("pete","grief")
    scope=("owner","scene","alpha")
    _,packet=c.observe(intent,scope=scope,event_id="cue",judgment=judgment)
    assert packet["source"]=="system_alex"
    for rejected in (replace(judgment,data_class="LIMITED"),replace(judgment,subject_id="other"),replace(judgment,session_id="other")):
        with pytest.raises(ValueError):
            c.observe(intent,scope=scope,event_id="other",judgment=rejected)

@pytest.mark.asyncio
async def test_alpha_voice_baseline_and_directed_vocal_style():
    evo=EVOOrchestrator(active_character="pete")
    profile=get_character_profile("alpha")
    assert profile.max_expressiveness>get_character_profile("pete").max_expressiveness
    tick=await evo.tick("No!",actor_intent=ActorIntent("pete","fear",1,"scream"),
        actor_scope=("owner","scene","alpha"),actor_event_id="surprise")
    p=tick.actor_performance
    assert p["voice"]["profile"]=="alpha"
    assert p["voice"]["style"]==pytest.approx(.95)
    assert p["voice"]["pitch_range"]==pytest.approx(1.)
    assert p["voice"]["audio_rendered"] is False
    assert p["affect_trajectory"]["event_id"]=="surprise"
    assert p["semantic_revision"]==p["voice_semantic_revision"]
    assert evo.active_character=="pete"

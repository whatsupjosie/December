"""Actor direction is an optional, revision-matched output of the real EVO tick."""
from unittest.mock import Mock
import pytest
from modules.evo.actor_performance import ActorIntent
from modules.evo.evo_integration import EVOOrchestrator

@pytest.mark.asyncio
@pytest.mark.parametrize("emotion,vocal,gesture,expression",[
    ("grief","cry","none","sad"),
    ("fear","scream","protect","surprised"),
    ("embarrassment","shout","none","sad"),
    ("joy","laugh","clap","happy"),
])
async def test_actor_and_voice_share_one_tick(emotion,vocal,gesture,expression):
    evo=EVOOrchestrator()
    generate=Mock(wraps=evo.prosody_engine.get_synthesis_params)
    evo.prosody_engine.get_synthesis_params=generate
    tick=await evo.tick("An actor's line.",actor_intent=ActorIntent("pete",emotion,.8,vocal,gesture))
    p=tick.actor_performance
    assert p["performer_id"]=="pete"
    assert p["semantic_revision"]==p["voice_semantic_revision"]==tick.semantic_state.revision
    assert p["expression"]==expression
    assert p["weights"][expression]==.8
    assert p["voice"]["rate"]==tick.synthesis_params.speech_rate
    assert p["hands_required"]==(gesture!="none")
    assert p["requested_gesture"]==gesture
    assert p["tears_requested"]==(emotion=="grief" and vocal=="cry")
    assert "glove_gesture" in p["unimplemented"]
    assert generate.call_count==1

@pytest.mark.asyncio
async def test_existing_tick_unchanged_without_actor_intent():
    tick=await EVOOrchestrator().tick("Ordinary speech.")
    assert tick.actor_performance is None

@pytest.mark.parametrize("kwargs",[{"intensity":float("nan")},{"intensity":2},{"emotion":"invalid"},{"vocal":"invalid"},{"gesture":"invalid"}])
def test_invalid_intent(kwargs):
    with pytest.raises(ValueError):
        ActorIntent("pete",**kwargs)

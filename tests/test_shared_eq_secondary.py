"""Prompt delivery for the host's Evo Pete route.

These tests inspect real builders and routing with a recorded inference
boundary. They do not assert the behavior of a live language model.

Joined main-assembly 2026-12-15 (integration run row 3). The branch's other
tests here covered the old wired stack (modules/wired/gpt_adapter.py,
wired_orchestrator.py, companion_runner.py, response_composer.py), which was
archived from main-assembly in piece 5; they are kept with that stack on the
archive branch, not here.
"""

import pytest

from companion_support.eq_foundation import EQ_FOUNDATION


@pytest.mark.asyncio
async def test_evo_pete_host_route_receives_one_system_foundation_without_prompt_duplication():
    from modules.evo.epete import EPete, SystemAlert
    from modules.evo.pete import PETE_SYSTEM_PROMPT, PeteCharacter
    from modules.evo_host import EVOInferenceBackend

    recorded = []

    class RecordingInference:
        async def generate_text(self, prompt, **kwargs):
            # Exercise the same ContextPacket system builder the host's
            # Studio route uses; replace only the language-model boundary.
            recorded.append((prompt, kwargs["context"].studio_system(), kwargs))
            return {"text": "Recorded provider reply."}

    engine = EPete(llm_backend=EVOInferenceBackend(RecordingInference()))
    pete = PeteCharacter(engine)
    pete._receive_system_alert(SystemAlert(
        condition="test-alert",
        level="info",
        pete_prompt="Tell the user that the microphone is ready.",
        facts={"microphone_ready": True},
    ))

    await pete.speak("Please give me the next shot.")

    assert len(recorded) == 2  # ordinary speech and the pending spoken alert
    assert recorded[0][0].startswith(PETE_SYSTEM_PROMPT)
    assert recorded[1][0] == "Tell the user that the microphone is ready."
    for prompt, system, kwargs in recorded:
        assert EQ_FOUNDATION not in prompt
        assert system.count(EQ_FOUNDATION) == 1
        assert kwargs["requested_route"] == "studio"
        assert kwargs["allow_fallback"] is False

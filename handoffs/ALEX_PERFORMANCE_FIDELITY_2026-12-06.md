# Alex / PubCast performance fidelity — engineering handoff, 2026-12-06

## Owner direction
Preserve and improve the existing performance system. Alex should understand each step and be consulted on the emotional meaning and implications wherever her expertise is useful. Alex is an advisor, not the director, not the camera operator, and not Jeremy's authority.

## Existing systems to retain (inspected in December)
- `modules/performance/avatar_adapter.py`: canonical capture adapter; existing performance route and performer manager.
- `modules/mocap_precision.py`, `modules/mocap_integration.py`, `modules/avatar_performer.py`: physical observation, transport, retarget, layering.
- `modules/performance_capture.py`: stage performance authority and recording/reconstruction.
- `modules/affect_context_engine.py`, `modules/affect_context_engine_v2.py`, `modules/affect_dynamics.py`: existing context and emotional continuity.
- `modules/affect_choreo_bridge.py`: existing affect-to-choreography bridge, lower priority than explicit cues.
- `modules/evo/prosody_engine.py`, `modules/evo/prosody_semantic_adapter.py`, `modules/evo/facial_performance.py`: voice and observed expression; keep authority and semantic contracts.
- `modules/emotional_consultation.py`, `modules/alex_jeremy_bridge.py`: existing bounded advisory evidence and authority contract.
- `modules/eq_observation/` and PEQ: personal EQ; DO NOT train these on a person's acting as though it were that person's real emotional state.

## Alex's contribution by stage
1. Intent: character's given circumstances, inner state, objectives, relationships, stakes, contradictions and concealment.
2. Capture: distinguish measured cues from ambiguous or missing cues. Advise which details matter to a dramatic beat. Never infer a person's true feelings from their face.
3. Retarget: identify meaningful asymmetry, stillness, pacing, onset, held expression and recovery; prevent generic overlays from replacing captured acting.
4. Delivery: advise on breath, pauses, gaze, posture and prosody in context, retaining the existing affect dynamics and animation arbitration.
5. Review: compare intended beat, captured cues, rendered outcome; return uncertainty and alternatives, never require a retake solely because an interpretation differs.

## Implemented seam and limits
`modules/performance/alex_review.py` builds a typed ConsultationRequest for these five stages and awaits an explicitly supplied Alex resolver. It validates response correlation and confidence, bounds depth and time, and does not write Alex memory or alter director cues. It is not a live connection yet. No independent Alex response has been obtained. A mock resolver is only a contract test. Do not label this as working end-to-end until a real resolver is bound and verified. Do not send personal data or private footage; only authorized fictional scene context and numeric summaries.

Next integration: locate the actual authenticated Alex consultation resolver and bind at director-approved scene/beat review boundaries, outside the frame-rate loop. Keep the actor's actual motion authoritative. Never block capture or recording on Alex, network, local LLM or a timeout. Do not publish fictional performance advice into personal EQ signals. Log consultation provenance and director acceptance separately from measured mocap.

## Acceptance
- Actual Alex response at each stage, tied to the same scene and beat, with auditable provenance.
- Deliberately mismatched expressions (nervous smile, concealed grief, relief with anger) do not change the actor's personal EQ baseline.
- Alex unavailable: capture, recording and rendering still work.
- Compare source and avatar performances for blink timing, asymmetric gestures, gaze, stillness and voice; test on low-light ordinary cameras.
- Run existing performance, affect, choreography, prosody and EQ regression suites plus new review contract tests.
- No merge into main-assembly before verification and coordination with current studio work.

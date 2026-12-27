# Tuesday / Brunch compute contract recovery — 25 December 2026

Engineer: ChatGPT (OpenAI). Local cumulative Integration 21 → 22; scoped recovery, not production release acceptance.

## Inputs and provenance

- Latest full local archive discovered in Library: `PubCast_Integration_21_Recovered.zip` (Dec 23; duplicate copies Dec 24). The newer Dec 25 Claude handoff is a design/handoff package rather than a complete program. Checkpoint 21 and existing weekday recovery audit were used.
- Live December `main-assembly` tip checked: `e124a7116541d075fd79839c185e217ca355e7e6`. It is older than the recovered local assembly. No remote ref was moved; remote code must not replace the newer cumulative assembly.
- Existing audit: `PubCast_Weekday_Recovery_Audit_2026-10-23.md`, Tuesday / Brunch recovery and review rows. Performance singleton initialization already exists in cumulative `main.py` and was not duplicated.
- Donor: `whatsupjosie/Pucast-Tuesday`, Brunch commit `feffcebf1307258d287635306e9e902b20b22e9f`, `modules/llm_orchestrator.py`, Git blob `a229ef9841c0054d164df0a3da47d24d3329a98d`. Donor handoff `HANDOFF_OLLAMA_PUBCAST_MODELS_2026-04-29.md`, blob `ec9faf6e85c7919621fe15533769559275d0ba7b`. Exact donor blob was copied byte-for-byte to December Git object storage via connector and its SHA matched. No archive ref update was made; this unreferenced blob alone is not durable archival. Original remains at the pinned donor commit.
- Read START_HERE rules and owner design. Do not use Actions, overwrite newer work, push main, or misattribute commits. Direct Git resolution failed; connector can read and create Git objects but its commit schema cannot set AI author identity. Preserve local assembly rather than misattribute or push a stale base.

## Integration

Recovered the Architect-specific `think` field with explicit default false and opt-in true, and failure accounting for blank compute answers. Preserved newer model selection, GGUF precedence, timeout, semaphore, fallback, prompt composition, context and unloading settings. Studio request remains unchanged. Invalid configuration warns and fails safe. Did not replace the newer orchestrator wholesale or restore obsolete profile-selected compute-model plumbing without evidence that it remains compatible with the current design.

Files changed: `modules/llm_orchestrator.py`, `.env.example`, `USER_MANUAL.md`, `TESTS_A_PERSON_RUNS.md`; added `tests/test_tuesday_compute_contract.py`, this record and test logs. Test assertions unchanged between baseline and after runs. Stage was a full isolated copy of the cumulative source under `parts-assembly/tuesday`; after test pass the working implementation was copied to the local cumulative main-assembly and tested again.

## Evidence

- Baseline: 4 new regression tests failed (3 missing `think`, 1 incorrect success counter for blank response).
- Parts-assembly: 38 passed in 4.87s.
- Main-assembly after integration: 38 passed in 4.68s.
- Suite: `python -m pytest -q tests/test_tuesday_compute_contract.py tests/test_orchestrator.py tests/test_inference_router.py tests/test_performance_manager.py`.
- The new tests run the actual `InferenceManager.generate_text` route into the production orchestrator and HTTP client, using a real loopback socket and controlled protocol peer. The peer is not Ollama and these are not real model/hardware acceptance tests. Evidence logs in `docs/sessions/evidence/2026-12-25-tuesday-compute/`.

## Next checkpoint

Tuesday scoped compute policy is locally integrated; do not repeat. Remaining Tuesday profile and Windows helper candidates require reconciliation, not blind substitution. Next prioritized donor is Wednesday semantic runtime (`Wednesday-`, `evo-semantic-runtime` `a4b193b24c760520cfcf9eb067c68dea100b24d3`), following the existing audit; compare with the latest cumulative implementation and recover only genuinely missing production behavior. Exact archive branch preservation, remote reconciliation and real model acceptance remain outstanding. No claim of entire repository or product completion.

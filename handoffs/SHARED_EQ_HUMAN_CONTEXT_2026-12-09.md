# Shared EQ: learn the changing person

Date: 2026-12-09, America/Los_Angeles. Author: ChatGPT (OpenAI).

## Outcome and scope

Implemented on `chatgpt/shared-eq-human-context-2026-12-09` in `whatsupjosie/December`.
This is a reviewable feature branch, not a deployment or a merge into `main` or
`main-assembly`. Work began at `c9de01359ad11e9e1c9dd04cf6dab62072586e34` and was
fast-forwarded through `6616b6d2b0066a70505fae47170425271af7143c` to assembly
base `56e99d5239b72c7cd9ecefa96fd9efbc7c51d6ea` before the final combined
verification. Those upstream changes add recording-slate metadata and live
walking-page voice; both were preserved.

Curtsey asked for a shared basis for understanding human complexity across all
roles, especially Alex. Her subsequent clarification is central: the system
should learn an individual through interaction, remain responsive to growth and
changed circumstances, and treat even a longstanding personal baseline as
revisable. A new event or correction can change the meaning of an old preference;
one new reaction also need not define the person permanently.

The original public inspiration is the Dan Harmon peekaboo/comedy discussion.
Claude's supplied research and proposals were considered and extended. The
[foundation document](../docs/eq/HUMAN_CONTEXT_FOUNDATION.md) explains the
mechanism, provenance, primary-source checks, design alternatives, and twelve
written behavioral review cases.

## What changed

### Shared guidance through existing paths

`companion_support/eq_foundation.py` is the single runtime source. Its
conversational guidance is 854 characters; its observation variant is 702
characters. These are character counts, not model-token counts. The helper adds
the complete block once without rewriting authored identity text. It has no
state, storage, network, model, or private-memory dependency. Portable package
discovery already includes `companion_support*`.

The guidance asks each role to learn through permitted interactions, attend to
context and mixed feelings, follow current wishes and corrections, keep a
recognizable presence as tone changes, and use humor when welcome. It does not
turn the peekaboo illustration into an origin theory, a new emotion score, or a
fixed interpretation of laughter. The narrower reader guidance preserves the
existing facts-only form, allowed values, and no-invented-feelings contract.

| Path | Integration and executed evidence |
| --- | --- |
| Room and private character replies | `BotManager._call_provider` composes a copied config for every provider. Tests include packaged roles, synthetic Alex, new characters, all four provider branches, orchestrated Ollama and direct fallback. |
| PubPartner hosted/runtime providers | Shared friend generation contract includes the foundation. Universal provider and runtime-profile primary/fallback dispatch are exercised with recorded model boundaries. |
| Local full and compact profiles | `render_chat` preserves the foundation and exact source; its effective-message receipt identifies the foundation. Compact trimming retains it. |
| Small starter Ollama | The replacement prompt receives the same foundation rather than losing the preceding contract. Guidance formats and qualified personal lessons are preserved. |
| Portable cartridges, CLI and connector | `assemble_prompt` reserves the fixed identity/foundation block before memory packing. Existing requested-three-hundred-token budget regression passes unchanged. Portable runtime and connector checks pass. |
| Studio and Architect | Both `ContextPacket` system builders compose the foundation, preserving role and Architect output format. Composition through BotManager is idempotent. |
| Evo Pete in the host | Its existing Pete → E-Pete → EVOInferenceBackend → ContextPacket route receives one system block for speech and system alerts. Pete's combined user prompt is not modified. |
| Standalone compatibility chat | The no-spine path in `pub_partner_chat.py` receives the foundation for primary and fallback generation. Hosted use still takes the existing spine route. |
| Optional wired systems | GPT adapter, room orchestrator, companion runner and response composer compose the foundation through their existing builders. Builder/runtime tests do not establish that every optional service is active in the host. |
| Alex's meaning reader | Compact and JSON form builders use the observation variant. Tests verify actual filler call arguments, parser, grammar handoff and cache behavior with a recorded model boundary. |
| Optional Alex voice rewrite | Foundation is composed once with the supplied voice. Existing fidelity and protected-source rules remain. |

Fixed authored offline dialogue remains its existing limited behavior. Adding
instructions to a model prompt cannot make a fixed response table learn. Tests
verify that canonical offline outputs remain intact.

### Three concrete personal-context defects repaired

1. The starter prompt read only `rule` guidance. Existing relationship lessons
   use `text`, and manual guidance uses `txt`, so both were silently dropped.
   All three shapes now reach the model context.
2. `RelationshipEngine.compact` omitted a lesson's stored exceptions and
   revision information. It now carries the complete existing exception list,
   update timestamp and version. The starter retains qualified lessons as small
   structured entries with their scope and qualifications together.
3. Compact lessons clipped text at character 280 even though the existing store
   admits up to 600 characters. A later qualification could disappear while the
   earlier preference remained. The compact representation now preserves the
   full stored text within the existing limit.

The new tests use a synthetic year-old humor preference followed by a changed
present situation. They exercise real admission and storage, reconstruction,
confirmed lessons, manual guidance, all twenty permitted exceptions, a late
qualification, corrections, rejected/superseded records, and provisional
inferences. They check what reaches starter, ordinary Ollama, full and compact
prompts and what remains private. They do not fabricate a model choosing an
emotionally appropriate response.

Ollama's context reserve now accounts for the composed contract instead of
assuming the previous fixed allowance always fits it. Existing context caps and
warnings remain. Full qualifications can increase prompt size; this is not a
guarantee that every small model can consume every possible packet.

## What existing learning really does

The actual `RelationshipEngine` keeps an encounter ledger and lessons per
person/friend. Explicit user signals can be active immediately and remain
reviewable, scoped, versioned and attributable to evidence. Inferred patterns
remain provisional until reviewed. Scoped private turns retrieve relevant
confirmed lessons; other people, other friends and shared rooms do not receive
those private lessons in the tested paths.

This change repairs delivery of that learning. It does not train model weights,
invent a second memory store, or automatically infer a permanent humor preference
from a laugh. Existing contradictory preferences are not automatically
superseded: explicit reviewed updates/rejection work, and current context is
kept available to the model with the new revisable-baseline guidance.

Other mechanisms have narrower limits. The EQ observation baseline is currently
in shadow mode rather than steering replies. SituationReader has per-person
correction and outcome facilities, but inspection did not establish a durable,
automatic outcome-learning loop across all production routes. Generic Jeremy
Cricket storage is per character; the hosted scoped bridges, rather than the
generic storage class alone, provide the relevant privacy boundaries. Do not
describe this feature as complete autonomous emotional learning for every agent.

## Executed verification — RAN

**Final combined result: 313 passed, one skipped, 177 warnings, 30.07 seconds.**
The actual output is [pytest.txt](eq_foundation_2026-12-09/pytest.txt).
The skip is the optional `llama-cpp-python` checksum test: that dependency is
absent. The default Gemma reader model file is also absent; no model was
downloaded or trained. Warnings include existing datetime and test-plugin
deprecations.

The final run used the repository's declared application dependencies in an
isolated environment: Linux x86_64, Python 3.12.16, pytest 9.2.0,
pytest-asyncio 1.5.0, FastAPI 0.115.14, Starlette 0.41.3, Pydantic 2.13.4,
httpx 0.28.1, scikit-learn 1.8.0 and optional OpenAI SDK 3.66.0.
`ALEX_ENGINE_DIR` pointed to this checkout's `modules` directory so the two
existing real-affect-engine checks executed instead of skipping.

The combined run included all six `test_shared_eq_*` files plus:

- Portable prompt assembler, runtime and connector; canonical offline Pete;
  inference router and standalone PubPartner chat.
- SmolLM prompt and transport, affect v2 and SituationReader, Alex rephrasing,
  runtime-profile companion provider bridge.
- Evo host backend, orchestrator streaming, recovered companion systems,
  PEQ/affect host integration and the existing relationship-engine checks.

Significant executed boundaries:

- Real PubCast application lifespan starts with PEQ enabled; the existing tests
  confirm that public PEQ routes stay unavailable and private care is not
  broadcast. Test runtime data was isolated by `PUBCAST_DATA_DIR`.
- Real `PubPartnerSpine` → OpenAI-compatible adapter → loopback HTTP endpoint
  sends the shared system block once. Two turns reconstruct the spine against
  the same disposable files and preserve exact source records. The endpoint
  returns a clearly synthetic stream; it is not a language model.
- Real storage/retrieval and review APIs exercise per-person separation,
  corrections and reconstruction. Other provider tests use recorded SDK/HTTP
  or inference boundaries and are labeled accordingly.
- Isolated execution of the original base functions reproduced the missing
  starter guidance and omitted lesson exceptions. The working functions retain
  them. The long-preference test failed before the 600-character fix and passed
  afterward through the same test command.

An initial broad run failed because the generic workspace environment lacked
Jinja and used different FastAPI/Starlette versions. Subsequent startup attempts
identified omitted sparse-checkout runtime and UI resource directories. The
declared dependencies and required tracked directories were materialized;
the unchanged host check then passed. No production workaround was added for
those environment deficiencies. An initial loopback test inherited a SOCKS
proxy without its optional package; the test now isolates its loopback proxy
configuration, and the declared application dependencies also include SOCKS
support.

No tracked runtime data changed. The canonical Alex vessel remains Git blob
`96fa66a728d07d5ff43b0d3d7fc17a466765cec1`. Its contents were not inspected or
edited for this task. Authored character profiles and original dialogue were
preserved. No GitHub Actions were requested; the feature branch does not match
the inspected workflow triggers.

## Claude collaboration and unmerged work

The supplied docs-only patch identified itself as
`f009895b0aa8fcaf4b200762faf0a5885eab135d`. Neither that object nor its named branch
could be retrieved from this origin during verification. Its supplied text was
still useful and is credited in the foundation document; no claim of applying
that Git commit is made.

The separate `claude/alex-reads-the-room-2026-12-02` branch was verified at
`5e30c1bfcebce419bde3b1606d80bc5aaec4879c`, with common ancestor
`1f4bf47475efaeb9453241bc9cdee395dce16ecc`. It is unmerged. Its per-turn PEQ
reading originally needed a local-renderer connection, which that branch later
adds. Our shared guidance is composed directly in the local renderer, so the
absence of that PEQ branch does not prevent this foundation reaching Alex.

Sixteen relevant public code files combined cleanly in disposable three-way
source checks. That is source compatibility evidence, not a full integration or
runtime test. Do not overlay its old core/bots snapshots onto the newer assembly:
that would regress newer private-log redaction and Nudge handling.

Unmerged training/evaluation tools read a stored system template, and their
notebook pins the older branch. They require template regeneration or explicit
composition from a future integrated source before claiming this foundation is
included. The inspected evaluator also penalizes safety-check/emergency-support
language in its distress family; review those criteria in context before using
them for training or acceptance. No training code, model or scoring changes from
that branch were silently adopted here.

## Untested and remaining boundaries

- **WROTE NOT RUN:** the twelve behavioral cases in the foundation document.
  No live local or hosted model was evaluated for emotional response quality,
  reader-form adherence with the new prompt, false-positive reduction or
  individual adaptation. Prompt delivery is not a substitute for that evidence.
- **UNKNOWN:** actual Windows behavior and every optional service's normal UI
  activation. No browser behavior claim is made for this prompt/storage change.
- An arbitrary external standalone E-Pete backend can bypass the host's system
  composition. Its foreign interface is not modified or certified here.
- Long contextual packets still need adequate model capacity. Local registered
  model transport retains its existing tokenizer preflight; ordinary Ollama
  reserve remains an estimate with a warning rather than a universal fit proof.

The next behavioral evaluation should use the preferred installed model through
the real page and provider path, preserve the exact outgoing prompt and version,
and evaluate the current-person scenarios without converting them into global
emotion rules. Continue using the existing reviewable relationship store.

## Integration and recovery

Review this feature commit against the current `main-assembly` tip and preserve
concurrent work. The manual addition identifies its feature-branch status. No
changes to `main`, deployment, core EQ scoring, role authority or original
character writing are part of this work.

The change is additive and reversible at code level. Revert the feature commit
to restore prior prompt composition and compact-context behavior; retain the
user's relationship records, revisions, exceptions, exact source archive and
canonical vessel. No data migration is required, and removing the guidance is
not permission to delete learned records.

Signed: ChatGPT (OpenAI), 2026-12-09.

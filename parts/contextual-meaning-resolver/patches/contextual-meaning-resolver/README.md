# Contextual Meaning Resolver — recovered for parts-assembly

Staged by ChatGPT (OpenAI), December 13, 2026, at the owner's request:
“Could you please put meaning resolver in parts assembly?”

Status: **recovered and unit-tested; not installed in the running build**.

## Files and provenance

- `modules/contextual_meaning.py`: original resolver, byte-for-byte.
- `tests/test_contextual_meaning.py`: its original three tests, byte-for-byte.
- `patches/contextual-meaning-resolver/original-integration.txt`: exact excerpts of the original PubPartner prompt wiring, with original line numbers; reference only.

Source: `PubPartner_FORWARD_INTEGRATION_2026-10-06.zip`, directory `pubcast_agent_continue/`, recovered from the owner's saved project files. Source Library ID: `libfile_8b61acfa8e248191897e93496d20e78f`, version 2. The current saved file's metadata says it was modified October 18; October 6 is the package's name, not proof of its last edit date.

SHA-256:

- Resolver: `fc61327eb196535668daf64e5eee04715cb59d11f22fed03f15a0ad9c04a5837`
- Tests: `f23469b4382c0a15043631c9cba95666cb075be6822ac4110f1ac1387e5b1d59`

## What it does

The deterministic, provider-independent resolver retains the surface reading alongside evidence-fed candidate meanings, confidence, unresolved ambiguity, referents, frame, contradictions and source references. Attention can supply a referent. A stronger witness can supply another interpretation without deleting the literal one. `information_request()` describes which additional evidence would discriminate between the remaining possibilities.

This is turn-level interpretation. December's `modules/wired/meaning_maker.py` summarizes meaning across sessions and is a different function.

## Verification actually run

Before copying, in the donor: `python3 -m pytest -q --noconftest tests/test_contextual_meaning.py` — **3 passed**. After copying, from parts-assembly: `python3 -m pytest -q --noconftest tests/test_contextual_meaning.py` — **3 passed**. Both copied files were compared byte-for-byte with the donor.

The tests cover unresolved deictic language requesting a referent, attention supplying a referent, and a witness outranking the surface interpretation while preserving it. They do not establish semantic accuracy, production readiness, browser behavior or real-model behavior.

## Integration map for the current build

Compared against December `main-assembly` at `147c280960164a0b75aa4b2ded6d827559ba0228`. Neither this resolver nor its `MeaningState` prompt wiring was found in that build. Its newer PubPartner core must be preserved.

The donor's `modules/pubpartner_core.py`:

1. Imports and creates `ContextualMeaningResolver`.
2. Calls `resolve()` after relationship retrieval, before constructing `FCP1Packet`, with the immutable source ID, current utterance, history, relationship guidance, active frame and attention.
3. Adds any `information_request()` to the resulting meaning block.
4. Passes the block into `FCP1Packet.meaning_state`; exports `meaning` in canonical JSON and compact text, and returns `meaning_state` in the turn result.
5. Uses `_compact_meaning()` when source text is withheld. Preserve exact-source custody when adapting this to the current packet and the actual provider prompt, including `modules/smollm_prompt.py`.

The reference excerpts preserve those details. They are not a patch against current December. Do not copy the old core over the current one or merge all of parts-assembly into main-assembly.

## Known limits before promotion

- No screen capture, visual acquisition, request broker, stronger-model adjudicator, persistence or revision workflow is implemented here. Some fields reserve space for those future connections.
- `history` is accepted but unused. Relationship guidance supplies provenance references, not semantic interpretation.
- Without a stronger witness, the default literal candidate has confidence 0.55, below its 0.60 ambiguity threshold; even an ordinary clear statement remains flagged as unresolved. Supplying attention resolves a referent but does not itself raise that confidence. Do not turn every information request into a user interruption.
- Witness confidence and attention confidence parsing need boundary hardening before accepting arbitrary external values: malformed numbers can raise and non-finite values are not consistently rejected. Collection sizes and provenance also need validation.
- The donor's ref-only compaction redacts exact surface matches; it does not prove that witness-derived prose, secondary meanings, claims or contradictions cannot repeat withheld source text. Keep current audience/account/consent boundaries and test the actual model prompt before enabling this.
- Meaning is advisory interpretation, never authorization, emotional truth, or a second private user model. Reconcile with the current heart-and-mind blueprint and current Alex/Jeremy roles.

No live runtime, page, model selection or program branch was changed by this staging task. A later integration must test before and after, through the real host and prompt, and synchronize any affected standalone programs under the existing workflow.

# Piece 23: run5_patches, already in the live PubPartner sync code

Written by Claude (Opus 5.5), 2026-12-11, for the integration task "Clear the non-build pile out of main-assembly into archive".

## What was moved

- `run5_patches/` left main-assembly; the same blobs are at `run5_patches/` in this branch:
  - `engine_py.patch` (blob f0319c542afe634c7655ee30352dcdc679e711d1)
  - `service_py.patch` (blob 0fa078f73398557eb64d8b0f1fa7afed10ab8d18)
  - `store_py.patch` (blob fd2cd4124fe7ad9c56bc39ff939995f3edc2e80b)
- Nothing in main-assembly changed besides their removal.

## What they were, and why nothing was carried

Three diffs from 2026-08-16 and 17 against the PubPartner Continuity Bundle's `pubpartner_federation` (offline sync between devices): provenance fields resolved last-writer-wins, the sync clock saved to disk and recovered at start, field versions recorded when a remote creates an entity (so a second node's creation of the same id no longer silently overwrote the first), and a remote patch merged into the stored fields instead of replacing them.

All of it is already in main-assembly's `pubpartner/pubpartner_federation/` (RAN): `service_py.patch` reverse-applies cleanly, so it is applied as written; every added line of `engine_py.patch` is in `engine.py`; every added line of `store_py.patch` is in `store.py`, except that two lines now call `self._commit()` where the patch called `self.db.commit()` (a later change). The live code is the patched code plus later work, so it wins. No file referred to the patches.

## Tests, before and after (RAN)

- Before removal, the federation and companion sync tests run one by one (`test_companion_sync_durability`, `test_companion_docking`, `test_link`, `test_five_round_sync_transactions`, `pubpartner_federation/test_sync`, `test_service`, `test_concurrency`): 42 passed.
- After removal: see the ledger entry for piece 23 in parts-assembly `handoffs/INTEGRATION_RUN_2026-12-09.md`.

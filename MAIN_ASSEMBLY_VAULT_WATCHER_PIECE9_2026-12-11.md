# Piece 9: integrity checker checked against the live vault; its rule carried in (2026-12-11)

From handoffs/AUDIT_WHAT_THE_HOST_LOADS_2026-12-01.md ("NO code caller"). Blobs here are
the main-assembly ones at the piece 9 commit (5e36caf).

## Which one wins
- modules/integrity_checker.py (BackgroundIntegrityChecker, VaultFileWatcher) calls
  vault.list_files(user), vault.verify_file_integrity(file_id, user) and vault.owner_user.
  No vault in main-assembly has any of them. Direct call against the live engine:
  `check_failed 'VaultEngine' object has no attribute 'verify_file_integrity'`.
  It only detects; it never restores.
- The host's vault is modules/pubcast_vault.py PubCastVault, which wraps
  modules/vault_engine_hardened.py VaultEngine (main.py step 12, /api/vault/*). Its
  watcher checks every protected file each second and really restores from a shadow copy:
  a tampered vault copy came back as "original words" in a direct call and in the host.
- Winner: the hardened vault's watcher (it repairs; the checker cannot even run).
  Correction to handoffs/INTEGRATION_2026-11-04.md item 3, which said nothing in the vault
  restores: that was true of modules/vault_engine.py, not of the hardened engine the host uses.

## What was carried from the checker
The checker's rule: report a repair only when it was verified, and record a check that
could not run. The host run showed the live watcher needed exactly that:
- Before (real launcher, port 8157, main-assembly 2ca7404 vault file, blob e352f2b):
  owner adds a file; the lock is lifted and the vault copy changed: reverted correctly.
  Then the shadow is deleted and the vault copy changed again. The watcher re-locked the
  tampered file, then on the next pass rebuilt the missing shadow FROM the tampered copy,
  and from then on logged "INTEGRITY_VIOLATION ... Reverting." and "FILE_REVERTED
  Reverted ... to vault checksum." every second while the file still read "TAMPERED2".
  Errors inside the watch loop were swallowed silently.
- After (port 8156, piece 9): same steps. One "INTEGRITY_VIOLATION" and one
  "REVERT_FAILED ... No intact shadow backup ...; it stays modified and was re-locked."
  The shadow is not rebuilt from the tampered copy; /api/vault/integrity reports
  modified 1, healthy false. 0 tracebacks.
- Code (modules/vault_engine_hardened.py `_verify_and_restore`, `_watch_loop`): a shadow is
  used only if it matches the vault checksum; a shadow is rebuilt only from a vault copy
  that matches; FILE_REVERTED / FILE_RESTORED only after the checksum proves it, otherwise
  REVERT_FAILED / RESTORE_FAILED once per file until it is intact again; a pass that raises
  logs INTEGRITY_CHECK_FAILED once per distinct error. Success messages are unchanged.
- Previous version: main-assembly-previous-versions/2026-12-11/modules/vault_engine_hardened.py.before-piece9.

## Tests
- New tests/test_vault_watcher_truthfulness.py (6 tests) on main-assembly.
  On the old vault file: 4 failed, 2 passed (the two real-repair tests pass on both).
  After: 6 passed. With tests/test_pubcast.py and the checker's own test: 37 passed.
- tests/test_integrity_checker_truthfulness.py moves here with the checker (3 passed on
  main-assembly before the move; it tests only the checker).
- Proof script: tools in the session workspace (proof_vault.sh); results quoted above.

## Moved here
- modules/integrity_checker.py (29b7de3c2bf9875c5557fa47040fc50cd02536c6)
- tests/test_integrity_checker_truthfulness.py (2026d9b186ea5c039cd5bf24a15a0f982d91c940)

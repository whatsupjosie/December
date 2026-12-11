# Piece 18: vault_engine.py checked against vault_engine_hardened.py; hardened wins, one thing carried (2026-12-11)

## The two versions
- modules/vault_engine.py (611 lines): the earlier Iteration Wallet vault. Nothing in main-assembly
  imported it; only tests/horizon_ref_character_audit_regressions.py did, and that file was never
  run by the suite (pytest.ini collects test_*.py only).
- modules/vault_engine_hardened.py (805 lines), the live one (modules/pubcast_vault.py): per-session
  command enforcer, OS-level locks, shadow restore with checksum proof (piece 9), integrity report.
  The Iteration Wallet program branch has its own vault (iteration_wallet/vault.py), not this file.
- Winner: hardened. The old one's VaultFile and CradleProject classes have no reader; its
  _set_readonly became hardened's OSProtection.

## Carried
The old watch loop wrote a failing pass to the host log (logger.error with the traceback). The
hardened one only wrote it to the vault's own event log, which is the thing that can't be written
when the vault database is what broke. It now does both, once per distinct error.

## Test file now runs
tests/horizon_ref_character_audit_regressions.py renamed to
tests/test_horizon_ref_character_audit_regressions.py so the suite collects its 10 tests (byok
prompt lookup, recording path escapes, storage keys, user-state route, room conductor config,
vault watch loop, bubble stack exports). Its vault test now points at the hardened engine.

## Tests, before and after
- Before (main-assembly 04f8ddd): the suite collected 0 of those 10 tests. Run by hand: 10 passed.
  With test_vault_watcher_truthfulness and test_pubcast: 40 passed.
- The retargeted vault test against the hardened engine before the carry: 1 failed; after: passed.
- After: 40 passed; the suite collects all 10.
- Real launcher, vault database overwritten with junk while the watcher runs: before, 0 host log
  lines say anything; after, one "[ERROR] modules.vault_engine_hardened: Vault integrity check
  failed: file is not a database" with its traceback, and no repeats.

## Moved here
- modules/vault_engine.py (aa407520960f31f762adca46b106aaa57972c131)
- main-assembly-previous-versions/2026-12-11/modules/vault_engine_hardened.py.before-piece18 and
  tests/horizon_ref_character_audit_regressions.py.before-piece18

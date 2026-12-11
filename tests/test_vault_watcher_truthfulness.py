"""The live vault watcher must report what it actually did.

Carried from modules/integrity_checker.py (piece 9, 2026-12-11): that checker recorded a check that could not run as
"check_failed" and never claimed a repair it did not make. The hardened vault's watcher does real repairs from its
shadow copy, but it swallowed every error in its loop and, when a modified file had no shadow copy, logged "Reverting."
and then only re-locked the modified file.
"""
import os
import stat
import tempfile
from pathlib import Path

import modules.vault_engine_hardened as hardened
from modules.vault_engine_hardened import OSProtection, VaultEngine


def _vault_with_one_file(tmp_path):
    vault = VaultEngine(str(tmp_path / "vault"))
    vault.stop_watcher()
    source = tmp_path / "script.txt"
    source.write_text("original words")
    ok, _ = vault.add_file_to_vault(str(source), "proj")
    assert ok
    return vault, vault.list_vault_files("proj")[0]


def _make_writable(path: Path):
    OSProtection.unlock_directory(path.parent)
    OSProtection.unlock_file(path)
    os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)


def _events(vault):
    return [(e["event_type"], e["description"]) for e in vault.get_event_log(50)]


def test_a_tampered_file_is_reverted_from_its_shadow(tmp_path):
    vault, row = _vault_with_one_file(tmp_path)
    vault_path = Path(row["vault_path"])
    _make_writable(vault_path)
    vault_path.write_text("TAMPERED")
    vault._verify_and_restore()
    assert vault_path.read_text() == "original words"
    assert "FILE_REVERTED" in [kind for kind, _ in _events(vault)]


def test_a_revert_with_no_shadow_is_reported_as_failed_not_done(tmp_path):
    vault, row = _vault_with_one_file(tmp_path)
    vault_path, shadow_path = Path(row["vault_path"]), Path(row["shadow_path"])
    _make_writable(shadow_path)
    shadow_path.unlink()
    _make_writable(vault_path)
    vault_path.write_text("TAMPERED")
    vault._verify_and_restore()
    kinds = [kind for kind, _ in _events(vault)]
    assert "FILE_REVERTED" not in kinds
    assert "REVERT_FAILED" in kinds
    assert vault_path.read_text() == "TAMPERED"


def test_a_watch_pass_that_cannot_run_is_recorded_once(tmp_path, monkeypatch):
    vault, _ = _vault_with_one_file(tmp_path)
    passes = {"n": 0}

    def broken_pass():
        passes["n"] += 1
        if passes["n"] >= 3:
            vault._watching = False
        raise OSError("vault database locked")

    monkeypatch.setattr(vault, "_verify_and_restore", broken_pass)
    monkeypatch.setattr(hardened.time, "sleep", lambda _s: None)
    vault._watching = True
    vault._watch_loop()
    failed = [desc for kind, desc in _events(vault) if kind == "INTEGRITY_CHECK_FAILED"]
    assert passes["n"] == 3
    assert len(failed) == 1 and "vault database locked" in failed[0]


def test_after_a_failed_revert_the_shadow_is_not_rebuilt_from_the_tampered_copy(tmp_path):
    vault, row = _vault_with_one_file(tmp_path)
    vault_path, shadow_path = Path(row["vault_path"]), Path(row["shadow_path"])
    _make_writable(shadow_path)
    shadow_path.unlink()
    _make_writable(vault_path)
    vault_path.write_text("TAMPERED")
    for _ in range(4):
        vault._verify_and_restore()
    kinds = [kind for kind, _ in _events(vault)]
    assert "FILE_REVERTED" not in kinds
    assert kinds.count("REVERT_FAILED") == 1 and kinds.count("INTEGRITY_VIOLATION") == 1
    assert not shadow_path.exists() or shadow_path.read_text() != "TAMPERED"
    assert vault.get_integrity_report()["modified"] == 1


def test_a_deleted_file_is_not_restored_from_a_tampered_shadow(tmp_path):
    vault, row = _vault_with_one_file(tmp_path)
    vault_path, shadow_path = Path(row["vault_path"]), Path(row["shadow_path"])
    _make_writable(shadow_path)
    shadow_path.write_text("TAMPERED SHADOW")
    _make_writable(vault_path)
    vault_path.unlink()
    vault._verify_and_restore()
    vault._verify_and_restore()
    kinds = [kind for kind, _ in _events(vault)]
    assert "FILE_RESTORED" not in kinds and kinds.count("RESTORE_FAILED") == 1
    assert not vault_path.exists()


def test_a_deleted_file_is_restored_from_an_intact_shadow(tmp_path):
    vault, row = _vault_with_one_file(tmp_path)
    vault_path = Path(row["vault_path"])
    _make_writable(vault_path)
    vault_path.unlink()
    vault._verify_and_restore()
    assert vault_path.read_text() == "original words"
    assert "FILE_RESTORED" in [kind for kind, _ in _events(vault)]

"""Unavailable optional OS flags must be reported without blocking file recovery."""
import stat
import subprocess

import pytest

from modules import vault_engine_hardened as vault


@pytest.mark.parametrize("failure", ["missing", "timeout", "denied"])
@pytest.mark.parametrize("platform_name", ["Linux", "Darwin"])
def test_directory_tools_fail_explicitly_and_children_still_become_writable(
    tmp_path, monkeypatch, failure, platform_name,
):
    child = tmp_path / "source.txt"
    child.write_text("Original bytes remain", encoding="utf-8")
    child.chmod(stat.S_IRUSR)
    monkeypatch.setattr(vault, "SYSTEM", platform_name)
    attempts = []

    def unavailable(command, **kwargs):
        attempts.append(command)
        if failure == "missing":
            raise FileNotFoundError(command[0])
        if failure == "timeout":
            raise subprocess.TimeoutExpired(command, 5)
        return subprocess.CompletedProcess(command, 1)

    monkeypatch.setattr(vault.subprocess, "run", unavailable)
    assert vault.OSProtection.unlock_directory(tmp_path) is False
    assert attempts[0][-1] == str(tmp_path)
    assert any(command[-1] == str(child) for command in attempts)
    assert child.stat().st_mode & stat.S_IWUSR
    assert child.read_text(encoding="utf-8") == "Original bytes remain"
    assert vault.OSProtection.lock_directory(tmp_path) is False
    assert child.read_text(encoding="utf-8") == "Original bytes remain"

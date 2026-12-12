"""tools/install_local_model.ps1 downloads exactly the files the model registry pins."""
from __future__ import annotations

import re
from pathlib import Path

from modules.model_registry import get_model

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = (ROOT / "tools" / "install_local_model.ps1").read_text(encoding="utf-8")
ENTRY = re.compile(
    r"'(?P<alias>[a-z0-9.\-]+)' = @\{\s*File\s*=\s*'(?P<file>[^']+)'\s*Url\s*=\s*'(?P<url>[^']+)'"
    r"\s*Sha256\s*=\s*'(?P<sha>[0-9a-f]{64})'\s*Bytes\s*=\s*\[int64\](?P<bytes>\d+)")


def entries():
    found = {m["alias"]: m for m in ENTRY.finditer(SCRIPT)}
    assert found, "no model entries parsed from the install script"
    return found


def test_default_is_the_chosen_model():
    assert "[string]$Alias = 'gemma4-e2b'" in SCRIPT
    assert "gemma4-e2b" in entries()


def test_every_entry_matches_the_registry():
    for alias, m in entries().items():
        spec = get_model(alias)
        assert spec.file == m["file"], alias
        assert spec.sha256 == m["sha"], alias
        assert m["url"].startswith("https://huggingface.co/") and m["url"].endswith("/" + m["file"]), alias


def test_powershell_5_safe():
    # No PowerShell 7-only operators: ternary, null-coalescing, pipeline chains.
    code = "\n".join(line for line in SCRIPT.splitlines() if not line.lstrip().startswith("#"))
    for token in (" ?? ", "??=", " && ", " || ", "-Parallel"):
        assert token not in code, token
    assert "Set-StrictMode -Version 2.0" in SCRIPT

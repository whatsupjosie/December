"""Stored copies, names and user-facing protection claims match real outcomes."""
from pathlib import Path
import subprocess

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from modules import vault_engine_hardened as hardened
from modules.auth import create_access_token
from modules.pubcast_vault import PubCastVault, create_vault_router


@pytest.fixture
def vault(tmp_path, monkeypatch):
    # The foreground save/status path is under test. Do not let the periodic
    # watcher repair our deliberately changed test copies before status reads.
    monkeypatch.setattr(hardened.VaultEngine, "_start_file_watcher", lambda self: None)
    wrapped = PubCastVault(tmp_path / "vault")
    source = tmp_path / "draft.txt"
    source.write_text("Original words — unchanged.\n", encoding="utf-8")
    return wrapped, source


@pytest.mark.parametrize("name", ["/outside", "../outside", "nested/project", r"nested\project", "C:outside", ".", "..", ""])
def test_project_labels_cannot_be_paths(vault, name, tmp_path):
    wrapped, source = vault
    if name == "/outside":
        name = str(tmp_path / "outside")
    before = set(tmp_path.rglob("*"))
    ok, _ = wrapped.engine.add_file_to_vault(str(source), name)
    assert not ok
    ok, _ = wrapped.engine.create_cradle(name, str(source.parent))
    assert not ok
    assert wrapped.engine.list_vault_files() == []
    assert wrapped.engine.list_projects() == []
    assert set(tmp_path.rglob("*")) == before


@pytest.mark.parametrize("name", ["Curtsey’s stage", "release..candidate", "A-B_2.0"])
def test_valid_project_words_are_preserved_without_aliasing(vault, name):
    wrapped, source = vault
    ok, _ = wrapped.engine.create_cradle(name, str(source.parent))
    assert ok
    ok, _ = wrapped.engine.add_file_to_vault(str(source), name)
    assert ok
    [row] = wrapped.engine.list_vault_files(name)
    assert row["project_name"] == name
    assert Path(row["vault_path"]).parent.name == name
    assert Path(row["vault_path"]).read_bytes() == source.read_bytes()
    assert Path(row["shadow_path"]).read_bytes() == source.read_bytes()


def test_existing_project_symlink_cannot_redirect_new_copies(vault, tmp_path):
    wrapped, source = vault
    outside = tmp_path / "outside"
    outside.mkdir()
    (wrapped.engine.shadow_path / "production").symlink_to(outside, target_is_directory=True)
    ok, _ = wrapped.engine.add_file_to_vault(str(source), "production")
    assert not ok
    assert list(outside.iterdir()) == []
    assert wrapped.engine.list_vault_files() == []
    assert not (wrapped.engine.container_path / "production").exists()


def test_existing_destination_symlink_cannot_overwrite_outside_file(vault, tmp_path, monkeypatch):
    wrapped, source = vault
    outside = tmp_path / "independent.txt"
    outside.write_text("Independent retained bytes", encoding="utf-8")
    folder = wrapped.engine.container_path / "production"
    folder.mkdir()
    (folder / "stable_draft.txt").symlink_to(outside)
    monkeypatch.setattr(wrapped.engine, "_generate_id", lambda seed: "stable")
    assert not wrapped.engine.add_file_to_vault(str(source), "production")[0]
    assert outside.read_text(encoding="utf-8") == "Independent retained bytes"
    assert wrapped.engine.list_vault_files() == []


@pytest.mark.parametrize("version", ["../../outside", "/outside", r"nested\version", ""])
def test_versions_are_validated_before_copy_or_promotion(vault, version):
    wrapped, source = vault
    assert not wrapped.engine.add_file_to_vault(str(source), "production", version)[0]
    assert wrapped.engine.list_vault_files() == []
    assert wrapped.engine.add_file_to_vault(str(source), "production", "V1")[0]
    before = wrapped.engine.list_vault_files()
    assert not wrapped.engine.promote_version("production", version)[0]
    assert wrapped.engine.list_vault_files() == before
    assert list(wrapped.engine.archive_path.iterdir()) == []


def test_read_only_fallback_does_not_claim_kernel_immutability(vault, monkeypatch):
    wrapped, source = vault
    monkeypatch.setattr(hardened, "SYSTEM", "Linux")
    monkeypatch.setattr(hardened.subprocess, "run", lambda *args, **kwargs: subprocess.CompletedProcess(args[0], 1))
    assert hardened.OSProtection.lock_file(source) is False
    ok, message = wrapped.engine.add_file_to_vault(str(source), "production")
    assert ok  # Saving two copies succeeded even though the stronger flag did not.
    assert "unavailable" in message.lower()
    assert "protected in Vault with OS immutability" not in message
    event = wrapped.engine.get_event_log()[0]
    assert "unavailable" in event["description"].lower()


def test_real_routes_report_changed_shadow_and_keep_original_primary(vault, monkeypatch):
    wrapped, source = vault
    monkeypatch.setenv("PUBCAST_ENFORCE_AUTH", "1")
    app = FastAPI()
    app.include_router(create_vault_router(wrapped))
    headers = {"Authorization": "Bearer " + create_access_token({"sub": "vault-operator", "role": "mod"})}
    with TestClient(app) as client:
        assert client.post("/api/vault/files", headers=headers, json={
            "source_path": str(source), "project_name": "production"
        }).json()["ok"]
        [row] = wrapped.engine.list_vault_files()
        shadow = Path(row["shadow_path"])
        hardened.OSProtection.unlock_file(shadow)
        shadow.write_text("Changed shadow", encoding="utf-8")
        report = client.get("/api/vault/integrity", headers=headers).json()
        assert report["intact"] == 1
        assert report["shadow_intact"] == 0
        assert report["shadow_modified"] == 1
        assert report["healthy"] is False
        assert Path(row["vault_path"]).read_bytes() == source.read_bytes()
        shadow.unlink()
        report = client.get("/api/vault/integrity", headers=headers).json()
        assert report["shadow_missing"] == 1
        assert report["healthy"] is False


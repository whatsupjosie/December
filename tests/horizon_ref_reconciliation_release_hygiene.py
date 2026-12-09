from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.sanitize_release import sanitize

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def test_sanitizer_removes_runtime_secrets_user_profiles_and_generated_state(tmp_path: Path):
    fixtures = {
        "data/byok/secure/master.key": "secret",
        "data/secure/master.key": "secret",
        "data/users.db": "db",
        "data/global/dm_requests.sqlite3": "db",
        "data/conversation_archive/conversations.sqlite3": "db",
        "data/memory/pubcast_memory.db": "db",
        "data/memory_snapshot.json": "{}",
        "data/writers_room/documents.sqlite3": "db",
        "data/alex/josie/_alex_state.json": "{}",
        "data/blackbox/capture.bbx": "runtime",
        "data/dressing_room_security/josie.json": "{}",
        "data/pub_partner_chat/default_default.jsonl": "{}\n",
        "data/sessions/private-session.json": "{}",
        "data/pubpartner/profiles/users/josie.json": "{}",
        "data/emergency_bridge/commands/cmd.json": "{}",
        "data/logs/production.jsonl": "{}\n",
        "data/recordings/test_session/session.json": "{}",
    }
    for rel, text in fixtures.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    sanitize(tmp_path)

    for rel in fixtures:
        assert not (tmp_path / rel).exists()
    assert (tmp_path / "data/pubpartner/profiles/users/.gitkeep").is_file()
    assert (tmp_path / "data/byok/secure/.gitkeep").is_file()
    assert (tmp_path / "data/secure/.gitkeep").is_file()
    for rel in (
        "data/alex",
        "data/blackbox",
        "data/conversation_archive",
        "data/dressing_room_security",
        "data/pub_partner_chat",
        "data/sessions",
        "data/memory",
        "data/writers_room",
        "data/global",
    ):
        assert (tmp_path / rel / ".gitkeep").is_file()



def test_release_cli_omits_local_memory_and_preserves_bundled_seeds(tmp_path):
    package = tmp_path / "PubPartner package"
    vessel_file = "data/pubpartner/vessels/alex.pubpartner"
    runtime_files = (
        "data/.data_folder.lock",
        "data/byok/secure/test-owner/credentials.json",
        "data/conversation_archive/pubpartner_light.sqlite3-wal",
        "data/jeremy/memory.db",
        "data/pubpartner/calibration/test-owner/interview.json",
        "data/pubpartner/cartridges/draft/memories.db",
        "data/pubpartner/eq_observation/test-owner/readings.jsonl",
        "data/pubpartner/memory_status.json",
        "data/pubpartner/profiles/friends/alex.json",
        "data/pubpartner/receipts/test-owner/proof.json",
        "data/pubpartner/stones/test-owner.json",
        "data/pubpartner/verbatim/test-owner/session/source.utf8",
        vessel_file,
        "data/pubpartner/vessels/alex.pubpartner-wal",
        "data/pubpartner/work_notes/test-owner/note.json",
        "data/writers_room/intelligence.sqlite3",
    )
    for name in runtime_files:
        path = package / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("synthetic runtime state", encoding="utf-8")

    original = SCRIPTS.parent / vessel_file
    vessel = package / vessel_file
    clean_seed = original.read_bytes()
    vessel.write_bytes(b"X" * len(clean_seed))

    bundled_files = (
        "profiles/alex/identity.json",
        "pubpartner_example_cartridge/character.yaml",
    )
    for name in bundled_files:
        destination = package / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes((SCRIPTS.parent / name).read_bytes())
    subprocess.run([sys.executable, str(SCRIPTS / "sanitize_release.py"), str(package)], check=True)
    subprocess.run([sys.executable, str(SCRIPTS / "build_release_manifest.py"),
                    str(package), "--version", "fixture"], check=True)
    verified = subprocess.check_output([sys.executable, str(SCRIPTS / "verify_release_manifest.py"), str(package)])
    assert json.loads(verified)["ok"]
    manifest = json.loads((package / "RELEASE_MANIFEST.json").read_text(encoding="utf-8"))
    paths = {row["path"] for row in manifest["files"]}
    assert paths.isdisjoint(runtime_files)
    assert set(bundled_files) <= paths

    vessel.write_bytes(clean_seed)
    sanitize(package)
    assert vessel.read_bytes() == clean_seed


def test_sanitizer_refuses_a_checkout_before_touching_files(tmp_path):
    (tmp_path / ".git").mkdir()
    runtime_file = tmp_path / "data/users.db"
    runtime_file.parent.mkdir()
    runtime_file.write_text("synthetic account store", encoding="utf-8")

    with pytest.raises(ValueError, match="outside the Git checkout"):
        sanitize(tmp_path)

    assert runtime_file.read_text(encoding="utf-8") == "synthetic account store"

#!/usr/bin/env python3
"""Remove generated runtime state and secrets from a PubPartner release tree.

Run this only on a release copy, never on a user's live data directory.
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
from pathlib import Path

# Match the protected Git seed described in docs/ALEX_VESSEL_PROTECTION.md.
# A vessel with the same filename can contain user memories after a local run.
CANONICAL_VESSEL_SIZE = 147_456
CANONICAL_VESSEL_SHA256 = "f6b5d8901669ce8b8c27a7f06d11bd211e040c8de7c3bcb73a21b737dfa1a4a1"

RUNTIME_FILES = (
    "data/byok/secure/master.key",
    "data/secure/master.key",
    "data/governance/governance.db",
    "data/system/system_memory.db",
    "data/users.db",
    "data/vault/vault.db",
    "data/pubpartner/secure/jwt_secret.txt",
    "data/pubpartner/preflight_latest.json",
    "data/pubpartner/memory_status.json",
    "data/.data_folder.lock",
    "data/.data_folder.lock.json",
    "data/emergency_bridge/bridge_control.json",
    "data/logs/production.jsonl",
    "data/global/performance_profile.json",
    "data/global/production.json",
    "data/global/dm_requests.sqlite3",
    "data/memory/pubcast_memory.db",
    "data/memory_snapshot.json",
    "pubpartner_windows_launcher.log",
)
RUNTIME_DIRS = (
    "data/recordings/test_session",
    "data/alex",
    "data/blackbox",
    "data/dressing_room_security",
    "data/pub_partner_chat",
    "data/sessions",
    "data/byok/secure",
    "data/conversation_archive",
    "data/jeremy",
    "data/pubpartner/authority",
    "data/pubpartner/backups",
    "data/pubpartner/calibration",
    "data/pubpartner/cartridges",
    "data/pubpartner/eq_observation",
    "data/pubpartner/guidance",
    "data/pubpartner/receipts",
    "data/pubpartner/relationship",
    "data/pubpartner/sessions",
    "data/pubpartner/stones",
    "data/pubpartner/verbatim",
    "data/pubpartner/work_notes",
    "data/pubpartner/profiles",
    "data/writers_room",
    "data/pub_manager",
    "data/black_box",
    "data/emergency_saves",
    "data/alex/target-live",
    "data/alex_bridge",
)
KEEP_DIRS = (
    "data/byok/secure",
    "data/secure",
    "data/alex",
    "data/blackbox",
    "data/conversation_archive",
    "data/dressing_room_security",
    "data/pub_partner_chat",
    "data/sessions",
    "data/memory",
    "data/writers_room",
    "data/global",
    "data/governance",
    "data/system",
    "data/vault",
    "data/logs",
    "data/emergency_bridge/commands",
    "data/emergency_bridge/responses",
    "data/pubpartner/guidance",
    "data/pubpartner/receipts",
    "data/pubpartner/sessions",
    "data/pubpartner/verbatim",
    "data/pubpartner/relationship",
    "data/pubpartner/authority",
    "data/pubpartner/secure",
    "data/pubpartner/backups",
    "data/pubpartner/profiles/users",
    "data/pub_manager/authority",
    "data/black_box",
    "data/emergency_saves",
    "data/alex_bridge",
)


def sanitize(root: Path) -> list[str]:
    root = root.resolve()
    if not root.is_dir():
        raise ValueError("Specify an existing disposable release directory.")
    if any((folder / ".git").exists() for folder in (root, *root.parents)):
        raise ValueError("Sanitize a disposable release copy outside the Git checkout.")
    data = root / "data"
    if data.is_symlink() or any(path.is_symlink() for path in data.rglob("*")):
        raise ValueError("Resolve symlinks in the release copy's data directory before sanitizing.")

    removed: list[str] = []
    for rel in RUNTIME_FILES:
        path = root / rel
        if path.exists() and path.is_file():
            path.unlink()
            removed.append(rel)
    for rel in RUNTIME_DIRS:
        path = root / rel
        if path.exists():
            shutil.rmtree(path)
            removed.append(rel + "/")
    vessel_dir = root / "data/pubpartner/vessels"
    if vessel_dir.is_dir():
        for path in vessel_dir.iterdir():
            if path.is_dir():
                shutil.rmtree(path)
                removed.append(path.relative_to(root).as_posix() + "/")
            else:
                if (path.name == "alex.pubpartner"
                    and path.stat().st_size == CANONICAL_VESSEL_SIZE
                    and hashlib.sha256(path.read_bytes()).hexdigest() == CANONICAL_VESSEL_SHA256):
                    continue
                path.unlink()
                removed.append(path.relative_to(root).as_posix())
    command_dir = root / "data/emergency_bridge/commands"
    if command_dir.exists():
        for path in command_dir.glob("*.json"):
            path.unlink()
            removed.append(str(path.relative_to(root)))
    for cache in list(root.rglob("__pycache__")) + list(root.rglob(".pytest_cache")):
        if cache.is_dir():
            shutil.rmtree(cache)
            removed.append(str(cache.relative_to(root)) + "/")
    for pyc in root.rglob("*.pyc"):
        pyc.unlink(missing_ok=True)
        removed.append(str(pyc.relative_to(root)))
    for rel in KEEP_DIRS:
        folder = root / rel
        folder.mkdir(parents=True, exist_ok=True)
        (folder / ".gitkeep").touch(exist_ok=True)
    return sorted(set(removed))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Disposable release copy to sanitize")
    args = parser.parse_args()
    root = args.root.resolve()
    try:
        removed = sanitize(root)
    except ValueError as error:
        parser.error(str(error))
    print(f"Sanitized release tree: {root}")
    print(f"Removed {len(removed)} generated items.")
    for item in removed:
        print("- " + item)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

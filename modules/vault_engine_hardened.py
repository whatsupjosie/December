"""
vault_engine_hardened.py — Iteration Wallet Hardened Vault Engine
═════════════════════════════════════════════════════════════════
Replaces the original vault_engine.py with real OS-level protection.

SECURITY LAYERS (defense in depth):
  1. OS immutability flags (chflags uchg / chattr +i / icacls deny-delete)
  2. Hidden + system file attributes
  3. Server-side command validation (no client trust)
  4. Shadow backup with automatic restore on detected deletion
  5. SHA-256 integrity verification every second
  6. Three-step physical confirmation: OPEN → REMOVE → DELETE
  7. Full audit trail in SQLite with hash chain

WHAT THIS STOPS:
  - Accidental drag-to-trash (OS flag prevents deletion)
  - rm / del commands at user level (requires elevation to clear flags)
  - Malware that operates at user permission level
  - Automated scripts that try to delete without typing
  - File modification by any process (caught and reverted within 1s)

WHAT THIS DOES NOT STOP:
  - Root/admin malware that clears immutability flags first
  - Full disk format (but USB marker warns against this)
  - Physical drive destruction

Rear View Foresight LLC — Feic Mo Chroí — 2026-03-24T06:00Z
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import platform
import shutil
import sqlite3
import stat
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional, Tuple


# ─── Constants ─────────────────────────────────────────────────────────────────

logger = logging.getLogger(__name__)

VAULT_DB_NAME = "vault.db"
VAULT_CONTAINER = ".vault_container"
VAULT_ARCHIVE = ".vault_archive"
VAULT_SHADOW = ".vault_shadow"
VAULT_STAGING = ".vault_staging"
WATCH_INTERVAL = 1.0

SYSTEM = platform.system()  # "Windows", "Darwin", "Linux"


class VaultState(Enum):
    LOCKED = "locked"
    OPEN = "open"


class FileStatus(Enum):
    VAULT_PROTECTED = "vault_protected"
    REMOVED = "removed"
    ARCHIVED = "archived"


# ─── OS-Level File Protection ─────────────────────────────────────────────────

class OSProtection:
    """
    Attempt platform file protection and report whether that operation worked.
    A read-only fallback is useful but is not OS immutability.
    """

    @staticmethod
    def _directory_immutable(path: Path, *, locked: bool) -> bool:
        """Attempt the platform flag without abandoning the remaining repairs.

        A missing tool, unsupported filesystem or denied flag is a failed
        protection operation. It must neither look successful nor stop the
        existing file/shadow recovery path from attempting its own work.
        """
        if SYSTEM == "Darwin":
            command = ["chflags", "uchg" if locked else "nouchg", str(path)]
        elif SYSTEM == "Linux":
            command = ["chattr", "+i" if locked else "-i", str(path)]
        else:
            return True  # Existing protection on these systems is per file.
        try:
            result = subprocess.run(command, capture_output=True, timeout=5)
        except (OSError, subprocess.SubprocessError) as exc:
            logger.warning("Directory immutability operation unavailable for %s: %s", path, exc)
            return False
        if result.returncode != 0:
            logger.warning("Directory immutability operation failed for %s (exit %s)", path, result.returncode)
            return False
        return True

    @staticmethod
    def lock_file(path: Path) -> bool:
        """Make a file undeletable and unmodifiable at the OS level."""
        if not path.exists():
            return False
        try:
            if SYSTEM == "Darwin":
                # macOS: chflags uchg — user immutable
                # Prevents deletion even by the owner until cleared with chflags nouchg
                subprocess.run(
                    ["chflags", "uchg", str(path)],
                    capture_output=True, timeout=5, check=True,
                )
                return True

            elif SYSTEM == "Linux":
                # Linux: chattr +i — immutable flag
                # Requires root to set AND to clear. Even owner can't delete.
                result = subprocess.run(
                    ["chattr", "+i", str(path)],
                    capture_output=True, timeout=5,
                )
                if result.returncode != 0:
                    # Fallback: if not root, use chmod as best effort
                    path.chmod(stat.S_IREAD | stat.S_IRGRP | stat.S_IROTH)
                    return False
                return True

            elif SYSTEM == "Windows":
                # Windows: icacls deny delete + attrib read-only/system/hidden
                user = os.environ.get("USERNAME", "")
                acl_ok = False
                if user:
                    acl = subprocess.run(
                        ["icacls", str(path), "/deny",
                         f"{user}:(D,DC)"],
                        capture_output=True, timeout=5,
                    )
                    acl_ok = acl.returncode == 0
                attributes = subprocess.run(
                    ["attrib", "+R", "+S", "+H", str(path)],
                    capture_output=True, timeout=5,
                )
                return acl_ok and attributes.returncode == 0

            # Fallback for unknown OS
            path.chmod(stat.S_IREAD | stat.S_IRGRP | stat.S_IROTH)
            return False

        except Exception:
            # Last resort: chmod
            try:
                path.chmod(stat.S_IREAD | stat.S_IRGRP | stat.S_IROTH)
            except Exception:
                pass
            return False

    @staticmethod
    def unlock_file(path: Path) -> bool:
        """Remove OS-level protection so the file can be modified/deleted."""
        if not path.exists():
            return False
        try:
            if SYSTEM == "Darwin":
                subprocess.run(
                    ["chflags", "nouchg", str(path)],
                    capture_output=True, timeout=5,
                )

            elif SYSTEM == "Linux":
                subprocess.run(
                    ["chattr", "-i", str(path)],
                    capture_output=True, timeout=5,
                )

            elif SYSTEM == "Windows":
                subprocess.run(
                    ["attrib", "-R", "-S", "-H", str(path)],
                    capture_output=True, timeout=5,
                )
                user = os.environ.get("USERNAME", "")
                if user:
                    subprocess.run(
                        ["icacls", str(path), "/remove:d", user],
                        capture_output=True, timeout=5,
                    )

            # Make writable for the operation
            path.chmod(stat.S_IREAD | stat.S_IWRITE | stat.S_IRGRP | stat.S_IROTH)
            return True

        except Exception:
            try:
                path.chmod(stat.S_IREAD | stat.S_IWRITE | stat.S_IRGRP | stat.S_IROTH)
            except Exception:
                pass
            return False

    @staticmethod
    def lock_directory(path: Path) -> bool:
        """Lock an entire directory tree."""
        if not path.exists():
            return False
        success = True
        for child in path.rglob("*"):
            if child.is_file():
                if not OSProtection.lock_file(child):
                    success = False
        # Also protect the directory itself on macOS/Linux. Optional tooling
        # failure is reported as false, not an unhandled watcher exception.
        directory_protected = OSProtection._directory_immutable(path, locked=True)
        return success and directory_protected

    @staticmethod
    def unlock_directory(path: Path) -> bool:
        """Unlock an entire directory tree."""
        if not path.exists():
            return False
        # Unlock directory first, then attempt every child even if the platform
        # tool is unavailable. Never report complete success after such failure.
        success = OSProtection._directory_immutable(path, locked=False)
        for child in path.rglob("*"):
            if child.is_file():
                if not OSProtection.unlock_file(child):
                    success = False
        return success


# ─── Server-Side Command Enforcer ─────────────────────────────────────────────

class CommandEnforcer:
    """
    Server-side keystroke validation.
    The frontend sends individual keystrokes with timestamps.
    The SERVER validates timing — no client-side trust.
    """

    MIN_CHAR_INTERVAL = 0.04   # 40ms minimum (faster = automation)
    MAX_CHAR_INTERVAL = 15.0   # 15s max between chars
    MIN_TOTAL_CHARS = 3        # Must have typed at least 3 chars

    def __init__(self):
        self._sessions: Dict[str, _EnforcerSession] = {}
        self._lock = threading.Lock()

    def start_session(self, session_id: str) -> None:
        """Start a new command entry session."""
        with self._lock:
            self._sessions[session_id] = _EnforcerSession()

    def record_keystroke(self, session_id: str, char: str) -> bool:
        """Record a keystroke from the frontend. Returns False if suspicious."""
        with self._lock:
            session = self._sessions.get(session_id)
            if session is None:
                return False
            now = time.time()
            if session.keystrokes:
                interval = now - session.keystrokes[-1][1]
                if interval < self.MIN_CHAR_INTERVAL:
                    self._sessions.pop(session_id, None)
                    return False
                if interval > self.MAX_CHAR_INTERVAL:
                    self._sessions.pop(session_id, None)
                    return False
            session.keystrokes.append((char, now))
            return True

    def validate_command(self, session_id: str, expected: str) -> bool:
        """Validate that the typed command matches expected. Consumes the session."""
        with self._lock:
            session = self._sessions.pop(session_id, None)
            if session is None:
                return False
            typed = "".join(char for char, _ in session.keystrokes)
            if typed != expected:
                return False
            if typed != typed.upper():
                return False
            if len(session.keystrokes) < self.MIN_TOTAL_CHARS:
                return False
            return True


@dataclass
class _EnforcerSession:
    keystrokes: list = None

    def __post_init__(self):
        if self.keystrokes is None:
            self.keystrokes = []


# ─── Hardened Vault Engine ─────────────────────────────────────────────────────

class VaultEngine:
    """
    Hardened vault engine with OS-level protection, shadow backup,
    and server-side command validation.
    """

    def __init__(self, vault_root: str):
        self.vault_root = Path(vault_root)
        self.container_path = self.vault_root / VAULT_CONTAINER
        self.archive_path = self.vault_root / VAULT_ARCHIVE
        self.shadow_path = self.vault_root / VAULT_SHADOW
        self.staging_path = self.vault_root / VAULT_STAGING
        self.db_path = self.vault_root / VAULT_DB_NAME
        self.state = VaultState.LOCKED
        self.enforcer = CommandEnforcer()
        self._watching = False
        self._watcher_thread: Optional[threading.Thread] = None

        self._init_directories()
        self._init_database()
        self._start_file_watcher()

    def _init_directories(self):
        for d in [self.vault_root, self.container_path, self.archive_path,
                  self.shadow_path, self.staging_path]:
            d.mkdir(parents=True, exist_ok=True)
        # Hide vault internal directories
        if SYSTEM == "Windows":
            for d in [self.container_path, self.archive_path,
                      self.shadow_path, self.staging_path]:
                subprocess.run(["attrib", "+h", "+s", str(d)],
                              capture_output=True)

    def _init_database(self):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.executescript("""
            CREATE TABLE IF NOT EXISTS vault_files (
                file_id TEXT PRIMARY KEY,
                original_path TEXT NOT NULL,
                vault_path TEXT NOT NULL,
                shadow_path TEXT NOT NULL DEFAULT '',
                checksum TEXT NOT NULL,
                status TEXT NOT NULL,
                project_name TEXT NOT NULL,
                version TEXT DEFAULT 'V1',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                is_archive INTEGER DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS cradle_projects (
                project_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                root_folder TEXT NOT NULL,
                created_at TEXT NOT NULL,
                file_count INTEGER DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS vault_events (
                event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_type TEXT NOT NULL,
                file_id TEXT,
                description TEXT,
                timestamp TEXT NOT NULL,
                prev_hash TEXT NOT NULL DEFAULT ''
            );
        """)
        conn.commit()
        conn.close()

    # ─── State Management ──────────────────────────────────────────────────────

    def open_vault(self, session_id: str) -> Tuple[bool, str]:
        """Open the vault. Requires server-side command validation."""
        if not self.enforcer.validate_command(session_id, "OPEN"):
            return False, "OPEN command validation failed. Type OPEN manually."
        if self.state == VaultState.OPEN:
            return False, "Vault is already open."
        self.state = VaultState.OPEN
        self._log_event("VAULT_OPENED", None, "Vault opened via validated command.")
        return True, "Vault is now OPEN."

    def lock_vault(self) -> Tuple[bool, str]:
        self.state = VaultState.LOCKED
        self._log_event("VAULT_LOCKED", None, "Vault locked.")
        return True, "Vault locked."

    def is_open(self) -> bool:
        return self.state == VaultState.OPEN

    # ─── File Operations ───────────────────────────────────────────────────────

    def _storage_path(self, base: Path, *labels: str) -> Path:
        """Preserve human names, but require each to be one portable component.

        Reject an unsafe label instead of silently normalizing two different
        project names into one. Resolve existing symlinks before any copy or
        directory/database write. This is not protection against an administrator
        changing filesystem links concurrently with a save.
        """
        for label in labels:
            if (not isinstance(label, str) or not label.strip() or label in {".", ".."}
                    or label.endswith((".", " "))
                    or any(char in label for char in '/\\:<>"|?*')
                    or any(ord(char) < 32 for char in label)):
                raise ValueError("Project and version names must be names, not paths.")
        root = self.vault_root.resolve()
        resolved_base = base.resolve()
        path = base.joinpath(*labels)
        if (not resolved_base.is_relative_to(root)
                or not path.resolve().is_relative_to(resolved_base)):
            raise ValueError("The storage destination must remain inside its vault folder.")
        return path

    def add_file_to_vault(self, source_path: str, project_name: str,
                          version: str = "V1") -> Tuple[bool, str]:
        """Add a file. Creates OS-protected copy + shadow backup."""
        source = Path(source_path).resolve()
        if not source.exists():
            return False, f"File not found: {source_path}"
        if not source.is_file():
            return False, f"Not a file: {source_path}"

        try:
            primary_dir = self._storage_path(self.container_path, project_name)
            shadow_dir = self._storage_path(self.shadow_path, project_name)
            self._storage_path(self.archive_path, project_name, version)
        except (ValueError, OSError, RuntimeError) as exc:
            return False, f"File not saved: {exc}"

        file_id = self._generate_id(source_path)
        checksum = self._checksum(source)

        # Primary copy in vault container
        vault_filename = f"{file_id}_{source.name}"
        try:
            vault_path = self._storage_path(self.container_path, project_name, vault_filename)
            shadow_file = self._storage_path(self.shadow_path, project_name, vault_filename)
        except (ValueError, OSError, RuntimeError) as exc:
            return False, f"File not saved: {exc}"
        vault_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, vault_path)

        # Shadow backup copy (redundant protection)
        shadow_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, shadow_file)

        # Apply OS-level immutability to BOTH copies
        primary_protected = OSProtection.lock_file(vault_path)
        shadow_protected = OSProtection.lock_file(shadow_file)
        protection = ("OS file protection applied to both copies."
                      if primary_protected and shadow_protected else
                      "Stronger OS file protection unavailable for one or both copies; "
                      "read-only protection is best effort.")

        now = datetime.now().isoformat()
        self._db_execute(
            """INSERT OR REPLACE INTO vault_files
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (file_id, str(source), str(vault_path), str(shadow_file),
             checksum, FileStatus.VAULT_PROTECTED.value, project_name,
             version, now, now, 0),
        )
        self._log_event("FILE_ADDED", file_id,
                        f"Added {source.name} to vault project '{project_name}' "
                        f"with a primary copy and shadow backup. {protection}")
        return True, f"✓ {source.name} saved in Vault with a shadow backup. {protection}"

    def remove_file_from_vault(self, file_id: str,
                                session_id: str) -> Tuple[bool, str]:
        """Step 1: Move file from vault to staging. Requires OPEN + REMOVE command."""
        if not self.is_open():
            return False, "Vault must be OPEN first. Type OPEN to access."
        if not self.enforcer.validate_command(session_id, "REMOVE"):
            return False, "REMOVE command validation failed."

        record = self._get_file(file_id)
        if not record:
            return False, f"File {file_id} not found."
        if record["is_archive"]:
            return False, "Cannot remove archived files directly."

        vault_path = Path(record["vault_path"])
        if vault_path.exists():
            # Unlock OS protection before moving
            OSProtection.unlock_file(vault_path)
            staging_dest = self.staging_path / vault_path.name
            shutil.move(str(vault_path), staging_dest)
        else:
            staging_dest = self.staging_path / f"{file_id}_missing"

        now = datetime.now().isoformat()
        self._db_execute(
            "UPDATE vault_files SET status=?, vault_path=?, updated_at=? WHERE file_id=?",
            (FileStatus.REMOVED.value, str(staging_dest), now, file_id),
        )
        self._log_event("FILE_REMOVED", file_id,
                        "File moved to staging. Shadow backup retained.")
        return True, "✓ File removed from Vault. Use DELETE to permanently destroy."

    def delete_file(self, file_id: str, session_id: str) -> Tuple[bool, str]:
        """Step 2: Permanently delete. Requires DELETE command typed."""
        if not self.enforcer.validate_command(session_id, "DELETE"):
            return False, "DELETE command validation failed."

        record = self._get_file(file_id)
        if not record:
            return False, f"File {file_id} not found."
        if record["status"] != FileStatus.REMOVED.value:
            return False, "File must be REMOVED before DELETE."

        # Delete staging copy
        staging_path = Path(record["vault_path"])
        if staging_path.exists():
            OSProtection.unlock_file(staging_path)
            staging_path.unlink()

        # Delete shadow copy
        shadow_path = Path(record.get("shadow_path", ""))
        if shadow_path.exists():
            OSProtection.unlock_file(shadow_path)
            shadow_path.unlink()

        self._db_execute("DELETE FROM vault_files WHERE file_id=?", (file_id,))
        self._log_event("FILE_DELETED", file_id, "File permanently destroyed.")
        return True, "✓ File permanently deleted. No recovery possible."

    # ─── Cradle Management ─────────────────────────────────────────────────────

    def create_cradle(self, project_name: str,
                      root_folder: str) -> Tuple[bool, str]:
        try:
            primary_dir = self._storage_path(self.container_path, project_name)
            shadow_dir = self._storage_path(self.shadow_path, project_name)
        except (ValueError, OSError, RuntimeError) as exc:
            return False, f"Project not created: {exc}"
        primary_dir.mkdir(exist_ok=True)
        shadow_dir.mkdir(exist_ok=True)
        project_id = self._generate_id(project_name + root_folder)
        now = datetime.now().isoformat()
        self._db_execute(
            "INSERT OR REPLACE INTO cradle_projects VALUES (?,?,?,?,?)",
            (project_id, project_name, root_folder, now, 0),
        )
        self._log_event("CRADLE_CREATED", None,
                        f"Cradle created for '{project_name}'")
        return True, f"✓ Cradle created for '{project_name}'"

    def scan_cradle(self, project_name: str) -> Dict:
        cradle = self._get_cradle(project_name)
        if not cradle:
            return {"error": f"No cradle for '{project_name}'"}
        root = Path(cradle["root_folder"])
        if not root.exists():
            return {"error": f"Folder not found: {root}"}

        report = {"project": project_name,
                  "scanned_at": datetime.now().isoformat(),
                  "new_files": [], "changed_files": [],
                  "unchanged_files": [], "total_files": 0}

        vault_files = self._get_project_files(project_name)
        vault_map = {f["original_path"]: f for f in vault_files}

        for fp in root.rglob("*"):
            if fp.is_file() and not self._is_system_file(fp):
                report["total_files"] += 1
                cs = self._checksum(fp)
                sp = str(fp)
                if sp not in vault_map:
                    report["new_files"].append(
                        {"path": sp, "name": fp.name, "checksum": cs})
                elif vault_map[sp]["checksum"] != cs:
                    report["changed_files"].append(
                        {"path": sp, "name": fp.name,
                         "current_checksum": cs,
                         "vault_checksum": vault_map[sp]["checksum"]})
                else:
                    report["unchanged_files"].append(fp.name)
        return report

    def promote_version(self, project_name: str,
                        new_version: str) -> Tuple[bool, str]:
        try:
            self._storage_path(self.archive_path, project_name, new_version)
        except (ValueError, OSError, RuntimeError) as exc:
            return False, f"Version not promoted: {exc}"
        current_files = self._get_project_files(project_name)
        if not current_files:
            return False, f"No files for '{project_name}'"

        current_version = current_files[0]["version"]
        try:
            archive_dir = self._storage_path(self.archive_path, project_name, current_version)
            primary_dir = self._storage_path(self.container_path, project_name)
            if any(not Path(f["vault_path"]).resolve().is_relative_to(primary_dir.resolve())
                   for f in current_files):
                raise ValueError("An existing file record points outside its project folder.")
        except (ValueError, OSError, RuntimeError) as exc:
            return False, f"Version not promoted: {exc}"
        archive_dir.mkdir(parents=True, exist_ok=True)

        for f in current_files:
            vp = Path(f["vault_path"])
            if vp.exists():
                OSProtection.unlock_file(vp)
                ap = archive_dir / vp.name
                shutil.copy2(vp, ap)
                OSProtection.lock_file(ap)
                OSProtection.lock_file(vp)

                now = datetime.now().isoformat()
                aid = self._generate_id(f["file_id"] + current_version)
                self._db_execute(
                    "INSERT OR REPLACE INTO vault_files VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (aid, f["original_path"], str(ap), "", f["checksum"],
                     FileStatus.ARCHIVED.value, project_name,
                     current_version, f["created_at"], now, 1),
                )

        now = datetime.now().isoformat()
        self._db_execute(
            "UPDATE vault_files SET version=?, updated_at=? "
            "WHERE project_name=? AND is_archive=0",
            (new_version, now, project_name),
        )
        self._log_event("VERSION_PROMOTED", None,
                        f"'{project_name}' promoted {current_version} → {new_version}")
        return True, f"✓ {current_version} → {new_version}. Old version archived."

    # ─── File Watcher with Shadow Restore ──────────────────────────────────────

    def _start_file_watcher(self):
        self._watching = True
        self._watcher_thread = threading.Thread(
            target=self._watch_loop, daemon=True, name="vault_watcher")
        self._watcher_thread.start()

    def _watch_loop(self):
        # A pass that cannot run is recorded (carried from integrity_checker's "check_failed"), once per distinct
        # error until a pass succeeds again, so a stuck watcher shows in the event log without flooding it.
        last_error = None
        while self._watching:
            try:
                self._verify_and_restore()
                last_error = None
            except Exception as exc:
                error = f"{type(exc).__name__}: {exc}"
                if error != last_error:
                    last_error = error
                    # Also in the host log (carried from vault_engine.py, piece 18), so it shows even when the
                    # event log itself is what cannot be written.
                    logger.error("Vault integrity check failed: %s", exc, exc_info=True)
                    try:
                        self._log_event("INTEGRITY_CHECK_FAILED", None,
                                        f"Integrity check could not run: {error}")
                    except Exception:
                        pass
            time.sleep(WATCH_INTERVAL)

    def _verify_and_restore(self):
        """Check all protected files. Restore from shadow if deleted/modified.

        A repair is reported only after the checksum proves it (carried from integrity_checker, piece 9,
        2026-12-11): a shadow is used only if it still matches the vault checksum, a shadow is rebuilt only
        from a vault copy that matches it, and a file that cannot be repaired is reported once and left
        re-locked rather than "reverted" again on every pass.
        """
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute(
            "SELECT * FROM vault_files WHERE status IN (?, ?)",
            (FileStatus.VAULT_PROTECTED.value, FileStatus.ARCHIVED.value),
        )
        files = c.fetchall()
        conn.close()
        unrepaired = self.__dict__.setdefault("_unrepaired", set())

        for f in files:
            file_id = f["file_id"]
            expected = f["checksum"]
            vault_path = Path(f["vault_path"])
            shadow_path = Path(f["shadow_path"]) if f["shadow_path"] else None
            shadow_good = bool(shadow_path and shadow_path.exists()
                               and self._checksum(shadow_path) == expected)

            if not vault_path.exists():
                # FILE WAS DELETED — restore from shadow
                if file_id in unrepaired and not shadow_good:
                    continue
                self._log_event("INTEGRITY_VIOLATION", file_id,
                                f"ALERT: Vault file DELETED: {vault_path.name}. "
                                f"Restoring from shadow.")
                if shadow_good:
                    vault_path.parent.mkdir(parents=True, exist_ok=True)
                    OSProtection.unlock_file(shadow_path)
                    shutil.copy2(shadow_path, vault_path)
                    OSProtection.lock_file(shadow_path)
                    OSProtection.lock_file(vault_path)
                if vault_path.exists() and self._checksum(vault_path) == expected:
                    unrepaired.discard(file_id)
                    self._log_event("FILE_RESTORED", file_id,
                                    f"Restored {vault_path.name} from shadow backup.")
                else:
                    unrepaired.add(file_id)
                    self._log_event("RESTORE_FAILED", file_id,
                                    f"CRITICAL: No intact shadow backup for {vault_path.name}.")
                continue

            current_cs = self._checksum(vault_path)
            if current_cs != expected:
                # FILE WAS MODIFIED — revert from shadow
                if file_id in unrepaired and not shadow_good:
                    OSProtection.lock_file(vault_path)
                    continue
                self._log_event("INTEGRITY_VIOLATION", file_id,
                                f"ALERT: Unauthorized modification: {vault_path.name}. "
                                f"Reverting.")
                if shadow_good:
                    OSProtection.unlock_file(vault_path)
                    OSProtection.unlock_file(shadow_path)
                    shutil.copy2(shadow_path, vault_path)
                    OSProtection.lock_file(shadow_path)
                OSProtection.lock_file(vault_path)
                if self._checksum(vault_path) == expected:
                    unrepaired.discard(file_id)
                    self._log_event("FILE_REVERTED", file_id,
                                    f"Reverted {vault_path.name} to vault checksum.")
                else:
                    unrepaired.add(file_id)
                    self._log_event("REVERT_FAILED", file_id,
                                    f"CRITICAL: No intact shadow backup for {vault_path.name}; "
                                    f"it stays modified and was re-locked.")
                # Never rebuild a shadow from a vault copy that was just found modified.
                continue

            unrepaired.discard(file_id)
            # Vault copy matches its checksum: verify the shadow too
            if shadow_path and shadow_path.exists():
                if not shadow_good:
                    # Shadow was tampered — restore from vault
                    OSProtection.unlock_file(shadow_path)
                    shutil.copy2(vault_path, shadow_path)
                    OSProtection.lock_file(shadow_path)
            elif shadow_path and not shadow_path.exists():
                # Shadow was deleted — recreate from vault
                shadow_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(vault_path, shadow_path)
                OSProtection.lock_file(shadow_path)

    def stop_watcher(self):
        self._watching = False

    # ─── Query Methods ─────────────────────────────────────────────────────────

    def list_projects(self) -> List[dict]:
        return self._query("SELECT * FROM cradle_projects ORDER BY created_at DESC")

    def list_vault_files(self, project_name: str = None) -> List[dict]:
        if project_name:
            return self._query(
                "SELECT * FROM vault_files WHERE project_name=?", (project_name,))
        return self._query(
            "SELECT * FROM vault_files ORDER BY project_name, created_at")

    def get_event_log(self, limit: int = 100) -> List[dict]:
        return self._query(
            "SELECT * FROM vault_events ORDER BY timestamp DESC LIMIT ?",
            (limit,))

    def get_integrity_report(self) -> Dict:
        """Full integrity check report for all protected files."""
        files = self._query(
            "SELECT * FROM vault_files WHERE status IN (?, ?)",
            (FileStatus.VAULT_PROTECTED.value, FileStatus.ARCHIVED.value))
        ok = 0
        missing = 0
        modified = 0
        shadow_ok = 0
        shadow_missing = 0
        shadow_modified = 0

        for f in files:
            vp = Path(f["vault_path"])
            sp = Path(f["shadow_path"]) if f.get("shadow_path") else None

            if not vp.exists():
                missing += 1
            elif self._checksum(vp) != f["checksum"]:
                modified += 1
            else:
                ok += 1

            if sp and sp.exists():
                if self._checksum(sp) == f["checksum"]:
                    shadow_ok += 1
                else:
                    shadow_modified += 1
            elif sp:
                shadow_missing += 1

        return {
            "total_protected": len(files),
            "intact": ok,
            "missing": missing,
            "modified": modified,
            "shadow_intact": shadow_ok,
            "shadow_missing": shadow_missing,
            "shadow_modified": shadow_modified,
            "healthy": missing == 0 and modified == 0 and shadow_missing == 0 and shadow_modified == 0,
        }

    # ─── Helpers ───────────────────────────────────────────────────────────────

    def _checksum(self, path: Path) -> str:
        h = hashlib.sha256()
        try:
            with open(path, "rb") as f:
                for chunk in iter(lambda: f.read(8192), b""):
                    h.update(chunk)
        except (PermissionError, OSError):
            return ""
        return h.hexdigest()

    def _generate_id(self, seed: str) -> str:
        return hashlib.md5(
            (seed + str(time.time())).encode()
        ).hexdigest()[:12]

    def _is_system_file(self, path: Path) -> bool:
        skip = {VAULT_CONTAINER, VAULT_ARCHIVE, VAULT_SHADOW,
                VAULT_STAGING, VAULT_DB_NAME, "__pycache__", ".git",
                "node_modules", ".DS_Store"}
        return any(part in skip for part in path.parts)

    def _db_execute(self, query: str, params: tuple = ()):
        conn = sqlite3.connect(self.db_path)
        conn.execute(query, params)
        conn.commit()
        conn.close()

    def _query(self, query: str, params: tuple = ()) -> List[dict]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def _get_file(self, file_id: str) -> Optional[dict]:
        rows = self._query("SELECT * FROM vault_files WHERE file_id=?",
                           (file_id,))
        return rows[0] if rows else None

    def _get_cradle(self, project_name: str) -> Optional[dict]:
        rows = self._query("SELECT * FROM cradle_projects WHERE name=?",
                           (project_name,))
        return rows[0] if rows else None

    def _get_project_files(self, project_name: str) -> List[dict]:
        return self._query(
            "SELECT * FROM vault_files WHERE project_name=? AND is_archive=0",
            (project_name,))

    def _log_event(self, event_type: str, file_id: Optional[str], desc: str):
        now = datetime.now().isoformat()
        # Hash chain: each event includes hash of previous event
        prev = self._query(
            "SELECT event_id, description, timestamp FROM vault_events "
            "ORDER BY event_id DESC LIMIT 1")
        prev_hash = ""
        if prev:
            chain_input = f"{prev[0]['event_id']}:{prev[0]['timestamp']}:{prev[0]['description']}"
            prev_hash = hashlib.sha256(chain_input.encode()).hexdigest()[:16]

        self._db_execute(
            "INSERT INTO vault_events (event_type, file_id, description, "
            "timestamp, prev_hash) VALUES (?,?,?,?,?)",
            (event_type, file_id, desc, now, prev_hash),
        )

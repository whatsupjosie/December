"""One running program per data folder.

Why this exists
---------------
PubCast (``main.py``) and the standalone PubPartner host (``pubpartner_app.py``) both default to the same
``data`` folder. When two of them ran at once on one folder, the PubPartner debugging pass of 2026-11-27
reproduced two kinds of damage: the verbatim audit hash chain forked (1 run in 3), and both processes raced
on Alex Core's ``_affect_state.tmp``. One process alone stayed clean through 330 concurrent turns. Josie's
decision on 2026-11-30 was to put the fix in: a lock that refuses a second start on the same folder.

How it works
------------
The first program to start takes an operating-system lock on ``<data>/.data_folder.lock`` and holds it until
it exits. The operating system releases the lock when the process ends for any reason (a clean quit, a
crash, a killed window, a power cut), so a lock can never be left behind by a dead program and there is
nothing to clean up by hand. A second program that finds the lock taken stops at start-up with a plain
message naming the program that holds the folder.

* Windows: ``msvcrt.locking`` on the first byte of the lock file (non-blocking).
* macOS and Linux: ``fcntl.flock`` (non-blocking, exclusive).
* Inside one process the lock is shared and counted, so a host that is started more than once in the same
  process (the test client does this) never locks itself out.
* The holder's details (process id, host name, which program, start time) go in a separate file,
  ``<data>/.data_folder.lock.json``, because Windows does not let another process read a locked byte.
  That file is information only; the operating-system lock is the authority.

Escape hatch: set ``PUBPARTNER_DATA_LOCK=off`` (or 0, false, no) before starting to skip the lock. The start-up
log then says plainly that the folder is unprotected. It exists so a lock fault on a new machine can never
keep Josie's program from opening; it is not meant for everyday use.
"""
from __future__ import annotations

import errno
import json
import logging
import os
import socket
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict

LOCK_FILE_NAME = ".data_folder.lock"
INFO_FILE_NAME = ".data_folder.lock.json"
SWITCH = "PUBPARTNER_DATA_LOCK"
_OFF_VALUES = {"0", "off", "false", "no"}

logger = logging.getLogger(__name__)


class DataFolderBusyError(RuntimeError):
    """Another running program already holds this data folder."""

    def __init__(self, folder: Path, holder: Dict[str, Any]):
        self.folder = folder
        self.holder = dict(holder or {})
        who = self.holder.get("program") or "another program"
        pid = self.holder.get("pid")
        since = self.holder.get("started_at_text")
        details = ", ".join(part for part in (
            f"process {pid}" if pid else "",
            f"on {self.holder['hostname']}" if self.holder.get("hostname") else "",
            f"since {since}" if since else "",
        ) if part)
        super().__init__(
            f"This data folder is already in use by {who}"
            + (f" ({details})" if details else "")
            + f": {folder}. Two programs writing one folder at once can fork its memory records, so this one "
              f"will not start. Close the other window first, or give this one its own folder with "
              f"PUBPARTNER_DATA_DIR (PubPartner) or PUBCAST_DATA_DIR (PubCast). "
              f"(To skip this check on purpose: {SWITCH}=off.)"
        )


def _lock_enabled() -> bool:
    return os.environ.get(SWITCH, "").strip().lower() not in _OFF_VALUES


def _key(folder: Path) -> str:
    # normcase folds case on Windows, where C:\Data and c:\data are the same folder.
    return os.path.normcase(os.path.realpath(str(folder)))


_HELD_ELSEWHERE = {errno.EAGAIN, errno.EACCES, getattr(errno, "EDEADLOCK", errno.EDEADLK), errno.EDEADLK}

if sys.platform == "win32":  # pragma: no cover - exercised on Windows only
    import msvcrt

    def _try_lock(fd: int) -> bool:
        os.lseek(fd, 0, os.SEEK_SET)
        try:
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            return True
        except OSError as exc:
            # msvcrt reports a byte held by another process as EACCES (or EDEADLOCK). Anything else is a real fault,
            # not "in use", and must be seen as itself.
            if exc.errno in _HELD_ELSEWHERE:
                return False
            raise

    def _unlock(fd: int) -> None:
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
else:
    import fcntl

    def _try_lock(fd: int) -> bool:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except OSError as exc:
            # EWOULDBLOCK/EAGAIN/EACCES mean "held by someone else"; anything else is a real fault and must be seen.
            if exc.errno in _HELD_ELSEWHERE or exc.errno == errno.EWOULDBLOCK:
                return False
            raise

    def _unlock(fd: int) -> None:
        fcntl.flock(fd, fcntl.LOCK_UN)


@dataclass
class _Held:
    fd: int
    folder: Path
    program: str
    count: int = 1


@dataclass
class DataFolderLock:
    """A hold on one data folder. Release it with :meth:`release` (or use it as a context manager)."""

    folder: Path
    program: str
    enabled: bool
    _released: bool = field(default=False, repr=False)

    @property
    def status(self) -> Dict[str, Any]:
        return {
            "folder": str(self.folder),
            "program": self.program,
            "protected": self.enabled and not self._released,
            "switch": f"{SWITCH}=off" if not self.enabled else "",
        }

    def release(self) -> None:
        if self._released:
            return
        self._released = True
        if self.enabled:
            _release(self.folder)

    def __enter__(self) -> "DataFolderLock":
        return self

    def __exit__(self, *exc_info: Any) -> None:
        self.release()


_HELD: Dict[str, _Held] = {}
_GUARD = threading.Lock()


def read_holder(folder: Path | str) -> Dict[str, Any]:
    """The recorded details of the program holding ``folder``; empty if none were recorded or readable."""
    try:
        data = json.loads((Path(folder) / INFO_FILE_NAME).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_holder(folder: Path, program: str) -> None:
    now = time.time()
    info = {
        "program": program,
        "pid": os.getpid(),
        "hostname": socket.gethostname(),
        "started_at": now,
        "started_at_text": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now)),
    }
    target = folder / INFO_FILE_NAME
    temporary = folder / (INFO_FILE_NAME + f".{os.getpid()}.tmp")
    try:
        temporary.write_text(json.dumps(info, indent=2), encoding="utf-8")
        os.replace(temporary, target)
    except OSError:
        # The details are a courtesy for the message a second program shows; the lock itself already holds.
        logger.warning("Could not record the data-folder holder details in %s", target, exc_info=True)
        try:
            temporary.unlink()
        except OSError:
            pass


def acquire(folder: Path | str, *, program: str) -> DataFolderLock:
    """Hold ``folder`` for this process, or raise :class:`DataFolderBusyError` if another process holds it.

    Safe to call more than once in one process for the same folder; each call must be matched by one
    :meth:`DataFolderLock.release`, and the folder is let go only when the last hold is released.
    """
    folder = Path(folder).expanduser()
    folder.mkdir(parents=True, exist_ok=True)
    program = str(program or "a PubCast program")
    if not _lock_enabled():
        logger.warning("%s=off: %s is NOT protected against a second program writing it at the same time.",
                       SWITCH, folder)
        return DataFolderLock(folder=folder, program=program, enabled=False)
    key = _key(folder)
    with _GUARD:
        held = _HELD.get(key)
        if held is not None:
            held.count += 1
            return DataFolderLock(folder=folder, program=program, enabled=True)
        fd = os.open(str(folder / LOCK_FILE_NAME), os.O_RDWR | os.O_CREAT, 0o644)
        try:
            locked = _try_lock(fd)
        except BaseException:
            os.close(fd)
            raise
        if not locked:
            os.close(fd)
            raise DataFolderBusyError(folder, read_holder(folder))
        _HELD[key] = _Held(fd=fd, folder=folder, program=program)
        _write_holder(folder, program)
    logger.info("Data folder held by this %s: %s", program, folder)
    return DataFolderLock(folder=folder, program=program, enabled=True)


def _release(folder: Path) -> None:
    key = _key(folder)
    with _GUARD:
        held = _HELD.get(key)
        if held is None:
            return
        held.count -= 1
        if held.count > 0:
            return
        del _HELD[key]
        try:
            _unlock(held.fd)
        except OSError:
            logger.warning("Unlocking %s failed; the lock ends when this process exits", folder, exc_info=True)
        finally:
            os.close(held.fd)


def held_here(folder: Path | str) -> bool:
    """True while this process holds ``folder``."""
    with _GUARD:
        return _key(Path(folder)) in _HELD


__all__ = ["DataFolderBusyError", "DataFolderLock", "acquire", "held_here", "read_holder",
           "LOCK_FILE_NAME", "INFO_FILE_NAME", "SWITCH"]

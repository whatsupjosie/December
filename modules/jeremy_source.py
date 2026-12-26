"""Identify an unpacked, unchanged source release for local evidence comparisons.

This is an identity for matching observations, not a signature or an authority
grant. Never accept a claimed build label from an archive. Missing or changed
files make the inventory unusable. User data outside the inventory stays private.
"""
from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path, PurePosixPath

INVENTORY = 'PUBCAST_SOURCE.json'
CORE = {'main.py', 'run_reach.py', 'modules/jeremy_cases.py', 'modules/jeremy_investigation.py',
        'static/world_chat_widget.js', 'static/cricket_line.js'}


def inventory_bytes(entries):
    return json.dumps(entries, ensure_ascii=True, sort_keys=True, separators=(',', ':')).encode('ascii')


def archive_identity(root: Path) -> str:
    """Fail closed on a partial extraction or source drift. Read once per process."""
    manifest = root / INVENTORY
    try:
        if not manifest.is_file() or manifest.is_symlink() or manifest.stat().st_size > 8 * 1024 * 1024:
            return ''
        entries = json.loads(manifest.read_bytes())
        if not isinstance(entries, dict) or not CORE.issubset(entries):
            return ''
        for name, digest in entries.items():
            path = PurePosixPath(name)
            if (not path.parts or path.is_absolute() or '..' in path.parts or ':' in name
                    or '\\' in name or str(path) != name or not isinstance(digest, str)):
                return ''
            file = root.joinpath(*path.parts)
            if not file.is_file() or file.is_symlink() or not file.resolve().is_relative_to(root):
                return ''
            observed = hashlib.sha256()
            with file.open('rb') as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                    observed.update(chunk)
            if observed.hexdigest() != digest:
                return ''
        # Detect extra executable sources even when none of the listed files changed.
        for folder in (root, root / 'modules', root / 'static'):
            files = folder.glob('*') if folder == root else folder.rglob('*')
            for file in files:
                if file.suffix.lower() in {'.py', '.js', '.mjs', '.html'} and file.relative_to(root).as_posix() not in entries:
                    return ''
        return 'z' + hashlib.sha256(inventory_bytes(entries)).hexdigest()[:9]
    except (OSError, ValueError, RuntimeError, OverflowError):
        logging.getLogger(__name__).warning("Unable to verify packaged source. Current-build leads disabled.")
        return ''

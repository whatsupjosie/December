#!/usr/bin/env python3
"""Generate a file-integrity manifest for a prepared PubPartner release tree."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

MANIFEST_NAME = "RELEASE_MANIFEST.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument("--version", help="Release version. Defaults to VERSION in the release tree.")
    args = parser.parse_args()
    root = Path(args.root).resolve()
    if not root.is_dir():
        parser.error(f"Release directory does not exist: {root}")

    version = args.version
    if version is None:
        version_path = root / "VERSION"
        if not version_path.is_file():
            parser.error("Pass --version when the release tree has no VERSION file.")
        version = version_path.read_text(encoding="utf-8")
    version = version.strip()
    if not version:
        parser.error("Release version must be nonempty.")

    files = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        relative_path = path.relative_to(root).as_posix()
        if relative_path == MANIFEST_NAME:
            continue
        files.append({"path": relative_path, "size": path.stat().st_size, "sha256": sha256(path)})

    manifest = {
        "name": root.name,
        "version": version,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "manifest_exclusions": [MANIFEST_NAME],
        "file_count": len(files),
        "files": files,
    }
    manifest_path = root / MANIFEST_NAME
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"ok": True, "file_count": len(files), "manifest": str(manifest_path)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

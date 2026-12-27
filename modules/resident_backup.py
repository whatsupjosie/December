"""Stage the two resident SQLite databases in a new private directory.

Each SQLite online backup includes committed WAL data. Stop the app first when
a single point in time across both databases is required. No device enrollment,
network transfer, in-place restore or copying of other application data.
"""
import argparse
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile


def stage(source, destination):
    source = Path(source).resolve(strict=True)
    destination = Path(destination).absolute()
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    with tempfile.TemporaryDirectory(dir=destination.parent) as work:
        root = Path(work) / "resident"
        root.mkdir(mode=0o700)
        for rel, expected in (("memory/pubcast_memory.db", {"memory_events", "memory_installation"}),
                              ("system/system_memory.db", {"cases", "case_tries", "case_origins"})):
            original = source / rel
            if original.resolve(strict=True) != original:
                raise ValueError("linked database")
            copy = root / rel
            copy.parent.mkdir()
            with closing(sqlite3.connect(original.as_uri() + "?mode=ro", uri=True)) as src, \
                    closing(sqlite3.connect(copy)) as dest:
                src.backup(dest)
                tables = {r[0] for r in dest.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                if not expected <= tables or dest.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    raise ValueError(f"Invalid resident database {rel}")
        root.rename(destination)
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    print(stage(args.source, args.destination))

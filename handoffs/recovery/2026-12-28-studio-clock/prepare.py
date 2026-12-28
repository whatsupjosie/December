"""Check the replacement recorder or prepare a separate local Studio for verification.

This never changes the calling checkout, starts a recording, or updates a branch.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = HERE / "source"


def git(*args, cwd=ROOT):
    return subprocess.check_output(["git", *args], cwd=cwd, text=True).strip()


def require(value, reason):
    if not value:
        raise SystemExit(reason)


def blob(path):
    require(path.is_file() and path.resolve() == path, f"Missing file or unexpected link at {path}")
    return git("hash-object", "--no-filters", "--", str(path))


def plan():
    manifest = json.loads((HERE / "files.json").read_text())
    paths = manifest["files"]
    sources = {p.relative_to(SOURCE).with_suffix("").as_posix(): p
               for p in SOURCE.rglob("*.candidate")}
    require(paths and set(paths) == set(sources), "Unexpected or missing recorder source")
    jobs = []
    for path, spec in sorted(paths.items()):
        dest = ROOT / path
        require(dest.resolve() == dest and dest.is_relative_to(ROOT), f"Unsafe path {path}")
        src = sources[path]
        require(blob(src) == spec["candidate"], f"Recorder source changed at {path}")
        jobs.append((path, src, spec))
    return jobs


def check(root, jobs, prepared=False):
    for path, _, spec in jobs:
        dest = root / path
        require(dest.resolve() == dest, f"Unexpected link at {path}")
        expected = spec["candidate" if prepared else "original"]
        require((blob(dest) if dest.exists() else None) == expected,
                f"Changed target, preserve and reconcile {path}")
        if not prepared:
            require(not git("status", "--porcelain", "--", path, cwd=root), f"Local edits at {path}")


def prepare(output=None):
    jobs = plan()
    head = git("rev-parse", "HEAD")
    check(ROOT, jobs)
    print(f"Checked {len(jobs)} original and replacement files on {head}")
    if output is None:
        return
    target = Path(os.path.abspath(output))
    require(not target.exists() and target.resolve() == target and not target.is_relative_to(ROOT),
            "Use a new directory outside this checkout, without links")
    require(target.parent.is_dir(), "Output parent directory must exist")
    git("worktree", "add", "--detach", str(target), head)
    check(target, jobs)
    for path, src, spec in jobs:
        dest = target / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        require(blob(src) == spec["candidate"], f"Source changed at {path}")
        with dest.open("xb" if spec["original"] is None else "wb") as f:
            f.write(src.read_bytes())
    check(target, jobs, prepared=True)
    print(f"Prepared verified files in {target}. No tests or recordings started.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="New detached verification worktree, outside the checkout")
    prepare(parser.parse_args().output)

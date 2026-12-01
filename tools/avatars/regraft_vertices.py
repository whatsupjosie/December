"""Lay one GLB's vertex positions and normals over another GLB with the same mesh (modules/avatar_likeness/regraft.py).

Used to keep Josie's Face Study (WalkingGirl_FaceStudy.glb) in step with the Walking girl's animations: rebuild the
original with tools\\avatars\\rerig_model.py, then run, from the repository folder in PowerShell 5:

    python tools\\avatars\\regraft_vertices.py static\\world\\test_avatars\\WalkingGirl.glb `
        recovery\\2026-12-01\\avatars\\previous\\WalkingGirl_FaceStudy_before_animations_2026-11-30.glb `
        static\\world\\test_avatars\\WalkingGirl_FaceStudy.glb

First argument: the file that supplies everything except the vertices (the freshly rebuilt original). Second: the file
that supplies the vertices (the face edit; keep a copy of it, since the result replaces the shipped one). Third: where to
write. Nothing is written when the two are not the same mesh; the reason is printed.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from modules.avatar_likeness import regraft  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("recipient", type=Path, help="GLB that supplies everything but the vertices")
    ap.add_argument("donor", type=Path, help="GLB that supplies the POSITION and NORMAL data")
    ap.add_argument("out", type=Path, help="where to write the result")
    a = ap.parse_args(argv)
    if a.out.resolve() == a.donor.resolve():
        print("refusing to overwrite the donor: keep the face edit somewhere else first", file=sys.stderr)
        return 2
    try:
        result = regraft.graft_vertex_data(a.recipient.read_bytes(), a.donor.read_bytes())
    except regraft.RegraftError as exc:
        print(f"not written: {exc}", file=sys.stderr)
        return 1
    a.out.write_bytes(result)
    print(f"wrote {a.out} ({len(result):,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

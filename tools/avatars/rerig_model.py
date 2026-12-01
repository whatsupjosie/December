"""Put a finished, Mixamo-rigged 3D character on the PubCast skeleton, with our Idle and Walk and the bundled mocap clips.

PowerShell 5, from the repository folder:

    python tools\\avatars\\rerig_model.py path\\to\\model.glb static\\world\\test_avatars\\Name.glb --height-in 68 `
        --title "Model title" --author "Author" --url "https://..." --license "CC-BY-4.0"

The result plays in the world walker and the Studio like any PubCast avatar. Credit for the original goes into the file
(asset.extras.pubcast_rerig) and is printed. See modules/avatar_likeness/rerig.py for the method and its limits.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from modules.avatar_likeness import rerig  # noqa: E402

MOTION = [ROOT / "static" / "world" / "test_avatars" / "Xbot.glb", ROOT / "static" / "world" / "test_avatars" / "MakeHuman_Female.glb"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("source", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--height-in", type=float, default=68.0, help="standing height in inches (default 68, the cast default)")
    ap.add_argument("--name", default="")
    ap.add_argument("--title", default="")
    ap.add_argument("--author", default="")
    ap.add_argument("--url", default="")
    ap.add_argument("--license", default="")
    ap.add_argument("--no-mocap", action="store_true", help="only our Idle and Walk, no retargeted mocap clips")
    a = ap.parse_args(argv)
    credit = {k: v for k, v in (("title", a.title), ("author", a.author), ("url", a.url), ("license", a.license)) if v}
    motion = [] if a.no_mocap else [p.read_bytes() for p in MOTION if p.is_file()]
    try:
        out = rerig.rerig(a.source.read_bytes(), height_m=a.height_in * rerig.INCH_M, name=a.name or a.output.stem,
                          credit=credit, motion_sources=motion)
    except rerig.RerigError as exc:
        print(f"Cannot re-rig {a.source.name}: {exc}", file=sys.stderr)
        return 2
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_bytes(out.glb)
    print(json.dumps({"wrote": str(a.output), "bytes": len(out.glb), "height_m": round(out.height_m, 4),
                      "vertices": out.vertex_count, "triangles": out.triangle_count, "clips": out.clips,
                      "folded_into_parents": len(out.folded), "largest_turn_deg": out.largest_turn_deg, "credit": credit}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

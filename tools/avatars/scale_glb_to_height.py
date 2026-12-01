"""Scale a GLB so it stands at a given height, feet on the floor, without touching its mesh, skin or animations.

Why: the avatar library only accepts files that already stand at their canonical height (no Godzilla). Many downloaded
models are in other units; the Quaternius Husky, for one, measures 3.2 m. This wraps the scene in one new root node
carrying a uniform scale and a lift, so the binary data stays byte-for-byte the original.

PowerShell 5, from the repository folder:

    python tools\\avatars\\scale_glb_to_height.py static\\world\\test_avatars\\Husky.glb static\\world\\test_avatars\\Husky_36in.glb --height-in 36
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from modules import avatar_imports  # noqa: E402


def scale_to_height(glb: bytes, height_m: float, name: str = "PubCastScale") -> bytes:
    measured = avatar_imports.measure_glb(glb)
    factor = height_m / measured["height_m"]
    length, = struct.unpack_from("<I", glb, 12)
    doc = json.loads(glb[20:20 + length].decode("utf-8"))
    rest = glb[20 + length:]
    scene = doc["scenes"][doc.get("scene", 0)]
    doc["nodes"].append({"name": name, "scale": [factor] * 3, "translation": [0.0, -measured["min_y_m"] * factor, 0.0],
                         "children": list(scene["nodes"])})
    scene["nodes"] = [len(doc["nodes"]) - 1]
    body = json.dumps(doc, separators=(",", ":")).encode("utf-8")
    body += b" " * (-len(body) % 4)
    total = 12 + 8 + len(body) + len(rest)
    return struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(body), 0x4E4F534A) + body + rest


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("source", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--height-in", type=float, required=True)
    a = ap.parse_args(argv)
    out = scale_to_height(a.source.read_bytes(), a.height_in * avatar_imports.INCH_M)
    m = avatar_imports.measure_glb(out)
    avatar_imports.check_canonical_height(m, a.height_in)     # raises if the result is not the height asked for
    a.output.write_bytes(out)
    print(json.dumps({"wrote": str(a.output), "height_m": round(m["height_m"], 4), "min_y_m": round(m["min_y_m"], 5),
                      "joints": m["joints"], "animations": m["animations"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

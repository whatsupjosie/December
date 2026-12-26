"""Rotation-only rehearsal of two Thursday authored GLB poses.

Source: whatsupjosie/Thursday- f4c67c11879121cb0f8226fa44c5218d1a629385,
modules/avatar_performance_cues.py, blob c4a307f67531278af365a9948a712591455efc8e.
The camera view is a dedicated rehearsal, not the live performer authority.
Root positions, prop contacts and the other source cues require their own
world/prop integration and are deliberately not advertised by this adapter.
"""
from __future__ import annotations

import math

# The source stores (x,y,z,w) quaternions. Keys below are the current GLB
# consumer's canonical names. The root translations remain in the archive.
_CUES = {
    "bow_formal": (1.8, {
        "spine": (.35, 0, 0, .937), "head": (.20, 0, 0, .98),
        "left_arm": (.08, 0, .08, .99), "right_arm": (.08, 0, -.08, .99),
    }),
    "dance_neon_sway": (4.0, {
        "spine": (.02, 0, .10, .994), "head": (0, -.04, .04, .998),
        "left_arm": (-.12, .08, .18, .974), "right_arm": (-.12, -.08, -.18, .974),
    }),
}
CUE_NAMES = tuple(_CUES)


def _rotation_degrees(quaternion: tuple[float, float, float, float], amount: float) -> list[float]:
    """Scale a unit quaternion's axis angle, then convert to Three.js XYZ Euler degrees."""
    norm = math.hypot(*quaternion)
    x, y, z, w = (v / norm for v in quaternion)
    if w < 0:  # choose the shortest rotation from identity
        x, y, z, w = -x, -y, -z, -w
    vector_norm = math.hypot(x, y, z)
    if vector_norm < 1e-12 or abs(amount) < 1e-12:
        return [0.0, 0.0, 0.0]
    half_angle = math.atan2(vector_norm, w) * amount
    scale = math.sin(half_angle) / vector_norm
    x, y, z, w = x * scale, y * scale, z * scale, math.cos(half_angle)
    # XYZ order used by the current Three.js bone consumer.
    m13 = 2 * (x*z + y*w)
    rx = math.atan2(2 * (x*w-y*z), 1-2*(x*x+y*y))
    ry = math.asin(max(-1.0, min(1.0, m13)))
    rz = math.atan2(2 * (z*w-x*y), 1-2*(y*y+z*z))
    # Existing consumer's documented default limit, not a new authority.
    return [max(-35.0, min(35.0, math.degrees(v))) for v in (rx, ry, rz)]


def cue_preview_motion(avatar_id: str, cue: str, t: float) -> dict:
    if not math.isfinite(t):
        raise ValueError("t must be finite")
    if cue not in _CUES:
        raise ValueError(f"unsupported rotation preview: {cue}")
    duration, rotations = _CUES[cue]
    phase = (t % duration) / duration
    # A repeated rehearsal returns to neutral, even for the source's one-shot
    # bow. Sway alternates its authored rotation with the inverse rotation.
    amount = math.sin(math.pi * phase)**2 if cue == "bow_formal" else math.sin(math.tau * phase)
    return {"source": "thursday_cue_preview", "cue": cue, "avatar_id": avatar_id,
            "kind": "motion", "weight": 1.0,
            "bones": {name: {"rotation": _rotation_degrees(q, amount)} for name, q in rotations.items()}}

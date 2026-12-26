"""Advisory tracking feedback recovered from Saturday's motion-feedback bridge.

The live quaternion performer does not produce the donor's Euler joint-limit
or anatomical compatibility report. Only the donor's dropped-joint and invalid-channel advice is
applicable here; never invent its risk score or trigger a visual repair.
"""
from __future__ import annotations

from collections.abc import Mapping, Iterable
from typing import Any


def tracking_feedback(
    pairs: Mapping[str, tuple[str, str]],
    incoming: Iterable[str],
    applied: Iterable[str],
    dropped: Mapping[str, str],
    invalid: Iterable[str],
) -> dict[str, Any]:
    """Describe actual retargeter decisions before procedural idle blending.

    Coverage counts the configured body segments, not fingers, root rotation,
    face channels, renderer success or anatomical compatibility. A segment with
    neither endpoint supplied is unobserved, not an attempted/dropped segment.
    """
    incoming = set(incoming)
    observed = {name for name, endpoints in pairs.items() if incoming.intersection(endpoints)}
    applied = sorted(set(applied).intersection(pairs))
    dropped_names = sorted(set(dropped).intersection(observed))
    unobserved = sorted(set(pairs) - observed)
    if not observed:
        status, coverage = "no_body_measurement", None
    else:
        status = "complete" if len(applied) == len(pairs) else "partial"
        coverage = len(applied) / len(pairs)
    invalid = sorted(set(invalid))
    # Exact threshold and advice from Saturday's _build_compensation_hints.
    # This is a recommendation only; no poses, overlays, or avatar state change.
    hints = ["use_primary_body_intent_only"] if len(dropped_names) >= 3 else []
    if invalid:
        hints.append("sanitize_or_reacquire_motion_frame")
    return {
        "status": status,
        "coverage": coverage,
        "expected_segment_count": len(pairs),
        "applied_joints": applied,
        "dropped_joints": dropped_names,
        "unobserved_joints": unobserved,
        "invalid_channels": invalid,
        "reasons": {name: dropped[name] for name in dropped_names},
        "compensation_hints": hints,
    }

"""Read-only operational observations for Jeremy; never an authority or a health score.

The host reads existing owners. The intake keeps the first observation with the
work item, so a later restart or changed system cannot rewrite its starting context.
Personal messages, care readings, model prompts and owner payloads are not copied.
"""
from __future__ import annotations

import math
import time
import uuid
from typing import Any, Mapping


SYSTEMS = {
    "runtime", "hub", "renderer", "room_conductor", "system_memory", "intake", "case_library",
    "authority", "audio", "recording", "motion", "performance", "storage",
}
REASONS = {"owner_absent", "owner_initialized", "state_read", "read_failed", "not_probed"}
FACTS = {"watcher_count", "active_session_count", "session_count", "mix_sequence", "profile"}


MOTION_COUNTS = {"recent_frames", "expected_segments", "applied_segments",
                 "dropped_segments", "invalid_channels"}
MOTION_RECEIPTS = {
    "accepted": "The renderer accepted recent avatar motion.",
    "rejected": "The renderer refused recent avatar motion.",
    "awaiting": "No recent avatar motion receipt from the renderer.",
    "disconnected": "The avatar motion channel is disconnected.",
}
MOTION_GUIDANCE = {
    "sanitize_or_reacquire_motion_frame": "Check the motion input or capture the frame again.",
    "use_primary_body_intent_only": "Use the main body movement until tracking returns.",
}


def _truth(value: Any) -> bool | None:
    return value if type(value) is bool else None


def clean_context(value: Mapping[str, Any]) -> dict[str, Any]:
    """Keep only this contract's bounded, operational fields before persistence.

    Absence is unknown. Presence, a registered command, and a successful state
    read never establish that media, a model response or another output worked.
    """
    if not isinstance(value, Mapping):
        raise ValueError("An operating observation must be a mapping.")
    observed = value.get("observed_at")
    try:
        valid_time = (type(observed) in (int, float) and math.isfinite(observed)
                      and 0 <= observed <= time.time() + 5)
    except (TypeError, ValueError, OverflowError):
        valid_time = False
    if not valid_time:
        raise ValueError("A finite observation time is required.")
    snapshot_id = str(value.get("snapshot_id") or "")
    if len(snapshot_id) != 32 or any(c not in "0123456789abcdef" for c in snapshot_id):
        raise ValueError("An observation identity is required.")
    raw_systems = value.get("systems", [])
    if not isinstance(raw_systems, list) or len(raw_systems) > 64:
        raise ValueError("An operating observation needs a bounded list of systems.")
    systems, seen = [], set()
    for row in raw_systems:
        if not isinstance(row, dict) or not isinstance(row.get("system"), str) \
                or row["system"] not in SYSTEMS or row["system"] in seen:
            continue
        seen.add(row["system"])
        reason = row.get("reason")
        if not isinstance(reason, str) or reason not in REASONS:
            reason = "not_probed"
        facts = {}
        raw_facts = row.get("facts")
        for key, item in (raw_facts.items() if isinstance(raw_facts, dict) else []):
            if key == "renderer_receipt" and row["system"] == "motion":
                if isinstance(item, str) and item in MOTION_RECEIPTS:
                    facts[key] = item
                continue
            if key == "tracking_guidance" and row["system"] == "motion":
                if isinstance(item, list):
                    facts[key] = [name for name in MOTION_GUIDANCE if name in item]
                continue
            if key in MOTION_COUNTS and row["system"] == "motion":
                if type(item) is int and 0 <= item <= 2**31 - 1:
                    facts[key] = item
                continue
            if key == "twin_health" and row["system"] == "renderer":
                if item in ("perfect", "excellent", "good", "degraded", "critical", "emergency"):
                    facts[key] = item
                continue
            if key not in FACTS:
                continue
            if key == "profile":
                if item in ("low", "medium", "high", "ultra", "auto"):
                    facts[key] = item
            elif type(item) is int and item >= 0:
                facts[key] = item
        systems.append({
            "system": row["system"],
            "source": "main._jeremy_operating_context:" + row["system"],
            "initialized": _truth(row.get("initialized")),
            "available": False if row.get("initialized") is False else (
                _truth(row.get("available")) if reason in {"state_read", "read_failed"} else None),
            "output_verified": None,  # This state projection never measures an output.
            "reason": reason,
            "facts": facts,
        })
    return {
        "schema": 1, "snapshot_id": snapshot_id, "observed_at": float(observed),
        "scope": "whole_copy_operational", "build_id": None,
        "authorization": "recheck_at_execution", "systems": systems,
    }


def snapshot(systems: list[dict[str, Any]], *, observed_at: float | None = None) -> dict[str, Any]:
    return clean_context({"snapshot_id": uuid.uuid4().hex,
                          "observed_at": time.time() if observed_at is None else observed_at,
                          "systems": systems})


def summary(context: Mapping[str, Any], *, include_tracking_guidance: bool = False) -> str:
    rows = context.get("systems", [])
    initialized = sum(row.get("initialized") is True for row in rows)
    absent = sum(row.get("initialized") is False for row in rows)
    inspected = sum(row.get("reason") == "state_read" for row in rows)
    motion = next((row.get("facts", {}) for row in rows if row.get("system") == "motion"), {})
    detail = ""
    if motion.get("recent_frames") and MOTION_COUNTS <= motion.keys():
        detail = (f" Avatar tracking applied {motion['applied_segments']} of "
                  f"{motion['expected_segments']} segments, with {motion['dropped_segments']} "
                  f"dropped and {motion['invalid_channels']} invalid channels.")
    receipt = MOTION_RECEIPTS.get(motion.get("renderer_receipt"))
    if receipt:
        detail += f" {receipt}"
    if include_tracking_guidance and motion.get("recent_frames"):
        for hint in motion.get("tracking_guidance", []):
            if hint in MOTION_GUIDANCE:
                detail += " " + MOTION_GUIDANCE[hint]
    renderer = next((r for r in rows if r.get("system") == "renderer"), None)
    if renderer:
        health = renderer.get("facts", {}).get("twin_health")
        detail += (" E-Pete renderer monitor: " + (health or renderer["reason"].replace("_", " ")) + ".")
    return (f"System check: {initialized} owners initialized, {absent} unavailable; "
            f"{inspected} state reads. Output performance is not verified by this check." + detail)

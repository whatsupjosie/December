"""Pub Manager recovery contract and safe action scaffold.

The Pub Manager is the top diagnostic helper for PubCast. This module is
intentionally dependency-free so it can power menus, safe console checks, and
future AI explanations without requiring the full runtime to be alive.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from math import isfinite
from time import time
from typing import Any, Dict, Iterable, List, Literal, Mapping

Severity = Literal["ok", "warn", "error"]

SAFE_ACTIONS = {
    "program_audio.stop_all": "Stop all program sounds",
    "animation.stop_all": "Stop all animations",
    "avatar.reset_pose": "Reset avatar pose",
    "mocap.pause": "Pause mocap input",
    "room.reload_assets": "Reload room assets",
    "recording.status": "Check recording status",
    "assets.check_manifest": "Check asset manifest",
    "issue.export": "Export issue report",
    "ai.model_slots": "Check the Alex and Gemma model slot status",
    "ai.switchblade_status": "Preview Switchblade routing and model slot selection",
    "runtime.spine_status": "Check runtime spine availability",
    "voxel.block_kit_status": "Check PubBlock voxel block kit status",
    "voxel.block_kit_preview": "Generate a read-only PubBlock voxel preview",
}

APPROVAL_REQUIRED_ACTIONS = {
    "visual_patch.save_permanent": "Permanently save a visual patch",
    "asset.replace_original": "Replace an original asset",
    "system.install_dependency": "Install a dependency",
    "files.delete": "Delete files",
}

_EXECUTION_STATES = {"accepted", "dispatched", "completed", "failed", "uncertain"}


def interpret_execution_result(
    result: Any,
    *,
    operation_id: str,
    action_id: str,
    state: str | None = None,
    error: str = "",
    not_before: float | None = None,
) -> Dict[str, Any]:
    """Separate a command's reported outcome from an observed postcondition.

    ``completed`` means the executor returned, not that its intended effect was
    observed. Existing owners may attach a ``postcondition`` containing the exact
    operation/action IDs, a boolean ``verified``, ``condition``, ``observer``,
    ``observed_at`` and a nonempty ``evidence`` mapping. This is an owner-to-owner
    contract, not a way for a request or a model to grant itself authority.

    ``goal_verified`` is None until that evidence is supplied; False denotes a
    checked condition that was not met. An explicit downstream failure always
    remains a failure. Diagnostic data inside arbitrary result fields is not
    recursively interpreted as command failure.
    """
    if not operation_id or not action_id:
        raise ValueError("execution outcome requires operation_id and action_id")
    payload = result if isinstance(result, Mapping) else {}
    declared = state if state is not None else payload.get("execution_state", "completed")
    resolved = declared if isinstance(declared, str) and declared in _EXECUTION_STATES else "uncertain"
    outcome_error = str(error or "")[:1000]
    if resolved != declared:
        outcome_error = outcome_error or "executor reported an invalid execution state"

    failure = payload if payload.get("ok") is False else None
    # The engineering adapter wraps StudioControl's result this way. Do not
    # mistake a successful wrapper call for a successful downstream command.
    wrapped = payload.get("result") if payload.get("executor") else None
    if resolved == "completed" and isinstance(wrapped, Mapping) and "execution_state" in wrapped:
        downstream = wrapped["execution_state"]
        resolved = downstream if isinstance(downstream, str) and downstream in _EXECUTION_STATES else "uncertain"
        if resolved != downstream:
            outcome_error = outcome_error or "downstream executor reported an invalid execution state"
    if failure is None and isinstance(wrapped, Mapping) and wrapped.get("ok") is False:
        failure = wrapped
    if result is False or failure is not None:
        resolved = "failed"
        outcome_error = outcome_error or str((failure or {}).get("error") or "executor reported failure")[:1000]
    elif outcome_error and resolved == "completed":
        resolved = "failed"

    postcondition: Dict[str, Any] = {
        "status": "unverified", "verified": None,
        "reason": "No correlated postcondition observation was supplied.",
    }
    observation = payload.get("postcondition")
    if isinstance(observation, Mapping):
        observed_at = observation.get("observed_at")
        evidence = observation.get("evidence")
        valid = (
            observation.get("operation_id") == operation_id
            and observation.get("action_id") == action_id
            and isinstance(observation.get("verified"), bool)
            and isinstance(observation.get("condition"), str)
            and bool(observation["condition"].strip())
            and isinstance(observation.get("observer"), str)
            and bool(observation["observer"].strip())
            and isinstance(observed_at, (int, float)) and not isinstance(observed_at, bool)
            and 0 < observed_at <= time() + 5 and isfinite(observed_at)
            and (not_before is None or observed_at >= not_before)
            and isinstance(evidence, Mapping) and bool(evidence)
        )
        if not valid:
            postcondition["reason"] = "Postcondition evidence is incomplete or does not match this operation."
        elif resolved not in {"completed", "failed"}:
            postcondition["reason"] = "Execution has not reported completion; its postcondition remains unverified."
        elif resolved == "failed" and observation["verified"]:
            postcondition["reason"] = "A success observation cannot override an explicit execution failure."
        else:
            verified = observation["verified"]
            postcondition = {
                "status": "verified" if verified else "not_met", "verified": verified,
                "operation_id": operation_id, "action_id": action_id,
                "condition": observation["condition"].strip()[:1000],
                "observer": observation["observer"].strip()[:160],
                "observed_at": observed_at, "evidence": dict(evidence),
            }
            if not verified:
                resolved = "failed"
                outcome_error = outcome_error or "observed postcondition was not met"

    return {
        "schema_version": "PubManagerExecution.v1",
        "operation_id": operation_id, "action_id": action_id,
        "state": resolved, "ok": resolved == "completed", "result": result,
        "error": outcome_error, "goal_verified": postcondition["verified"],
        "postcondition": postcondition,
        "reconciliation_required": resolved in {"accepted", "dispatched", "uncertain"},
    }


@dataclass
class SystemStatus:
    system: str
    severity: Severity = "ok"
    message: str = "ok"
    data: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {"system": self.system, "severity": self.severity, "message": self.message, "data": self.data}


@dataclass
class PubManagerSnapshot:
    statuses: List[SystemStatus] = field(default_factory=list)
    created_at: float = field(default_factory=time)

    def overall(self) -> Severity:
        severities = {status.severity for status in self.statuses}
        if "error" in severities:
            return "error"
        if "warn" in severities:
            return "warn"
        return "ok"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "created_at": self.created_at,
            "overall": self.overall(),
            "systems": [status.to_dict() for status in self.statuses],
            "safe_actions": safe_actions(),
            "approval_required_actions": approval_required_actions(),
        }


def safe_actions() -> List[Dict[str, str]]:
    return [{"id": key, "label": label, "safety": "safe"} for key, label in sorted(SAFE_ACTIONS.items())]


def approval_required_actions() -> List[Dict[str, str]]:
    return [{"id": key, "label": label, "safety": "approval_required"} for key, label in sorted(APPROVAL_REQUIRED_ACTIONS.items())]


def validate_action(action_id: str) -> Dict[str, Any]:
    if action_id in SAFE_ACTIONS:
        return {"ok": True, "action_id": action_id, "label": SAFE_ACTIONS[action_id], "requires_approval": False}
    if action_id in APPROVAL_REQUIRED_ACTIONS:
        return {"ok": False, "action_id": action_id, "label": APPROVAL_REQUIRED_ACTIONS[action_id], "requires_approval": True}
    return {"ok": False, "action_id": action_id, "error": "unknown_action", "requires_approval": True}


def build_snapshot(raw: Dict[str, Any] | None = None) -> PubManagerSnapshot:
    raw = raw or {}
    statuses = []
    systems = [
        "runtime", "websocket", "assets", "avatar", "motion", "audio", "recording",
        "visual_patch", "conversation_ai", "alex", "jeremy", "evo", "eq", "model_slots",
        "switchblade_router", "background_math", "runtime_spine", "voxel_block_kit", "storage",
    ]
    for system in systems:
        info = raw.get(system, {}) if isinstance(raw.get(system, {}), dict) else {}
        if not info:
            statuses.append(SystemStatus(
                system=system, severity="warn", message="Status has not been observed.",
                data={"observed": False},
            ))
            continue
        severity = info.get("severity") or ("error" if info.get("error") else "warn" if info.get("warning") else "ok")
        if severity not in {"ok", "warn", "error"}:
            severity = "warn"
        message = info.get("message") or info.get("error") or info.get("warning") or "ok"
        statuses.append(SystemStatus(system=system, severity=severity, message=str(message), data=info))
    return PubManagerSnapshot(statuses=statuses)


def suggest_recovery(snapshot: PubManagerSnapshot) -> List[Dict[str, str]]:
    suggestions: List[Dict[str, str]] = []
    # Missing observations should invite inspection, not invent a subsystem
    # fault and recommend changing something the host has not inspected.
    by_system = {status.system: status for status in snapshot.statuses if status.data.get("observed") is not False}
    if by_system.get("audio") and by_system["audio"].severity != "ok":
        suggestions.append({"action_id": "program_audio.stop_all", "reason": "Audio is reporting trouble."})
    if by_system.get("motion") and by_system["motion"].severity != "ok":
        suggestions.append({"action_id": "animation.stop_all", "reason": "Motion or animation is reporting trouble."})
        suggestions.append({"action_id": "avatar.reset_pose", "reason": "Reset pose is a safe first recovery step."})
    if by_system.get("assets") and by_system["assets"].severity != "ok":
        suggestions.append({"action_id": "assets.check_manifest", "reason": "Assets may be missing or failing to load."})
        suggestions.append({"action_id": "room.reload_assets", "reason": "Reload room assets after checking the manifest."})
    if by_system.get("recording") and by_system["recording"].severity != "ok":
        suggestions.append({"action_id": "recording.status", "reason": "Recording needs a status check before further action."})
    if by_system.get("model_slots") and by_system["model_slots"].severity != "ok":
        suggestions.append({"action_id": "ai.model_slots", "reason": "Model slots need attention before live AI conversation use."})
    if by_system.get("switchblade_router") and by_system["switchblade_router"].severity != "ok":
        suggestions.append({"action_id": "ai.switchblade_status", "reason": "Switchblade routing needs a quick status preview."})
    if by_system.get("runtime_spine") and by_system["runtime_spine"].severity != "ok":
        suggestions.append({"action_id": "runtime.spine_status", "reason": "Runtime spine should be checked before layering more systems on top."})
    if by_system.get("voxel_block_kit") and by_system["voxel_block_kit"].severity != "ok":
        suggestions.append({"action_id": "voxel.block_kit_status", "reason": "PubBlock voxel kit needs a status check before builder or set workflows rely on it."})
    if not suggestions:
        suggestions.append({"action_id": "issue.export", "reason": "No obvious fault; export an issue report if the user still sees trouble."})
    return suggestions


def issue_report(snapshot: PubManagerSnapshot, recent_errors: Iterable[str] | None = None) -> Dict[str, Any]:
    return {
        "created_at": time(),
        "overall": snapshot.overall(),
        "systems": [status.to_dict() for status in snapshot.statuses],
        "suggestions": suggest_recovery(snapshot),
        "recent_errors": list(recent_errors or []),
    }


__all__ = [
    "APPROVAL_REQUIRED_ACTIONS", "SAFE_ACTIONS", "PubManagerSnapshot", "SystemStatus",
    "approval_required_actions", "build_snapshot", "issue_report", "safe_actions", "suggest_recovery",
    "validate_action", "interpret_execution_result",
]

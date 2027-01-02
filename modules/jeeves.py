"""Closed-session housekeeping. No free-text commands or equipment authority."""
from dataclasses import dataclass
from inspect import isawaitable
from .cricket_roster import STANDING


@dataclass(frozen=True)
class Retirement:
    case_id: str
    session_id: str
    retired: int


def retire_crickets(case, positions, roster):
    """Jeeves accepts a single typed request and independently checks its target."""
    sid = case["ref"]
    if (case["source"] != "cricket_cleanup" or case["status"] != "open"
            or not case["id"] or not sid or sid == STANDING or not positions.is_closed(sid)):
        raise ValueError("Expected an open case for a confirmed closed session")
    count = roster.retire_session(sid)
    return Retirement(case["id"], sid, count)


async def inspect_maintenance(probes, target, scope):
    """Use the host's diagnostic readers. A failed reader is never evidence of recovery."""
    import logging

    try:
        result = probes[target](scope)
        return await result if isawaitable(result) else result
    except Exception:
        logging.getLogger(__name__).exception("Jeeves diagnostic failed for %s", target)
        return {target: {"state": "unavailable", "evidence": "Diagnostic reader failed"}}


def bridge_observation(twin):
    """Scope these observations to the transport; nothing here establishes video or scene health."""
    if twin is None:
        return {"twin_engine_bridge": {"state": "unavailable", "evidence": "Twin Engine is not mounted"}}
    status = twin.health()
    transport = status.get("bridge_status")
    state = transport if transport in {"connected", "degraded", "emergency", "disconnected",
                                      "connecting", "error"} else "unknown"
    # Even the real bridge status can report a local queue or file fallback without a live peer.
    # Threaded reads of these status values cannot verify end-to-end recovery.
    return {
        "bridge_primary": {
            "state": "unverified" if status.get("bridge_connected") is True else "failing",
            "evidence": f"Twin Engine primary transport: {state}. No current peer acknowledgement.",
        },
        "bridge_fallback": {
            "state": "unverified" if status.get("bridge_operational") is True else "failing",
            "evidence": f"Twin Engine fallback transport: {state}. No current peer acknowledgement.",
        },
    }


async def native_bridge_observation(runtime):
    if runtime is None:
        state, evidence = "unavailable", "Native renderer camera control is not installed"
    else:
        state, evidence = await runtime.probe_control_peer()
    return {"bridge_native": {"state": state, "evidence": evidence}}


def meter_observation(meter):
    channels = {"program_meter": ("program", "Program"), "host_meter": ("host", "Host")}
    observations = {}
    for symptom, (channel, label) in channels.items():
        if meter is None or meter["levels"].get(channel) is None:
            observations[symptom] = {"state": "failing", "evidence": f"No {label} meter sample from this desk"}
        else:
            state = "working" if meter["age_seconds"] <= 2.5 else "failing"
            observations[symptom] = {"state": state, "evidence": f"{label} meter sample from this desk",
                                     "age_seconds": meter["age_seconds"], "sampled": meter["sampled"]}
    return observations


def resource_observation(irm):
    if irm is None:
        return {"host_resources": {"state": "unavailable", "evidence": "IRM is not mounted"}}
    # Use the current IRM sensors. get_health() can return a cached observation and on its first
    # run invokes the actuator, so it is not an appropriate reader for this job.
    return {"host_resources": {"state": "observed", "evidence": "IRM resource sample",
                               "cpu_percent": irm.sensor.cpu_percent(),
                               "memory_percent": irm.sensor.memory_percent()}}

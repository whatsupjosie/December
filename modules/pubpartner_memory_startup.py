"""PubPartner persistent memory at host start and stop, shared by both hosts.

PubPartner runs on its own (``pubpartner_app.py``) and inside PubCast (``main.py``). Both
hosts must treat Alex's memory the same way, so the start and stop steps live here once:

1. ``open_vessel`` opens Alex's vessel (creating it if missing). A vessel that will not open
   stops the host with a plain recovery note rather than being touched.
2. ``start_memory`` runs before the first request: it reads saved private messages that have
   no stepping stones yet (bounded in time; the next start carries on), saves the vessel if
   its state is not already saved (this also catches a crash, which skips the stop-time copy),
   and writes ``pubpartner/memory_status.json`` describing where every memory lives and
   whether it is healthy. None of these can stop the host; each problem is logged and
   reported in the returned status.
3. ``stop_memory`` saves the vessel's last state. It never raises.

See docs/PUBPARTNER_MEMORY_TUNEUP_2026-11-27.md and docs/PUBPARTNER_RECALL_STONES_2026-11-28.md.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict

from .pubpartner_memory_map import build_memory_map, write_status
from .pubpartner_vessel import PubPartnerVesselRuntime
from .pubpartner_vessel_backup import backup_dir_for, backup_vessel_if_changed, explain_unopenable_vessel

logger = logging.getLogger("pubpartner.memory")

STONES_SYNC_BUDGET_S = 5.0


def vessel_path(data_dir: Path | str) -> Path:
    return Path(data_dir) / "pubpartner" / "vessels" / "alex.pubpartner"


def open_vessel(data_dir: Path | str) -> PubPartnerVesselRuntime:
    """Open (or create) Alex's vessel. On failure, log how to recover and re-raise."""
    path = vessel_path(data_dir)
    try:
        return PubPartnerVesselRuntime.open_or_create(path)
    except Exception as exc:
        logger.critical("\n%s", explain_unopenable_vessel(path, backup_dir_for(Path(data_dir)), exc))
        raise


def _sync_stones(spine: Any) -> Dict[str, Any]:
    try:
        result = spine.sync_stones(time_budget_s=STONES_SYNC_BUDGET_S)
    except Exception as exc:  # sync_stones reports its own failures; this is a last guard
        logger.exception("PubPartner stones sync raised: %s", exc)
        return {"status": "failed", "error": f"{type(exc).__name__}: {exc}"[:240]}
    if result.get("status") == "failed":
        logger.error("PubPartner stones could not be rebuilt from saved messages: %s", result.get("error"))
    elif result.get("ingested"):
        logger.info("PubPartner stones: read %s saved message(s) into %s stone(s)%s", result["ingested"],
                    result.get("stones"), "" if result.get("complete") else " (more on the next start)")
    return result


def _publish_status(data_dir: Path, runtime: Dict[str, Any]) -> Dict[str, Any]:
    vessel_backup = runtime.get("vessel_backup_at_start") or {}
    try:
        report = build_memory_map(data_dir, runtime=runtime, verify=("vessel",))
        path = write_status(data_dir, report)
        if report["ok"]:
            logger.info("PubPartner memory: all stores readable, vessel verified. Map: %s", path)
        else:
            logger.error("PubPartner memory: %d problem(s). Map: %s", len(report["warnings"]), path)
            for warning in report["warnings"]:
                logger.error("PubPartner memory problem: %s", warning)
        if not vessel_backup.get("ok"):
            logger.error("PubPartner vessel backup at startup failed: %s", vessel_backup.get("error"))
        return report
    except Exception as exc:
        logger.exception("PubPartner memory map could not be built: %s", exc)
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}


def start_memory(spine: Any, vessel: PubPartnerVesselRuntime, data_dir: Path | str, *,
                 jeremy_open: bool, host: str) -> Dict[str, Any]:
    """Run the start-up memory steps. Returns ``{"runtime": ..., "status": ...}``; never raises.

    ``runtime`` is what ``GET /api/pubpartner/memory`` reports as live state, so a host stores
    it on ``app.state.memory_runtime``; ``status`` goes on ``app.state.memory_status``.
    """
    data_dir = Path(data_dir)
    runtime: Dict[str, Any] = {"host": host, "jeremy_open": bool(jeremy_open), "vessel_mounted": True,
                               "eq_observation": getattr(spine, "eq_observation_status", "unknown")}
    runtime["stones_sync"] = _sync_stones(spine)
    runtime["vessel_backup_at_start"] = backup_vessel_if_changed(vessel.store, backup_dir_for(data_dir),
                                                                 reason="startup")
    return {"runtime": runtime, "status": _publish_status(data_dir, runtime)}


def stop_memory(vessel: Any, data_dir: Path | str) -> Dict[str, Any]:
    """Save the vessel's last state before the host closes anything. Never raises."""
    if vessel is None:
        return {"ok": False, "error": "no vessel mounted"}
    try:
        return backup_vessel_if_changed(vessel.store, backup_dir_for(Path(data_dir)), reason="shutdown")
    except Exception as exc:
        logger.exception("PubPartner vessel backup at shutdown failed: %s", exc)
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"[:240]}

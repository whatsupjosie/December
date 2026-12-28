"""The writing partners' engine: Alex and Jeremy, PubPartner's spine and the guest-avatar keys.

One code for every host that is not the full PubCast studio. PubPartner's own host
(pubpartner_app.py) and 2i on its own (2i/standalone_host.py) both start it here, on their data
folder, so Alex, Jeremy and the keys behave the same in each; main.py builds the same pieces in
its own startup steps for PubCast.

What it starts, in this order (moved here unchanged from pubpartner_app.py, except the first):
  - Alex's EQ engine (PEQ), as main.py starts it for PubCast.
  - Governance and Pub Manager's authority store, with the minimal executor below.
  - The Alex and Jeremy bridge (modules/alex_jeremy_bridge.py): Alex reads the intention behind and
    between the words; Jeremy keeps logic, protocol and workflow and whispers to the model.
  - Jeremy's memory (modules/jeremy_cricket.py), when it opens.
  - Alex's vessel and PubPartner's spine (modules/pubpartner_routes.py), with the user's AI choice,
    and the memory self-check (modules/pubpartner_memory_startup.py).
  - The encrypted key store for guest avatars and the writing partners (modules/byok_manager.py,
    <data>/byok), the same folder PubCast's main.py uses, so a key added in one is there in the other.

Alex's memories of a person stay with that person: the spine recalls them only for that signed-in
speaker and only on a private turn (modules/pubpartner_core.py), whichever host runs it.
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any, AsyncIterator, Dict

from modules import dressing_room_security as dr_security
from modules import pubpartner_routes
from modules.alex_jeremy_bridge import AlexJeremyBridge
from modules.governance import GovernanceEngine
from modules.pub_manager_authority import PubManagerAuthorityStore
from modules.pubpartner_backup import create_friend_backup
from modules.pubpartner_memory_startup import open_vessel, start_memory, stop_memory

try:
    from modules.byok_manager import BYOKManager
except (ImportError, RuntimeError):  # pragma: no cover - optional partial build or no cryptography
    BYOKManager = None  # type: ignore

try:
    from modules.jeremy_cricket import CricketKeeper
except ImportError:  # pragma: no cover - optional partial build
    CricketKeeper = None  # type: ignore

logger = logging.getLogger("pubpartner.engine")


def minimal_executor(app: Any, data_dir: Path, executor: str):
    """Pub Manager's executor for a host without the studio: only actions it can prove it performed."""

    async def execute_engineering_action(row: Dict[str, Any]) -> Dict[str, Any]:
        action = str(row.get("action") or "")
        if action == "emergency_save":
            user_id = str(row.get("target_user_id") or row.get("packet_user_id") or "anon")
            result = create_friend_backup(data_dir, user_id=user_id, friend_id="alex")
            return {"executor": executor, "action": action, "backup": result}
        if action == "reduce_performance":
            # The minimal app already omits all heavy studio systems. Recording
            # that state is honest; pretending to throttle absent hardware is not.
            app.state.performance_mode = "minimal"
            return {
                "executor": executor,
                "action": action,
                "changed": False,
                "state": "already_minimal",
                "studio_systems_started": False,
            }
        if action == "stop_recording":
            return {
                "executor": executor,
                "action": action,
                "changed": False,
                "recording_active": False,
                "studio_systems_started": False,
            }
        if action == "select_recovery_path":
            selected = str((row.get("metadata") or {}).get("recovery_path") or "").strip()
            if not selected:
                raise RuntimeError("no explicit recovery_path supplied")
            return {"executor": executor, "action": action, "selected": selected}
        raise RuntimeError(f"no minimal-runtime executor for {action}")

    return execute_engineering_action


@asynccontextmanager
async def writing_partner_engine(app: Any, data_dir: Path, *, host: str,
                                 scoped_memory: bool = False) -> AsyncIterator[SimpleNamespace]:
    """Start the engine for one host process and close it when the host stops.

    ``host`` names the host in Pub Manager's receipts and the memory self-check
    ("pubpartner_only" for pubpartner_app.py, "2i_only" for 2i on its own). The caller has
    already initialised the user database and holds the data folder.

    ``scoped_memory=True`` keeps Jeremy's memories apart per account, manuscript and room, as PubCast's
    host (main.py) does. Every host passes it: 2i on its own, and since December 12, 2026 PubPartner on
    its own (pubpartner_app.py), which kept one shared store per friend before and so let one account's
    words reach another account's replies. False (one store per friend for every account) is kept only
    for older callers and tests that build a single-account engine.
    """
    # Alex's EQ engine (PEQ and its population baseline, modules/peq and modules/cre_eq), started the
    # way main.py starts it for PubCast, so Alex reads people with the same EQ knowledge in every
    # host. PUBCAST_PEQ=off turns it off here as it does there. PubCast's chat watcher
    # (modules/peq_observer.py) stays PubCast's: it watches the studio's rooms and characters.
    from modules import peq_integration
    if peq_integration.enabled():
        if peq_integration.start_for_host(Path(__file__).resolve().parent):
            logger.info("PEQ on for %s: Alex reads with the same EQ engine as PubCast", host)
        else:
            logger.warning("PEQ started DEGRADED for %s (engine not importable); every signal reads AMBIENT", host)

    governance = GovernanceEngine(data_dir)
    pub_manager = PubManagerAuthorityStore(
        data_dir,
        blackbox_logger=dr_security.log_black_box_event,
        executor=minimal_executor(app, data_dir, host),
    )
    alex_bridge = AlexJeremyBridge(
        data_dir,
        authority_reviewer=pub_manager.reviewer,
        blackbox_logger=dr_security.log_black_box_event,
    )

    cricket: Any = None
    if CricketKeeper is not None:
        try:
            cricket = CricketKeeper(data_dir=data_dir / "jeremy")
            await cricket.init()
        except Exception as exc:  # continuity aid; control plane still remains
            logger.warning("Jeremy memory unavailable; continuing without it: %s", exc)
            cricket = None

    vessel = open_vessel(data_dir)
    spine = pubpartner_routes.configure_pubpartner_spine(
        data_dir=data_dir,
        alex_bridge=alex_bridge,
        cricket_keeper=cricket,
        vessel_runtime=vessel,
        scoped_memory=scoped_memory,
        ai_choice=True,
    )
    # Use the same revision history as the studio, including withdrawals.
    from .system_memory import SystemMemory
    from .jeremy_protocols import seed_protocols
    protocols = SystemMemory(data_dir=data_dir / "system")
    try:
        await protocols.init()
        await seed_protocols(protocols)
    except Exception:
        logger.exception("Resident rule checks may be unavailable")
    finally:
        await protocols.close()
    # Memory self-check before the first request (stones, vessel copy, memory map); shared with main.py.
    started = start_memory(spine, vessel, data_dir, jeremy_open=cricket is not None, host=host)

    byok = None
    if BYOKManager is not None:
        try:
            byok = BYOKManager(data_dir / "byok")
            pubpartner_routes.configure_pubpartner_byok(byok)
        except Exception as exc:
            logger.warning("BYOK unavailable; local/offline friend loop remains usable: %s", exc)
            byok = None

    engine = SimpleNamespace(
        governance=governance, pub_manager=pub_manager, alex_bridge=alex_bridge, cricket=cricket,
        vessel=vessel, spine=spine, memory=started, byok=byok,
    )
    try:
        yield engine
    finally:
        # Save the vessel's last state before anything is closed. Never raises.
        stop_memory(vessel, data_dir)
        if getattr(spine, "docking_node", None) is not None:
            spine.docking_node.close()
        alex_bridge.shutdown()
        if cricket is not None:
            try:
                await cricket.close_all()
            except AttributeError:
                try:
                    await cricket.close()
                except Exception:
                    logger.exception("Failed to close Jeremy memory")
            except Exception:
                logger.exception("Failed to close Jeremy memory")

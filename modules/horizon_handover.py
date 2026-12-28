"""Owner-authorized handover on the trusted, locally mounted Horizon transport."""
import json
import os
from pathlib import Path
import sqlite3
import threading

from .data_folder_lock import acquire, held_here

device_lock = threading.RLock()


def location():
    raw = os.getenv("PUBPARTNER_HORIZON_DIR")
    if not raw or not all((Path(raw) / name).is_file() for name in ("identity.json", "owner.json", "sync.db")):
        raise FileNotFoundError("Horizon unavailable")
    return Path(raw)


def available_id():
    try:
        value = json.loads((location() / "identity.json").read_text())["node_id"]
        return value if isinstance(value, str) else ""
    except (OSError, ValueError, TypeError, KeyError):
        return ""


def pinned(node):
    with node.store.lock:
        row = node.store.db.execute("SELECT value FROM meta WHERE key='auto_horizon'").fetchone()
        return row[0] if row else ""


def authorize(node, peer_id):
    with device_lock:
        if peer_id:
            # Validate identity and complete the first exchange before enabling retries.
            receipt = exchange(node, peer_id)
            if receipt["status"] != "synced":
                raise RuntimeError("Review device recovery or conflicts first")
        with node.store.transaction():
            node.store.db.execute("INSERT OR REPLACE INTO meta VALUES('auto_horizon',?)", (peer_id,))
        return {"automatic": peer_id}


def exchange(node, expected=""):
    from pubpartner.pubpartner_federation.docking import DockingNode
    with device_lock:
        folder = location()
        if held_here(folder):
            raise RuntimeError("Horizon in use")
        with acquire(folder, program="PubPartner Base handover") as guard:
            if not guard.enabled:
                raise RuntimeError("Horizon requires exclusive access")
            peer = DockingNode(folder, owner_id=node.owner_id, role="portable", node_id=expected or None)
            try:
                return node.dock(peer)
            finally:
                peer.close()


def automatic(spine, node, user):
    """No retry queue of private text. Existing unsent revisions survive disconnect."""
    with device_lock:
        if spine.docking_node is not node or node.owner_id != user:
            return None
        try:
            peer = pinned(node)
            if not peer:
                return None
            receipt = exchange(node, peer)
            return {k: receipt[k] for k in ("status", "sent", "received", "restored")}
        except FileNotFoundError:
            return {"status": "offline"}
        except (ValueError, KeyError, TypeError, RuntimeError, OSError, sqlite3.Error):
            return {"status": "blocked"}

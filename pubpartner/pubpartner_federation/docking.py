"""Owner-scoped Base/Horizon docking on the existing sync engine.

Cartridges, running hosts and docking replicas are distinct layers. This module
does not make a second persona or silently promote experiences into facts.
Hosts supply paired nodes; remote authentication/discovery remains transport work.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import time

from .engine import SyncEngine
from .identity import load_or_create_identity
from .inventory import ReplicaStore, KINDS, fingerprint
from .protocol import canonical_json


class DockingNode:
    def __init__(self, root, *, owner_id: str, role: str, node_id=None):
        if role not in {"portable", "resident"} or not isinstance(owner_id, str) or not owner_id.strip():
            raise ValueError("docking requires an owner and portable/resident role")
        root = Path(root)
        root.mkdir(parents=True, exist_ok=True)
        owner_path = root / "owner.json"
        if owner_path.exists() and json.loads(owner_path.read_text())["owner_id"] != owner_id:
            raise ValueError("docking storage belongs to another owner")
        if (root / "sync.db").exists() and (not owner_path.exists() or not (root / "identity.json").exists()):
            raise ValueError("Restore the original owner and device records before opening this replica")
        self.identity = load_or_create_identity(root / "identity.json", role, node_id)
        if node_id and self.identity.node_id != node_id:
            raise ValueError("Device ID differs from the saved installation")
        if not owner_path.exists():
            owner_path.write_text(json.dumps({"owner_id": owner_id}))
        self.owner_id = owner_id
        self.store = ReplicaStore(root / "sync.db")
        try:
            with self.store.transaction():
                for key, value in (("bound_owner", owner_id), ("bound_node", self.identity.node_id),
                                   ("bound_role", role)):
                    self.store.db.execute("INSERT OR IGNORE INTO meta VALUES(?,?)", (key, value))
                    if self.store.db.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()[0] != value:
                        raise ValueError("Inconsistent replica ownership or identity")
            self.engine = SyncEngine(self.identity.node_id, self.store)
        except Exception:
            self.store.close()
            raise
        self._cartridge = None
        self._cartridge_friend = None

    def attach_cartridge(self, cartridge, friend_id):
        import yaml
        appearance = cartridge.path / "appearance.yaml"
        if appearance.exists():
            author = (yaml.safe_load(appearance.read_text(encoding="utf-8")) or {}).get("created_by")
            if author and author != self.owner_id:
                raise ValueError("Cartridge belongs to another owner")
        cartridge.memory.bind_device(self.owner_id, self.device(), friend_id)
        self._cartridge, self._cartridge_friend = cartridge, friend_id

    def device(self):
        with self.store.lock:
            row = self.store.db.execute("SELECT value FROM meta WHERE key='device_label'").fetchone()
            return {"node": self.identity.node_id, "label": row[0] if row else self.identity.node_id,
                    "app": "PubPartner Horizon" if self.identity.role == "portable" else "PubPartner Base"}

    def rename(self, label):
        if not isinstance(label, str) or not label.strip() or len(label) > 100 or not label.isprintable():
            raise ValueError("Choose a printable device name of 1 to 100 characters")
        with self.store.transaction():
            self.store.db.execute("INSERT OR REPLACE INTO meta VALUES('device_label',?)", (label.strip(),))
        return self.device()

    def inventory(self):
        return self.store.report(self)

    def forget(self, kind, identity):
        with self.store.lock:
            old = self.store.get(kind, identity)
            if kind not in KINDS or not old or old.deleted or old.fields.get("owner_id") != self.owner_id:
                raise ValueError("No active memory for this owner")
            self.engine.delete(kind, identity)

    def _put(self, kind, identity, fields, *, source=None):
        with self.store.lock:
            previous = self.store.get(kind, identity)
            head = self.store.head(kind, identity)
            if head and (not previous or fingerprint(previous) != head["digest"]):
                raise ValueError("Repair the missing or damaged memory before editing")
            if previous and previous.deleted:
                raise ValueError("Deleted memory cannot be replayed")
            old = previous.fields if previous else {}
            fields = {**fields, "owner_id": self.owner_id}
            if previous and all(old.get(k) == v for k, v in fields.items()):
                return identity
            device = self.device()
            origin = (json.loads(head["origin"]) if head else
                      {**device, "created": time.time(), **(source or {}), "friend": fields["friend_id"],
                       "source_ref": fields["source_ref"], "privacy": "owner_private"})
            fields.update(origin=origin, modified=time.time(), editor=device["node"])
            self.engine.upsert(kind, identity, fields)
            return identity

    def record_experience(self, *, user_text, reply_text, session_id, friend_id, source_ref, review=None):
        if not all(isinstance(value, str) and value.strip() for value in (session_id, friend_id, source_ref)):
            raise ValueError("experiences require session, companion and provenance")
        material = "\0".join([self.owner_id, self.identity.node_id, friend_id, session_id, source_ref])
        identity = hashlib.sha256(material.encode()).hexdigest()
        return self._put("experience", identity, dict(user_text=user_text, reply_text=reply_text,
            session_id=session_id, friend_id=friend_id, source_ref=source_ref,
            origin_node=self.identity.node_id, review=review, status="experienced"))

    def record_knowledge(self, identity, *, text, friend_id, source_ref, confirmed=False):
        if not text.strip() or not source_ref.strip() or not friend_id.strip() or not identity.strip():
            raise ValueError("knowledge requires text and provenance")
        identity = hashlib.sha256("\0".join([self.owner_id, friend_id, identity]).encode()).hexdigest()
        return self._put("knowledge", identity, dict(text=text, friend_id=friend_id,
            source_ref=source_ref, status="confirmed" if confirmed else "candidate"))

    def stage_cartridge(self):
        if self._cartridge is None:
            return
        for memory in self._cartridge.memory.all():
            identity = hashlib.sha256((self.identity.node_id + "\0" + self._cartridge_friend + "\0" + str(memory.id)).encode()).hexdigest()
            legacy_id = identity if self.store.head("memory", identity) else None
            identity, source = self._cartridge.memory.source(memory, legacy_id)
            previous = self.store.get("memory", identity)
            if previous and previous.deleted:
                continue
            self._put("memory", identity, dict(text=memory.text, friend_id=self._cartridge_friend,
                source_ref=f"cartridge:{memory.id}", memory_type=memory.memory_type,
                importance=memory.importance, status="cartridge_memory"), source=source)

    def health(self):
        with self.store.lock:
            checks = [row[0] for row in self.store.db.execute("PRAGMA quick_check")]
            conflicts = self.store.db.execute("SELECT COUNT(*) FROM conflicts").fetchone()[0]
        return {"status": "healthy" if checks == ["ok"] else "unhealthy",
                "checks": checks, "owner_id": self.owner_id,
                "role": self.identity.role, "node_id": self.identity.node_id,
                "protocol": self.engine.PROTOCOL, "conflicts": conflicts}

    def dock(self, peer):
        first, second = sorted((self, peer), key=id)
        with first.store.lock, second.store.lock:
            return self._dock(peer)

    def _dock(self, peer):
        before = [self.health(), peer.health()]
        if any(x["status"] != "healthy" for x in before):
            raise RuntimeError("docking health check failed")
        if self.owner_id != peer.owner_id:
            raise ValueError("cannot dock companions belonging to different owners")
        if self.identity.node_id == peer.identity.node_id:
            raise ValueError("docking nodes must have distinct identities")
        if {self.identity.role, peer.identity.role} != {"portable", "resident"}:
            raise ValueError("dock requires one Horizon portable and one Base resident")
        if self.engine.PROTOCOL != peer.engine.PROTOCOL:
            raise ValueError("docking protocol mismatch")
        for node in (self, peer):
            node.engine.clock = node.store.load_clock()
        missing_here, missing_there = self.store.check(), peer.store.check()
        restored = self.store.repair(missing_here, peer.store) + peer.store.repair(missing_there, self.store)
        if restored != len(missing_here) + len(missing_there):
            return {"status": "recovery_pending", "restored": restored,
                    "missing": len(missing_here) + len(missing_there) - restored, "sent": 0, "received": 0}
        self.stage_cartridge()
        peer.stage_cartridge()
        outward = self.engine.envelope(peer.engine.clock)
        inward = peer.engine.envelope(self.engine.clock)
        # A healthy SQLite file may still contain a damaged revision log.
        # Verify both directions before applying either batch.
        for envelope in (outward, inward):
            for change in envelope.changes:
                material = change.to_dict()
                material.pop("change_id")
                material.pop("node_id")
                digest = hashlib.sha256(canonical_json(material).encode()).hexdigest()
                if change.change_id != digest or change.entity_type not in KINDS:
                    raise ValueError("Invalid memory revision")
                if not change.deleted and change.fields.get("owner_id") != self.owner_id:
                    raise ValueError("Memory owner mismatch")
        received_peer = peer.engine.receive(outward)
        received_self = self.engine.receive(inward)
        if self.store.check() or peer.store.check():
            raise RuntimeError("Incomplete memory exchange")
        # Deletion wins a concurrent edit for recall. The conflicting edit stays
        # in history for explicit review and never revives on an older phone.
        for node, other in ((self, peer), (peer, self)):
            for row in node.store.db.execute("SELECT kind,id FROM replicas WHERE deleted=1"):
                key = tuple(row)
                remote = other.store.get(*key)
                if remote and not remote.deleted:
                    deletion = other.engine.delete(*key)
                    node.engine.apply(deletion)
        after = [self.health(), peer.health()]
        if all(x["status"] == "healthy" for x in after):
            self.store.observe(peer)
            peer.store.observe(self)
        if any(x["status"] != "healthy" for x in after):
            status = "health_failed_after_sync"
        elif any(x["conflicts"] for x in after):
            status = "synced_with_conflicts"
        else:
            status = "synced"
        return {"status": status, "restored": restored,
                "sent": sum(r.applied for r in received_peer),
                "received": sum(r.applied for r in received_self),
                "before": before, "after": after}

    def recall(self, *, owner_id, friend_id, query, limit=6, max_scan=1024):
        limit = max(0, min(20, int(limit)))
        if owner_id != self.owner_id:
            return {"items": [], "complete": True}
        terms = set(re.findall(r"\w+", query.casefold()))
        selected, scanned = [], 0
        with self.store.lock:
            rows = self.store.db.execute("SELECT entity_type,entity_id,payload FROM entities WHERE deleted=0 AND entity_type IN ('memory','knowledge','experience')")
            for row in rows:
                scanned += 1
                if scanned > max_scan:
                    break
                fields = json.loads(row["payload"])
                head = self.store.head(row["entity_type"], row["entity_id"])
                if not head or fingerprint(self.store.get(row["entity_type"], row["entity_id"])) != head["digest"]:
                    continue
                if fields.get("owner_id") != owner_id or fields.get("friend_id") != friend_id or fields.get("status") == "candidate":
                    continue
                text = fields.get("text") or ("User: " + str(fields.get("user_text", "")) + "\nCompanion: " + str(fields.get("reply_text", "")))
                score = len(terms & set(re.findall(r"\w+", text.casefold())))
                if score:
                    selected.append({"id": row["entity_id"], "kind": row["entity_type"],
                                     "text": text, "source_ref": fields.get("source_ref"), "score": score,
                                     "origin": json.loads(head["origin"])})
        selected.sort(key=lambda x: (-x["score"], x["id"]))
        return {"items": selected[:limit],
                "complete": scanned <= max_scan and len(selected) <= limit}

    def close(self):
        self.store.close()

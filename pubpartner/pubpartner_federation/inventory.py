"""Durable evidence for owner-paired memory replicas. No message text in receipts."""
import hashlib
import json
import time

from .protocol import Entity, VectorClock, canonical_json
from .store import SyncStore

KINDS = ("experience", "knowledge", "memory")


def fingerprint(entity):
    return hashlib.sha256(canonical_json(entity.to_dict()).encode()).hexdigest()


class ReplicaStore(SyncStore):
    def _init(self):
        super()._init()
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS replicas(
                kind TEXT, id TEXT, digest TEXT NOT NULL, version TEXT NOT NULL,
                deleted INTEGER NOT NULL, origin TEXT NOT NULL, PRIMARY KEY(kind,id));
            CREATE TABLE IF NOT EXISTS sightings(
                kind TEXT, id TEXT, node TEXT, digest TEXT, version TEXT,
                deleted INTEGER, observed REAL, PRIMARY KEY(kind,id,node));
            CREATE TABLE IF NOT EXISTS devices(
                node TEXT PRIMARY KEY, label TEXT, app TEXT);
            CREATE INDEX IF NOT EXISTS revision_history ON changes(entity_type,entity_id);
        """)
        with self.transaction():
            if not self.db.execute("SELECT 1 FROM meta WHERE key='inventory_v1'").fetchone():
                # Legacy databases have no earlier integrity evidence. Preserve unknowns.
                for entity in self.all_entities():
                    self._index(entity)
                self.db.execute("INSERT INTO meta VALUES('inventory_v1','1')")

    def _index(self, entity):
        key = entity.entity_type, entity.entity_id
        if key[0] not in KINDS:
            return
        origin = entity.fields.get("origin")
        if not origin:
            old = self.head(*key)
            origin = json.loads(old["origin"]) if old else self.legacy_origin(*key)
        self.db.execute("INSERT OR REPLACE INTO replicas VALUES(?,?,?,?,?,?)",
                        (*key, fingerprint(entity), canonical_json(entity.version.to_dict()),
                         int(entity.deleted), canonical_json(origin)))

    def legacy_origin(self, kind, identity):
        row = self.db.execute("""SELECT node_id,fields FROM changes
            WHERE entity_type=? AND entity_id=? ORDER BY rowid LIMIT 1""", (kind, identity)).fetchone()
        if not row:
            return {}
        fields = json.loads(row["fields"])
        return fields.get("origin") or {"node": fields.get("origin_node") or row["node_id"],
                                         "source_ref": fields.get("source_ref"), "app": "unknown"}

    def head(self, kind, identity):
        return self.db.execute("SELECT * FROM replicas WHERE kind=? AND id=?", (kind, identity)).fetchone()

    def put(self, e, changed_fields=None):
        with self.transaction():
            super().put(e, changed_fields)
            self._index(e)

    def check(self):
        """Detect absence independently of the sync cursor. Never bless changed bytes."""
        if self.db.execute("""SELECT 1 FROM entities e LEFT JOIN replicas r
                ON e.entity_type=r.kind AND e.entity_id=r.id WHERE r.id IS NULL LIMIT 1""").fetchone():
            raise ValueError("Untracked memory in replica")
        missing = []
        for row in self.db.execute("SELECT * FROM replicas"):
            e = self.get(row["kind"], row["id"])
            if e is None:
                missing.append(row)
            elif row["digest"] != fingerprint(e):
                raise ValueError("Memory integrity mismatch. Preserve both databases for review.")
        return missing

    def repair(self, missing, peer):
        restored = 0
        with self.transaction():
            for row in missing:
                key = row["kind"], row["id"]
                if row["deleted"]:
                    candidate = Entity(*key, {}, VectorClock.from_dict(json.loads(row["version"])), True)
                else:
                    candidate = peer.get(*key)
                if candidate and fingerprint(candidate) == row["digest"]:
                    # Restore only the missing projection. Its original field clocks,
                    # applied-change IDs and revision log remain authoritative.
                    self.put(candidate)
                    restored += 1
        return restored

    def observe(self, peer):
        with self.transaction():
            device = peer.device()
            self.db.execute("INSERT OR REPLACE INTO devices VALUES(?,?,?)",
                            (device["node"], device["label"], device["app"]))
            self.db.execute("DELETE FROM sightings WHERE node=?", (device["node"],))
            now = time.time()
            self.db.executemany("INSERT INTO sightings VALUES(?,?,?,?,?,?,?)", (
                (r["kind"], r["id"], device["node"], r["digest"], r["version"], r["deleted"], now)
                for r in peer.store.db.execute("SELECT * FROM replicas")))

    def report(self, node):
        with self.lock:
            records = []
            conflicts = {(r["entity_type"], r["entity_id"]) for r in self.conflicts()}
            for row in self.db.execute("SELECT * FROM replicas ORDER BY kind,id"):
                key = row["kind"], row["id"]
                entity = self.get(*key)
                state = ("missing" if not entity else "damaged" if fingerprint(entity) != row["digest"]
                         else "deleted" if entity.deleted else "present")
                copies = []
                for copy in self.db.execute("SELECT * FROM sightings WHERE kind=? AND id=?", key):
                    copies.append({"node": copy["node"], "last_verified": copy["observed"],
                                   "same_revision": copy["digest"] == row["digest"],
                                   "deleted": bool(copy["deleted"]), "version": json.loads(copy["version"])})
                history = [{"node": c["node_id"], "change": c["change_id"], "deleted": bool(c["deleted"]),
                            "version": json.loads(c["version"]), "modified": json.loads(c["fields"]).get("modified")}
                           for c in self.db.execute(
                    "SELECT * FROM changes WHERE entity_type=? AND entity_id=? ORDER BY rowid", key)]
                records.append({"kind": key[0], "id": key[1], "origin": json.loads(row["origin"]),
                                "digest": row["digest"], "version": json.loads(row["version"]),
                                "local": state, "history": history, "copies": copies,
                                "sync": "conflict" if key in conflicts else
                                "confirmed" if state in ("present","deleted") and any(
                                    c["same_revision"] for c in copies) else "pending"})
            return {"device": node.device(), "devices": [dict(r) for r in self.db.execute("SELECT * FROM devices")],
                    "records": records}

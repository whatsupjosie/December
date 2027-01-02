"""Read-only Jeeves investigation and Jeremy Cricket's operational incident log."""
from __future__ import annotations

import asyncio
import json
import logging
import re
import secrets
import time
from typing import NamedTuple

from .cricket_line import CRITICAL, IMPORTANT, URGENCIES
from .jeremy_evidence import encode
from .jeremy_queue import MAINTENANCE_REPORT_SOURCE
from .jeeves import inspect_maintenance

logger = logging.getLogger(__name__)


class Symptom(NamedTuple):
    title: str
    dependency: str
    priority: str


SYMPTOMS = {
    "bridge_primary": Symptom("Legacy Twin Engine primary bridge is down", "twin_engine_bridge", CRITICAL),
    "bridge_fallback": Symptom("Legacy Twin Engine has no working bridge transport", "twin_engine_bridge", CRITICAL),
    "bridge_native": Symptom("Native renderer camera-control bridge is down", "native_renderer_bridge", CRITICAL),
    "program_meter": Symptom("Program audio meter is missing or stale", "program_audio", IMPORTANT),
    "host_meter": Symptom("Host audio meter is missing or stale", "program_audio", IMPORTANT),
}
AUDIO_DESK_REF = re.compile(r"[a-f0-9]{24}")
TARGETS = {
    "twin_engine_bridge": "Legacy Twin Engine bridge",
    "native_renderer_bridge": "Native renderer camera-control bridge",
    "program_audio": "Program and Host audio meters",
    "host_resources": "Host CPU and memory",
}


class IncidentChanged(ValueError):
    pass


class Maintenance:
    """Operational records in Jeremy's existing system store. No private words or identities from reports."""

    def __init__(self, cases, probes, *, escalate=None, clock=time.time):
        self.cases = cases
        self.probes = probes
        self.escalate = escalate
        self.clock = clock
        with cases._db() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS maintenance_incidents (
                    id TEXT PRIMARY KEY, dependency TEXT NOT NULL, scope TEXT NOT NULL, target TEXT NOT NULL,
                    priority TEXT NOT NULL, revision INTEGER NOT NULL, opened REAL NOT NULL, closed REAL);
                CREATE UNIQUE INDEX IF NOT EXISTS maintenance_open ON maintenance_incidents(dependency,scope)
                    WHERE closed IS NULL;
                CREATE TABLE IF NOT EXISTS maintenance_flags (
                    report_id TEXT PRIMARY KEY, incident_id TEXT NOT NULL REFERENCES maintenance_incidents(id),
                    symptom TEXT NOT NULL, reported REAL NOT NULL);
                CREATE INDEX IF NOT EXISTS maintenance_flags_incident ON maintenance_flags(incident_id);
                CREATE TABLE IF NOT EXISTS maintenance_checkpoints (
                    id INTEGER PRIMARY KEY, incident_id TEXT NOT NULL REFERENCES maintenance_incidents(id),
                    revision INTEGER NOT NULL, at REAL NOT NULL, action TEXT NOT NULL, actor TEXT NOT NULL,
                    observation TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS maintenance_checkpoint_incident ON maintenance_checkpoints(incident_id,id);
            """)

    @staticmethod
    def _row(db, incident_id):
        row = db.execute("SELECT * FROM maintenance_incidents WHERE id=?", (incident_id,)).fetchone()
        if row is None:
            raise KeyError(incident_id)
        return row

    @staticmethod
    def _symptoms(db, incident_id):
        return tuple(row["symptom"] for row in db.execute(
            "SELECT DISTINCT symptom FROM maintenance_flags WHERE incident_id=? ORDER BY symptom", (incident_id,)))

    @classmethod
    def _view(cls, db, row):
        incident = dict(row)
        incident_id = row["id"]
        incident["symptoms"] = list(cls._symptoms(db, incident_id))
        incident["reports"] = [dict(report) for report in db.execute(
            "SELECT report_id,symptom,reported FROM maintenance_flags WHERE incident_id=? ORDER BY reported,report_id",
            (incident_id,))]
        incident["escalation"] = next((checkpoint["action"] for checkpoint in db.execute(
            "SELECT action FROM maintenance_checkpoints WHERE incident_id=? AND action IN ('escalate','escalated','escalation_superseded') "
            "ORDER BY id DESC LIMIT 1", (incident_id,))), None)
        incident["checkpoints"] = [dict(checkpoint, observation=json.loads(checkpoint["observation"])) for checkpoint
                                   in db.execute("SELECT revision,at,action,actor,observation FROM maintenance_checkpoints "
                                                 "WHERE incident_id=? ORDER BY id DESC LIMIT 24", (incident_id,))]
        return incident

    def _accept(self, report_id, symptom, scope, reported):
        signal = SYMPTOMS[symptom]
        with self.cases._db() as db:
            db.execute("BEGIN IMMEDIATE")
            earlier = db.execute("SELECT f.incident_id,f.symptom,i.scope FROM maintenance_flags f "
                                 "JOIN maintenance_incidents i ON i.id=f.incident_id WHERE f.report_id=?",
                                 (report_id,)).fetchone()
            if earlier is not None:
                if (earlier["symptom"], earlier["scope"]) != (symptom, scope):
                    raise ValueError("A maintenance flag cannot change the original symptom.")
                return earlier["incident_id"]
            row = db.execute("SELECT * FROM maintenance_incidents WHERE dependency=? AND scope=? AND closed IS NULL",
                             (signal.dependency, scope)).fetchone()
            now = self.clock()
            if row is None:
                incident_id = "M-" + secrets.token_hex(8)
                db.execute("INSERT INTO maintenance_incidents VALUES (?,?,?,?,?,1,?,NULL)",
                           (incident_id, signal.dependency, scope, signal.dependency, signal.priority, now))
            else:
                incident_id = row["id"]
                priority = min((row["priority"], signal.priority), key=URGENCIES.index)
                db.execute("UPDATE maintenance_incidents SET priority=?,revision=revision+1 WHERE id=?",
                           (priority, incident_id))
            db.execute("INSERT INTO maintenance_flags VALUES (?,?,?,?)", (report_id, incident_id, symptom, reported))
        return incident_id

    def list(self):
        with self.cases._db() as db:
            active = db.execute("SELECT * FROM maintenance_incidents WHERE closed IS NULL "
                                "ORDER BY CASE priority WHEN 'critical' THEN 0 ELSE 1 END, opened")
            history = db.execute("SELECT * FROM maintenance_incidents WHERE closed IS NOT NULL "
                                 "ORDER BY closed DESC LIMIT 40")
            return [self._view(db, row) for row in (*active, *history)]

    def get(self, incident_id):
        with self.cases._db() as db:
            return self._view(db, self._row(db, incident_id))

    def verification_for_case(self, item):
        """Read the shared incident's closing evidence for its original escalation."""
        incident_id = item.get("incident_ref")
        if (not incident_id or item.get("incident_source") != MAINTENANCE_REPORT_SOURCE
                or item.get("report_source") != MAINTENANCE_REPORT_SOURCE):
            return None
        if not any(report["source"] == MAINTENANCE_REPORT_SOURCE and report["ref"] == incident_id
                   for report in item.get("reports", ())):
            return None
        with self.cases._db() as db:
            closing = db.execute(
                "SELECT i.closed, c.observation FROM maintenance_incidents i "
                "JOIN maintenance_checkpoints c ON c.incident_id=i.id "
                "WHERE i.id=? AND c.action='verify' AND c.revision=i.revision-1 AND c.at=i.closed",
                (incident_id,),
            ).fetchone()
            if closing is None:
                return None
            symptoms = self._symptoms(db, incident_id)
        observations = json.loads(closing["observation"])
        if not symptoms or any(observations.get(key, {}).get("state") != "working" for key in symptoms):
            return None
        return {"incident_id": incident_id, "verified_at": closing["closed"],
                "symptoms": [{"key": key, "evidence": observations[key]["evidence"]} for key in symptoms]}

    def _assignment(self, incident_id, revision=None):
        with self.cases._db() as db:
            row = self._row(db, incident_id)
            if revision is not None and (row["revision"] != revision or row["closed"] is not None):
                raise IncidentChanged("The maintenance assignment changed. Reload it before proceeding.")
            flags = db.execute("SELECT symptom, MAX(reported) AS reported FROM maintenance_flags "
                               "WHERE incident_id=? GROUP BY symptom ORDER BY symptom", (incident_id,))
            return dict(row), {flag["symptom"]: flag["reported"] for flag in flags}

    def _checkpoint(self, incident_id, revision, action, actor, observation, *, target=None, closed=False):
        now = self.clock()
        with self.cases._db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = self._row(db, incident_id)
            if row["revision"] != revision or row["closed"] is not None:
                raise IncidentChanged("A new report or assignment superseded this result. Check the new revision.")
            db.execute("INSERT INTO maintenance_checkpoints(incident_id,revision,at,action,actor,observation)"
                       "VALUES (?,?,?,?,?,?)", (incident_id, revision, now, action, actor, encode(observation)))
            db.execute("UPDATE maintenance_incidents SET target=?,revision=revision+1,closed=? WHERE id=?",
                       (target or row["target"], now if closed else None, incident_id))
            return self._view(db, self._row(db, incident_id))

    async def accept(self, report_id, symptom, scope, reported):
        incident_id = await asyncio.to_thread(self._accept, report_id, symptom, scope, reported)
        row, _ = await asyncio.to_thread(self._assignment, incident_id)
        if row["closed"] is None:
            # Start Jeeves at intake. The shared incident and correlated Jeremy Cricket report already exist,
            # including when the authority is unavailable and the diagnostic records that fact.
            await self.initial_check(incident_id)
        return incident_id

    def _unchecked(self, incident_id=None):
        with self.cases._db() as db:
            return [dict(row) for row in db.execute(
                "SELECT i.* FROM maintenance_incidents i WHERE i.closed IS NULL AND (? IS NULL OR i.id=?) "
                "AND NOT EXISTS (SELECT 1 FROM maintenance_checkpoints c "
                "WHERE c.incident_id=i.id AND c.revision=i.revision-1 AND c.action IN ('diagnose','verify','escalate')) "
                "ORDER BY i.opened LIMIT 24", (incident_id, incident_id))]

    async def initial_check(self, incident_id=None):
        for row in await asyncio.to_thread(self._unchecked, incident_id):
            try:
                await self.act(row["id"], row["revision"], "diagnose", "jeeves")
            except IncidentChanged:
                # A report or redirection arrived during inspection. The next recovery pass reads its revision.
                continue

    async def recover(self, line):
        for flag in await asyncio.to_thread(line.undelivered_maintenance):
            try:
                await self.accept(flag["id"], flag["maintenance_symptom"], flag["maintenance_scope"], flag["created"])
                await asyncio.to_thread(line.ack_maintenance, flag["id"])
            except Exception:
                logger.exception("Maintenance flag %s remains queued", flag["id"])
        await self.initial_check()
        await self.deliver_escalations()

    def _pending_escalations(self, incident_id=None):
        with self.cases._db() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT INTO maintenance_checkpoints(incident_id,revision,at,action,actor,observation) "
                       "SELECT i.id,i.revision,?,'escalation_superseded','jeremy_cricket',? "
                       "FROM maintenance_incidents i JOIN maintenance_checkpoints c ON c.incident_id=i.id "
                       "WHERE i.closed IS NOT NULL AND c.action='escalate' AND NOT EXISTS "
                       "(SELECT 1 FROM maintenance_checkpoints d WHERE d.incident_id=i.id "
                       "AND d.action IN ('escalated','escalation_superseded'))",
                       (self.clock(), encode({"disposition": "Verified closed before handoff"})))
            return [dict(row) for row in db.execute(
                "SELECT c.incident_id,c.observation,i.priority,c.revision FROM maintenance_checkpoints c "
                "JOIN maintenance_incidents i ON i.id=c.incident_id "
                "WHERE i.closed IS NULL AND c.action='escalate' AND (? IS NULL OR i.id=?) AND NOT EXISTS "
                "(SELECT 1 FROM maintenance_checkpoints d WHERE d.incident_id=i.id AND d.action IN ('escalated','escalation_superseded')) "
                "ORDER BY c.id LIMIT 24", (incident_id, incident_id))]

    def _ack_escalation(self, incident_id, revision, item_id):
        with self.cases._db() as db:
            db.execute("BEGIN IMMEDIATE")
            if not db.execute("SELECT 1 FROM maintenance_checkpoints WHERE incident_id=? AND action='escalated'",
                              (incident_id,)).fetchone():
                db.execute("INSERT INTO maintenance_checkpoints(incident_id,revision,at,action,actor,observation) "
                           "VALUES (?,?,?,'escalated','jeremy_cricket',?)",
                           (incident_id, revision, self.clock(), encode({"intake": item_id})))

    async def deliver_escalations(self, incident_id=None):
        for row in await asyncio.to_thread(self._pending_escalations, incident_id):
            try:
                item_id = await self.escalate(row["incident_id"], row["priority"], json.loads(row["observation"]))
                await asyncio.to_thread(self._ack_escalation, row["incident_id"], row["revision"], item_id)
            except Exception:
                logger.exception("Jeremy Cricket's escalation %s remains queued", row["incident_id"])

    def _escalation_evidence(self, incident_id, symptoms):
        with self.cases._db() as db:
            if db.execute("SELECT 1 FROM maintenance_checkpoints WHERE incident_id=? AND action='escalate'",
                          (incident_id,)).fetchone():
                raise ValueError("Jeremy Cricket has already handed this incident to Jeremy.")
            prior = db.execute(
                "SELECT action,observation FROM maintenance_checkpoints WHERE incident_id=? "
                "AND action IN ('diagnose','verify') ORDER BY id DESC LIMIT 1", (incident_id,)).fetchall()
        if not prior:
            raise ValueError("Check the affected subsystem before handing off to Jeremy.")
        return {"symptoms": list(symptoms), "last_observation": json.loads(prior[0]["observation"]),
                "finding": "The cause remains unverified and the incident needs review."}

    async def act(self, incident_id, revision, action, actor, *, target=None):
        row, symptoms = await asyncio.to_thread(self._assignment, incident_id, revision)
        if action == "redirect":
            if target not in TARGETS or target == row["target"] or target not in {row["dependency"], "host_resources"}:
                raise ValueError("Choose the original subsystem or the documented host resources diagnostic.")
            replacement = await asyncio.to_thread(
                self._checkpoint, incident_id, revision, "redirect", actor,
                {"previous_target": row["target"], "hypothesis": target}, target=target)
            try:
                return await self.act(incident_id, replacement["revision"], "diagnose", "jeeves")
            except IncidentChanged:
                return await asyncio.to_thread(self.get, incident_id)
        if action == "escalate":
            if self.escalate is None:
                raise ValueError("Jeremy's intake is unavailable.")
            evidence = await asyncio.to_thread(self._escalation_evidence, incident_id, symptoms)
            evidence.update(assignment_revision=revision, requested_at=self.clock())
            # The durable request is retryable if the intake write or delivery receipt fails.
            await asyncio.to_thread(self._checkpoint, incident_id, revision, "escalate", actor, evidence)
            await self.deliver_escalations(incident_id)
            return await asyncio.to_thread(self.get, incident_id)
        if action == "diagnose":
            observations = await inspect_maintenance(self.probes, row["target"], row["scope"])
            closed = False
        elif action == "verify":
            # Sample each original dependency once, even after a redirection. Never use a saved checkpoint.
            observations = {}
            for dependency in sorted({SYMPTOMS[s].dependency for s in symptoms}):
                results = await inspect_maintenance(self.probes, dependency, row["scope"])
                for symptom in symptoms:
                    if SYMPTOMS[symptom].dependency == dependency:
                        observation = results.get(symptom, results.get(
                            dependency, {"state": "unavailable", "evidence": "No observation for this symptom"}))
                        if (dependency == "program_audio" and observation.get("sampled") is not None
                                and observation["sampled"] <= max(symptoms.values())):
                            observation = dict(observation, state="unverified",
                                               evidence="This desk sample predates the latest flag")
                        observations[symptom] = observation
            closed = all(observations.get(symptom, {}).get("state") == "working" for symptom in symptoms)
        else:
            raise ValueError("Choose diagnose, redirect, verify or escalate.")
        return await asyncio.to_thread(self._checkpoint, incident_id, revision, action, actor, observations,
                                       closed=closed)

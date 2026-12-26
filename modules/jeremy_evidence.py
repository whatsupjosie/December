"""Immutable observations and explicit incident provenance for Jeremy's cases.

A case is a report/work record. It is not proof of an independent incident.
This module owns no separate store: all records live in JeremyCases' transaction.
Unknown old provenance is retained as unknown, never inferred from today's case.
"""
from __future__ import annotations

import hashlib
import json

from .case_shape import READER_VERSION, shape_of


COLUMNS = {
    "evidence_context": "TEXT NOT NULL DEFAULT ''",
    "incident_source": "TEXT NOT NULL DEFAULT ''",
    "incident_ref": "TEXT NOT NULL DEFAULT ''",
    "procedure_context": "TEXT NOT NULL DEFAULT ''",
    "procedure_revision": "TEXT NOT NULL DEFAULT ''",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS case_incident_bindings (
    id INTEGER PRIMARY KEY AUTOINCREMENT, case_id TEXT NOT NULL REFERENCES cases(id),
    incident_source TEXT NOT NULL, incident_ref TEXT NOT NULL,
    recorded REAL NOT NULL, by TEXT NOT NULL, reason TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS case_incident_latest ON case_incident_bindings(case_id,id);
CREATE TABLE IF NOT EXISTS case_reports (
    case_id TEXT NOT NULL REFERENCES cases(id), source TEXT NOT NULL, ref TEXT NOT NULL,
    recorded REAL, PRIMARY KEY(case_id,source,ref));
CREATE TABLE IF NOT EXISTS case_evidence_corrections (
    id INTEGER PRIMARY KEY AUTOINCREMENT, attempt INTEGER NOT NULL REFERENCES case_tries(id),
    evidence_context TEXT NOT NULL, incident_source TEXT NOT NULL, incident_ref TEXT NOT NULL,
    recorded REAL NOT NULL, by TEXT NOT NULL, reason TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS evidence_correction_latest ON case_evidence_corrections(attempt,id);
CREATE INDEX IF NOT EXISTS evidence_original_situation ON case_tries
    (json_extract(NULLIF(evidence_context,''),'$.situation'));
CREATE INDEX IF NOT EXISTS evidence_corrected_situation ON case_evidence_corrections
    (json_extract(NULLIF(evidence_context,''),'$.situation'));
CREATE INDEX IF NOT EXISTS evidence_original_incident ON case_tries(incident_source,incident_ref,course_key);
CREATE INDEX IF NOT EXISTS evidence_corrected_incident ON case_evidence_corrections(incident_source,incident_ref,attempt);
CREATE VIEW IF NOT EXISTS jeremy_attempt_evidence AS
    SELECT t.id AS attempt,
           COALESCE(k.evidence_context,t.evidence_context) AS evidence_context,
           COALESCE(k.incident_source,t.incident_source) AS incident_source,
           COALESCE(k.incident_ref,t.incident_ref) AS incident_ref,
           t.procedure_context,t.procedure_revision,COALESCE(k.id,0) AS correction
    FROM case_tries t LEFT JOIN case_evidence_corrections k
      ON k.id=(SELECT MAX(x.id) FROM case_evidence_corrections x WHERE x.attempt=t.id);
CREATE TRIGGER IF NOT EXISTS immutable_attempt_evidence
    BEFORE UPDATE OF evidence_context,incident_source,incident_ref,procedure_context,procedure_revision ON case_tries
    BEGIN SELECT RAISE(ABORT,'Attempt evidence is immutable; append an explicit correction.'); END;
CREATE TRIGGER IF NOT EXISTS immutable_evidence_correction
    BEFORE UPDATE ON case_evidence_corrections
    BEGIN SELECT RAISE(ABORT,'Evidence corrections are append-only.'); END;
CREATE TRIGGER IF NOT EXISTS retain_evidence_correction
    BEFORE DELETE ON case_evidence_corrections
    BEGIN SELECT RAISE(ABORT,'Evidence corrections are append-only.'); END;
"""

# Exact library views need only the matching snapshots and every report of
# their incidents, including reports under a different current context.
# Both original and corrected IDs are indexed; effective values are checked by
# the caller, so superseded corrections can broaden retrieval but never qualify.
EXACT_CANDIDATES = """
WITH matched AS (
    SELECT id FROM case_tries WHERE json_extract(NULLIF(evidence_context,''),'$.situation')=?
    UNION SELECT attempt FROM case_evidence_corrections
        WHERE json_extract(NULLIF(evidence_context,''),'$.situation')=?
), origins AS (
    SELECT DISTINCT t.course_key,e.incident_source,e.incident_ref
    FROM matched m JOIN case_tries t ON t.id=m.id JOIN jeremy_attempt_evidence e ON e.attempt=t.id
    WHERE e.incident_source<>'' AND e.incident_ref<>''
), candidates AS (
    SELECT id FROM matched
    UNION SELECT t.id FROM case_tries t JOIN origins o
        ON t.incident_source=o.incident_source AND t.incident_ref=o.incident_ref AND t.course_key=o.course_key
    UNION SELECT k.attempt FROM case_evidence_corrections k JOIN case_tries t ON t.id=k.attempt JOIN origins o
        ON k.incident_source=o.incident_source AND k.incident_ref=o.incident_ref AND t.course_key=o.course_key
)
"""


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def identity(source, ref):
    """Opaque IDs are exact and bounded, never normalized or truncated into collisions."""
    if not isinstance(source, str) or not isinstance(ref, str):
        raise ValueError("Incident source and reference must be text.")
    if bool(source) != bool(ref) or len(source) > 80 or len(ref) > 160:
        raise ValueError("Supply both incident source (up to 80 characters) and reference (up to 160).")
    if any(ord(c) < 32 for c in source + ref) or (source and (source != source.strip() or ref != ref.strip())):
        raise ValueError("Incident identifiers cannot contain surrounding whitespace or control characters.")
    return source, ref


def context(situation, detail=""):
    situation = " ".join(str(situation).split())[:200]
    detail = " ".join(str(detail or "").split())[:400]
    value = {"situation": situation, "detail": detail, "reader": READER_VERSION,
             "shape": shape_of(situation, detail).to_json()}
    value["revision"] = hashlib.sha256(encode(value).encode("utf-8")).hexdigest()
    return encode(value)


def procedure(course_key, action, undo, harmless):
    value = {"course_key": course_key, "action": action or "", "undo": undo or "", "harmless": harmless}
    encoded = encode(value)
    return encoded, hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def binding(db, case_id):
    return db.execute("SELECT incident_source,incident_ref FROM case_incident_bindings WHERE case_id=? "
                      "ORDER BY id DESC LIMIT 1", (case_id,)).fetchone()


def bind(db, case_id, source, ref, now, by, reason):
    source, ref = identity(source, ref)
    old = binding(db, case_id)
    if old is None or (old["incident_source"], old["incident_ref"]) != (source, ref):
        db.execute("INSERT INTO case_incident_bindings(case_id,incident_source,incident_ref,recorded,by,reason) "
                   "VALUES(?,?,?,?,?,?)", (case_id, source, ref, now, by, reason))


def read_context(encoded):
    # Empty is the deliberate additive-migration value, not today's description.
    return json.loads(encoded) if encoded else None


def fingerprint(row):
    return hashlib.sha256(encode([row[k] for k in ("evidence_context", "incident_source", "incident_ref",
                                                   "procedure_revision", "correction")]).encode("utf-8")).hexdigest()


def procedure_matches(db, row):
    from .jeremy_cases import profile_of
    profile = db.execute("SELECT * FROM course_profiles WHERE course_key=?", (row["course_key"],)).fetchone()
    policy = profile_of(profile["action"] if profile else "", profile["undo"] if profile else None)
    harmless = policy["harmless"] if profile is None or profile["harmless"] is None else bool(profile["harmless"])
    return row["procedure_revision"] == procedure(row["course_key"], policy["action"], policy["undo"], harmless)[1]


def incident_qualifies(db, row, now):
    """Revalidate a specific lead against all reports, before any context filter."""
    from .jeremy_cases import STALE_DAYS, current_build
    build = current_build()
    if (build == "unknown" or not row["incident_source"] or not row["incident_ref"]
            or not row["evidence_context"] or not procedure_matches(db, row)):
        return False
    latest = {}
    for report in db.execute("SELECT t.id,t.case_id,t.result,t.at,t.undone,t.course_key,e.* "
                             "FROM case_tries t JOIN jeremy_attempt_evidence e ON e.attempt=t.id "
                             "WHERE e.incident_source=? AND e.incident_ref=? AND t.course_key=? AND t.build=? "
                             "AND t.result<>'unknown' AND t.[by] NOT LIKE 'library:%' ORDER BY t.at,t.id",
                             (row["incident_source"], row["incident_ref"], row["course_key"], build)):
        latest[report["case_id"]] = report
    latest = {case: report for case, report in latest.items() if procedure_matches(db, report)}
    return (any(r["id"] == row["attempt"] for r in latest.values())
            and all(r["result"] == "green" and r["undone"] is None
                    and r["evidence_context"] == row["evidence_context"]
                    and 0 <= now-r["at"] <= STALE_DAYS*86400 for r in latest.values()))

"""Read-only Jeremy consultations. The companion retains the speaking role."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3

from companion_support.rule_checks import TOPICS, PREFIX, requested_topic


def consult(data_dir, topic):
    """Read the same effective global revision as Cricket, without an AI call."""
    from .system_memory import read_protocol_views
    if topic not in TOPICS:
        raise ValueError("Unknown protocol")
    result = {"recipient": "jeremy", "task": "protocol_lookup", "topic": topic,
              "status": "unavailable"}
    path = Path(data_dir) / "system" / "system_memory.db"
    try:
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=.5)) as db:
            view = read_protocol_views(db, topic=topic)[0]
        result.update(status=view["status"], revision=view["revision"],
                      source_ids=view["source_ids"], checked=view["as_of"])
        if view["status"] == "active":
            result["content"] = view["content"]
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError):
        pass
    return result


def refresh(node, peer, data_dir):
    """Only the fixed catalog can cross back. Never evaluate portable content."""
    with peer.store.transaction():
        count = 0
        for topic in sorted(TOPICS):
            key = PREFIX + topic
            if not peer.store.db.execute("SELECT 1 FROM meta WHERE key=?", (key,)).fetchone():
                continue
            answer = consult(data_dir, topic)
            answer["resident"] = node.identity.node_id
            peer.store.db.execute("UPDATE meta SET value=? WHERE key=?", (json.dumps(answer), key))
            count += 1
        return count


# Only program-observed conditions can request system diagnosis.
ISSUES = {
    "analysis": ("PubPartner Alex analysis unavailable", "Review Alex analysis availability and bridge health."),
    "handover": ("PubPartner Horizon exchange blocked", "Check the enrolled device, writer lock and replica integrity."),
    "capture": ("PubPartner device capture failed", "Check resident replica integrity and writable storage."),
}


async def delegate_issue(intake, first_look, issue, turn_id):
    subject, summary = ISSUES[issue]
    ref = hashlib.sha256(json.dumps([issue, turn_id]).encode()).hexdigest()
    item = intake.raise_item("alex", subject, "important", summary, report_id="partner-" + ref,
                             once_per_report=True)
    if item.get("new") or item.get("report_added") or item.get("urgency_raised"):
        await first_look(item)
    return {"recipient": "jeremy", "task": issue, "status": "submitted", "item_id": item["id"]}

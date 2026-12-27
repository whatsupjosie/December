"""Protocol construction checks on real temporary SQLite stores, 2026-12-17.

Exact wording, explicit revision meaning and applicability are tested here, not Jeremy's
talent or the correctness of authored rules. ChatGPT (OpenAI).
"""
from __future__ import annotations

import asyncio
import sqlite3
import threading
import time

import pytest

from modules.case_library import from_protocols
from modules.cricket_network import protocol_evidence
from modules.jeremy_cases import JeremyCases
from modules.jeremy_protocols import answer_text, held_rule, protocol_course, seed_protocols
from modules.system_memory import ProtocolRevisionConflict, SystemMemory


async def opened(path):
    memory = SystemMemory(path)
    await memory.init()
    return memory


async def change(memory, topic, content, operation, targets=(), scope="global", **kwargs):
    view = await memory.get_protocol_view(topic, scope=scope)
    return await memory.store_protocol(topic, content, operation=operation, target_ids=list(targets), scope=scope,
                                       expected_revision=view["revision"], source="owner:test", **kwargs)


@pytest.mark.asyncio
async def test_supplement_archive_and_clarification_keep_the_exact_complete_rule(tmp_path):
    memory = await opened(tmp_path)
    original = "Only the owner or a moderator may admit a visitor.\n  Keep this exact spacing."
    extra = "Admission events are also written to the session log."
    explanation = "Moderator means the person currently assigned that position."
    base = await change(memory, "entry", original, "establish", importance=9)
    supplement = await change(memory, "entry", extra, "supplement", [base], importance=1, tags=["replacement"])
    clarification = await change(memory, "entry", explanation, "clarify", [base])
    archive = await change(memory, "entry", "Historical previous-season rule: visitors entered without approval.",
                           "archive", importance=10, tags=["current"])
    before = list(memory._conn.execute("SELECT * FROM system_memory ORDER BY id"))
    view = await memory.get_protocol_view("entry")
    rule = await held_rule(memory, "entry")
    retrieval = await memory.get_protocols(query="entry", max_results=20)
    library = from_protocols(memory._db_path)
    assert view["status"] == "active" and view["revision"] == archive
    assert view["active_ids"] == [base, supplement] and view["clarification_ids"] == [clarification]
    assert rule["content"] == original + "\n\n" + extra + "\n\nClarification:\n" + explanation
    assert rule["content"] in answer_text(rule)
    assert len(retrieval) == len(library) == 1
    assert retrieval[0].content == rule["content"] == library[0]["course"]
    assert retrieval[0].source_ids == [base, supplement, clarification]
    assert [row.id for row in retrieval[0].source_entries] == [base, supplement, clarification]
    assert library[0]["result"] == "unknown"
    assert list(memory._conn.execute("SELECT * FROM system_memory ORDER BY id")) == before
    await memory.close()
    memory = await opened(tmp_path)
    restarted = await held_rule(memory, "entry")
    assert restarted == rule
    assert [r["id"] for r in await memory.get_protocol_history("entry")] == [base, supplement, clarification, archive]
    await memory.close()


@pytest.mark.asyncio
async def test_legacy_tags_do_not_invent_revision_intent_and_explicit_targets_resolve_it(tmp_path):
    memory = await opened(tmp_path)
    base = await memory.store_protocol("entry", "Only the owner or moderator may admit a visitor.", importance=9)
    original = await held_rule(memory, "entry")
    assert original["legacy_intent"] is True
    extra = await memory.store_protocol("entry", "Also write it to the session log.", importance=1, tags=["supplement"])
    archive = await memory.store_protocol("entry", "Previous season: no approval was required.", tags=["archival"])
    view = await memory.get_protocol_view("entry")
    assert view["status"] == "ambiguous" and view["unresolved_ids"] == [extra, archive]
    assert view["content"] == "" and view["clauses"][0]["id"] == base
    assert await held_rule(memory, "entry") is None
    assert await memory.get_protocols(topic="entry") == []
    assert from_protocols(memory._db_path) == []
    # Declaring the intended replacement resolves only the explicitly named versions.
    replacement = await change(memory, "entry", "Only the owner may admit a visitor.", "replace", [base, extra, archive],
                               importance=1)
    rule = await held_rule(memory, "entry")
    assert rule["content"] == "Only the owner may admit a visitor." and rule["id"] == replacement
    assert rule["legacy_intent"] is False
    assert len(await memory.get_protocol_history("entry")) == 4
    await memory.close()


@pytest.mark.asyncio
async def test_replacement_targets_are_specific_and_retraction_survives_boot_seed(tmp_path):
    memory = await opened(tmp_path)
    base = await change(memory, "entry", "Base rule.", "establish")
    supplement = await change(memory, "entry", "Supplement that remains until explicitly withdrawn.", "supplement", [base])
    note = await change(memory, "entry", "Explanation of the base's words.", "clarify", [base])
    replacement = await change(memory, "entry", "New base rule.", "replace", [base])
    view = await memory.get_protocol_view("entry")
    assert set(view["active_ids"]) == {supplement, replacement} and view["clarification_ids"] == []
    assert note in view["history_ids"] and "Explanation" not in view["content"]
    await change(memory, "entry", "Withdraw both active clauses.", "retract", [supplement, replacement])
    assert (await memory.get_protocol_view("entry"))["status"] == "empty"
    seeded = await seed_protocols(memory)
    assert "entry" in seeded["already_there"] and "entry" not in seeded["added"]
    await memory.close()
    memory = await opened(tmp_path)
    assert await held_rule(memory, "entry") is None
    assert len(await memory.get_protocol_history("entry")) == 5
    assert "entry" not in (await seed_protocols(memory))["added"]
    await memory.close()


@pytest.mark.asyncio
async def test_untyped_append_after_withdrawal_cannot_silently_reestablish_a_rule(tmp_path):
    memory = await opened(tmp_path)
    base = await change(memory, "entry", "Original.", "establish")
    await change(memory, "entry", "Owner withdrew it.", "retract", [base])
    append = await memory.store_protocol("entry", "An untyped later note.")
    view = await memory.get_protocol_view("entry")
    assert view["status"] == "ambiguous" and view["active_ids"] == [] and view["unresolved_ids"] == [append]
    assert await held_rule(memory, "entry") is None
    await memory.close()


@pytest.mark.asyncio
async def test_old_database_migration_preserves_every_original_row_and_marks_unknown_intent(tmp_path):
    path = tmp_path / "system_memory.db"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE system_memory (id INTEGER PRIMARY KEY AUTOINCREMENT, entry_type TEXT NOT NULL, "
                   "topic TEXT NOT NULL, content TEXT NOT NULL, importance INTEGER NOT NULL DEFAULT 5, "
                   "tags TEXT NOT NULL DEFAULT '[]', created_at REAL NOT NULL, updated_at REAL NOT NULL, "
                   "session_id TEXT DEFAULT NULL, subject_id TEXT DEFAULT NULL)")
        for words, rank, stamp in (("Older exact words.", 10, 100.0), ("Later exact words.", 1, 200.0)):
            db.execute("INSERT INTO system_memory VALUES (NULL, 'protocol', 'entry', ?, ?, '[]', ?, ?, NULL, NULL)",
                       (words, rank, stamp, stamp))
        originals = db.execute("SELECT * FROM system_memory ORDER BY id").fetchall()
    memory = await opened(tmp_path)
    assert memory._conn.execute("SELECT * FROM system_memory ORDER BY id").fetchall() == originals
    history = await memory.get_protocol_history("entry")
    assert [r["source"] for r in history] == ["legacy_unknown", "legacy_unknown"]
    assert all(r["operation"] == "legacy" and not r["declared"] for r in history)
    assert (await memory.get_protocol_view("entry"))["status"] == "ambiguous"
    await change(memory, "entry", "Owner's explicitly selected rule.", "replace", [1, 2])
    assert memory._conn.execute("SELECT * FROM system_memory WHERE id <= 2 ORDER BY id").fetchall() == originals
    await memory.close()
    memory = await opened(tmp_path)
    assert (await held_rule(memory, "entry"))["content"] == "Owner's explicitly selected rule."
    assert memory._conn.execute("SELECT * FROM system_memory WHERE id <= 2 ORDER BY id").fetchall() == originals
    await memory.close()


@pytest.mark.asyncio
async def test_two_connections_compare_and_append_atomically(tmp_path):
    first, second = await opened(tmp_path), await opened(tmp_path)
    base = await change(first, "entry", "Original.", "establish")
    results = await asyncio.gather(*(
        memory.store_protocol("entry", words, operation="replace", target_ids=[base], expected_revision=base,
                              source="owner:test")
        for memory, words in ((first, "Writer one."), (second, "Writer two."))), return_exceptions=True)
    winners = [r for r in results if isinstance(r, int)]
    conflicts = [r for r in results if isinstance(r, ProtocolRevisionConflict)]
    assert len(winners) == len(conflicts) == 1
    assert conflicts[0].expected_revision == base and conflicts[0].current_revision == winners[0]
    assert len(await first.get_protocol_history("entry")) == 2
    assert (await held_rule(first, "entry")) == (await held_rule(second, "entry"))
    await first.close()
    await second.close()


@pytest.mark.asyncio
async def test_cancelled_writer_finishes_its_sqlite_transaction_before_shutdown(tmp_path):
    memory = await opened(tmp_path)
    base = await change(memory, "entry", "Original.", "establish")
    waiting = threading.Event()
    memory._conn.set_trace_callback(lambda sql: waiting.set() if sql == "BEGIN IMMEDIATE" else None)
    blocker = sqlite3.connect(memory._db_path)
    blocker.execute("BEGIN IMMEDIATE")
    write = asyncio.create_task(memory.store_protocol("entry", "Replacement.", operation="replace",
                                target_ids=[base], expected_revision=base, source="owner:test"))
    try:
        assert await asyncio.to_thread(waiting.wait, 2), "writer did not reach SQLite"
        write.cancel()
        await asyncio.sleep(0)
        assert not write.done() and memory._lock.locked()
        write.cancel()  # Repeated shutdown cancellation cannot free a still-running SQLite connection.
        await asyncio.sleep(0)
        assert not write.done() and memory._lock.locked()
        closing = asyncio.create_task(memory.close())
        await asyncio.sleep(0)
        assert not closing.done()
        blocker.rollback()
        with pytest.raises(asyncio.CancelledError):
            await write
        await closing
    finally:
        blocker.close()
    memory = await opened(tmp_path)
    assert (await held_rule(memory, "entry"))["content"] == "Replacement."
    assert len(await memory.get_protocol_history("entry")) == 2
    await memory.close()


@pytest.mark.asyncio
async def test_scope_and_target_validation_cannot_change_a_different_rule(tmp_path):
    memory = await opened(tmp_path)
    global_id = await change(memory, "entry", "Global wording.", "establish")
    scoped_id = await change(memory, "entry", "Studio wording.", "establish", scope="room:studio")
    other = await change(memory, "timeout", "Timeout wording.", "establish")
    for target in (scoped_id, other, 9999):
        with pytest.raises(ValueError, match="Every target"):
            await memory.store_protocol("entry", "Bad cross-scope replacement.", operation="replace",
                                        target_ids=[target], expected_revision=global_id, source="owner:test")
    assert (await memory.get_protocol_view("entry"))["content"] == "Global wording."
    assert (await memory.get_protocol_view("entry", scope="room:studio"))["content"] == "Studio wording."
    scoped = await memory.get_protocols(topic="entry", scope="room:studio")
    assert scoped[0].protocol_scope == "room:studio"
    assert all(source.protocol_scope == "room:studio" for source in scoped[0].source_entries)
    assert (await memory.get_protocol_view("entry", scope="room:elsewhere"))["status"] == "empty"
    assert len(await memory.get_protocol_history("entry")) == 1
    with pytest.raises(ValueError, match="expected_revision"):
        await memory.store_protocol("entry", "Unversioned replacement.", operation="replace", target_ids=[global_id])
    with pytest.raises(ValueError, match="Protocol history is retained"):
        await memory.delete(global_id)
    insight = await memory.store_insight("check", "Non-protocol API remains usable.")
    await memory.delete(insight)
    assert await memory.get_insights(topic="check") == []
    await memory.close()


@pytest.mark.asyncio
async def test_effective_interval_and_known_at_are_independent_and_survive_restart(tmp_path):
    memory = await opened(tmp_path)
    now = time.time()
    base = await change(memory, "entry", "Ordinary rule.", "establish", effective_from=1.0)
    before_change = (await memory.get_protocol_history("entry"))[0]["created_at"]
    temporary = await change(memory, "entry", "Temporary rule.", "replace", [base],
                             effective_from=now + 100, effective_until=now + 200)
    assert (await memory.get_protocol_view("entry", as_of=now))["active_ids"] == [base]
    assert (await memory.get_protocol_view("entry", as_of=now + 100))["active_ids"] == [temporary]
    assert (await memory.get_protocol_view("entry", as_of=now + 199))["content"] == "Temporary rule."
    assert (await memory.get_protocol_view("entry", as_of=now + 200))["active_ids"] == [base]
    earlier_knowledge = await memory.get_protocol_view("entry", as_of=now + 150, known_at=before_change)
    assert earlier_knowledge["active_ids"] == [base] and earlier_knowledge["known_revision"] == base
    assert earlier_knowledge["revision"] == temporary  # CAS is the retained ledger head, not a historical token.
    await memory.close()
    memory = await opened(tmp_path)
    assert (await memory.get_protocol_view("entry", as_of=now + 150))["active_ids"] == [temporary]
    assert (await memory.get_protocol_view("entry", as_of=now + 200))["active_ids"] == [base]
    await memory.close()


@pytest.mark.asyncio
async def test_future_dated_legacy_row_cannot_make_the_displayed_version_unwritable(tmp_path):
    memory = await opened(tmp_path)
    future = time.time() + 3600
    imported = memory._sync_insert("protocol", "entry", "Imported with an incorrect future clock.", 8,
                                   "[]", future, None, None)
    view = await memory.get_protocol_view("entry")
    assert view["status"] == "empty" and view["known_revision"] == 0 and view["revision"] == imported
    archive = await memory.store_protocol("entry", "Record of the imported clock issue.", operation="archive",
                                         expected_revision=view["revision"], source="owner:test")
    assert (await memory.get_protocol_view("entry"))["revision"] == archive
    assert [r["id"] for r in await memory.get_protocol_history("entry")] == [imported, archive]
    assert await held_rule(memory, "entry") is None
    await memory.close()


@pytest.mark.asyncio
async def test_scheduled_revision_does_not_silently_replace_a_different_current_rule(tmp_path):
    memory = await opened(tmp_path)
    now = time.time()
    base = await change(memory, "entry", "Original.", "establish", effective_from=1.0)
    scheduled = await change(memory, "entry", "Scheduled replacement of the original.", "replace", [base],
                             effective_from=now + 100)
    current = await change(memory, "entry", "Immediate replacement of the original.", "replace", [base])
    later = await memory.get_protocol_view("entry", as_of=now + 101)
    assert later["status"] == "ambiguous" and later["content"] == ""
    assert later["active_ids"] == [current] and later["unresolved_ids"] == [scheduled]
    await memory.close()


@pytest.mark.asyncio
async def test_current_protocol_library_filters_history_without_counting_it_as_observed_success(tmp_path):
    memory = await opened(tmp_path)
    cases = JeremyCases(memory._db_path)
    base = await change(memory, "entry", "Current base rule.", "establish")
    cases.seed_many(from_protocols(memory._db_path))
    assert len(cases.odds("protocol: entry", exact=True)["courses"]) == 1
    extra = await change(memory, "entry", "Also keep the session log.", "supplement", [base])
    assert cases.odds("protocol: entry", exact=True)["courses"] == []
    cases.seed_many(from_protocols(memory._db_path))
    courses = cases.odds("protocol: entry", exact=True)["courses"]
    assert len(courses) == 1 and "Also keep the session log." in courses[0]["course"]
    assert courses[0]["known"] == courses[0]["worked"] == courses[0]["failed"] == 0
    assert courses[0]["library"]["from"] == ["Jeremy's protocols"]
    assert courses[0]["library"]["fits"] == 0
    archive = await change(memory, "entry", "Previous season's rule.", "archive")
    assert cases.seed_many(from_protocols(memory._db_path))["added"] == 0
    assert len(cases.odds("protocol: entry", exact=True)["courses"]) == 1
    await change(memory, "entry", "Withdraw the operative clauses.", "retract", [base, extra])
    assert cases.odds("protocol: entry", exact=True)["courses"] == []
    assert from_protocols(memory._db_path) == []
    with sqlite3.connect(memory._db_path) as db:
        assert db.execute("SELECT COUNT(*) FROM cases WHERE source = 'library'").fetchone()[0] == 2
        assert db.execute("SELECT COUNT(*) FROM case_tries WHERE result = 'unknown'").fetchone()[0] == 2
    assert archive in [r["id"] for r in await memory.get_protocol_history("entry")]
    await memory.close()


@pytest.mark.asyncio
async def test_successful_observed_rule_is_historical_after_replace_or_ambiguous_append(tmp_path):
    memory = await opened(tmp_path)
    cases = JeremyCases(memory._db_path)
    old = "Only the owner or moderator may admit visitors."
    new = "Only the owner may admit visitors."
    base = await change(memory, "entry", old, "establish")
    case = cases.open_case("cricket", "old-success", "protocol: entry")
    cases.record_try(case["id"], old, "green", "The person closed their resolved report.", "jeremy",
                     action="protocol", actor="system:jeremy")
    kept = cases.find("cricket", "old-success")
    assert [c["course"] for c in cases.suggest("protocol: entry")["courses"]] == [old]
    await change(memory, "entry", "Previous season's reference.", "archive")
    assert [c["course"] for c in cases.suggest("protocol: entry")["courses"]] == [old]
    replacement = await change(memory, "entry", new, "replace", [base])
    assert cases.suggest("protocol: entry")["courses"] == []
    new_case = cases.open_case("cricket", "new-success", "protocol: entry")
    cases.record_try(new_case["id"], new, "green", "The person closed it.", "jeremy", action="protocol",
                     actor="system:jeremy")
    current = cases.odds("protocol: entry", exact=True)["courses"]
    assert len(current) == 1 and current[0]["course"] == new and current[0]["worked"] == 1
    await memory.store_protocol("entry", "Another entry with unknown revision intent.")
    assert cases.suggest("protocol: entry")["courses"] == []
    assert cases.find("cricket", "old-success") == kept
    assert (await memory.get_protocol_view("entry"))["active_ids"] == [replacement]
    await memory.close()


@pytest.mark.asyncio
async def test_legacy_protocol_observations_filter_by_exact_topic_and_wording_without_affecting_other_actions(tmp_path):
    memory = await opened(tmp_path)
    cases = JeremyCases(memory._db_path)
    base = await change(memory, "entry", "Old rule.", "establish")
    legacy = cases.open_case("cricket", "legacy-answer", "protocol: entry")
    cases.record_try(legacy["id"], "Old rule.", "green", "Earlier recorded outcome.", "person")
    other = cases.open_case("cricket", "other-action", "protocol: entry")
    cases.record_try(other["id"], "Open the manual entry.", "green", "Reached the entry.", "person", action="manual_entry")
    await change(memory, "entry", "New rule.", "replace", [base])
    current = cases.odds("protocol: entry", exact=True)["courses"]
    assert [c["course"] for c in current] == ["Open the manual entry."]
    assert current[0]["worked"] == 1
    unknown_topic = cases.open_case("cricket", "no-topic", "A request with no named protocol.")
    cases.record_try(unknown_topic["id"], "New rule.", "green", "Recorded earlier.", "person", action="protocol")
    assert cases.odds(unknown_topic["situation"], exact=True)["courses"] == []
    assert len(cases.find("cricket", "legacy-answer")["tries"]) == 1
    assert len(cases.find("cricket", "no-topic")["tries"]) == 1
    await memory.close()


@pytest.mark.asyncio
async def test_a_truncated_case_topic_cannot_borrow_another_rules_current_identity(tmp_path):
    memory = await opened(tmp_path)
    cases = JeremyCases(memory._db_path)
    short_topic = "a" * 190
    long_topic = short_topic + "b"
    await change(memory, short_topic, "Identical wording does not prove a shared topic.", "establish")
    await change(memory, long_topic, "Identical wording does not prove a shared topic.", "establish")
    case = cases.open_case("cricket", "truncated-topic", "protocol: " + long_topic)
    cases.record_try(case["id"], "Identical wording does not prove a shared topic.", "green", "Earlier success.",
                     "person", action="protocol")
    assert len(case["situation"]) == 200
    assert cases.odds(case["situation"], exact=True)["courses"] == []
    assert len(cases.find("cricket", "truncated-topic")["tries"]) == 1
    await memory.close()


@pytest.mark.asyncio
async def test_long_complete_rules_get_distinct_case_identities_without_truncating_qualifications(tmp_path):
    memory = await opened(tmp_path)
    text = "Read the complete instruction. " * 20 + "Only the owner may grant approval."
    await change(memory, "entry", text, "establish")
    rule = await held_rule(memory, "entry")
    assert rule["content"] == text and text in answer_text(rule)
    course = protocol_course(text)
    assert course == from_protocols(memory._db_path)[0]["course"]
    assert len(course) <= 400 and course.startswith("Complete protocol text (SHA-256 ")
    assert protocol_course(text + " A separate exception.") != course
    await memory.close()


@pytest.mark.asyncio
async def test_protocol_evidence_requires_permission_for_every_composed_source(tmp_path):
    memory = await opened(tmp_path)
    base = await change(memory, "entry", "Public base.", "establish")
    supplement = await change(memory, "entry", "Restricted supplement.", "supplement", [base])
    assert await protocol_evidence(memory, "entry", permits=lambda row: row.id == base) == ()
    result = await protocol_evidence(memory, "entry", permits=lambda row: row.id in {base, supplement})
    assert len(result) == 1 and result[0]["content"] == "Public base.\n\nRestricted supplement."
    assert result[0]["source_ids"] == [str(base), str(supplement)]
    assert result[0]["scope"] == "global" and result[0]["revision"] == supplement
    await memory.close()

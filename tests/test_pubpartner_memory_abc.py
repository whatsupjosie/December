"""The three open items from the PubPartner debugging pass (2026-11-27), fixed on 2026-11-30 at Josie's word:

A. Two programs on one data folder forked the verbatim audit chain and raced on Alex Core's temp file.
   Fix: modules/data_folder_lock.py, taken by both hosts before their first write.
B. A row torn by a power cut made every later turn of that session fail ("receipt chain invalid"), and the
   verbatim audit and encounter chains wrote a poison value after one.
   Fix: unreadable rows are skipped when the rows around them still link (modules/pubpartner_durable.py).
C. File names glued ids together with "_", so different people could share receipts and a turn log.
   Fix: modules/pubpartner_names.py, plus a move of old files that only happens when their contents prove whose
   they are.

Every test here was run against the code before the fix (main-assembly 7723ded) and failed there for the reason
it pins, except where a test says it guards a new part. Deterministic, temporary folders, no network.
"""
from __future__ import annotations

import json
import os
import random
import shutil
import signal
import string
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from modules import data_folder_lock
from modules import pubpartner_core as core
from modules.pubpartner_core import PubPartnerSpine, VerbatimVault
from modules.pubpartner_durable import chain_rows
from modules.pubpartner_memory_map import build_memory_map
from modules.pubpartner_names import (MIGRATION_LOG, id_stem, legacy_receipt_slug, legacy_slug,
                                      migrate_legacy_names)
from modules.pubpartner_receipts import PubPartnerReceiptStore
from modules.pubpartner_relationship import RelationshipEngine

ROOT = Path(__file__).resolve().parents[1]
BASE = dict(friend="alex", provider={"provider": "mock"}, project_id="p", room_id="phone")
TORN = b'{"event":"pubpartner.turn.live","ts":17'  # what a power cut mid-write leaves: no closing brace, no newline


@pytest.fixture(autouse=True)
def no_identity_pause(monkeypatch):
    """The identity checkpoint deliberately pauses a second on every third reply; tests skip the wait."""
    real = core.identity_checkpoint
    monkeypatch.setattr(core, "identity_checkpoint", lambda turn, number, **kw: real(turn, number, minimum_seconds=0.0))


async def turn(spine, user="u", session="s", text="Hello there."):
    return await spine.run_turn(user_id=user, session_id=session, message=text, **BASE)


def run_python(code: str, *, env_extra=None, timeout=60) -> subprocess.CompletedProcess:
    env = {**os.environ, **(env_extra or {})}
    return subprocess.run([sys.executable, "-c", textwrap.dedent(code)], cwd=ROOT, env=env,
                          capture_output=True, text=True, timeout=timeout)


TRY_LOCK = """
    import sys
    from modules import data_folder_lock
    try:
        hold = data_folder_lock.acquire(sys.argv[1] if len(sys.argv) > 1 else {folder!r}, program="probe")
    except data_folder_lock.DataFolderBusyError as exc:
        print("BUSY:", exc)
        raise SystemExit(3)
    print("HELD", hold.status["protected"])
"""


# ═══════════════════════════════════════════════════════════════ A. one program per data folder

def test_a_second_program_on_the_same_folder_is_refused_with_a_plain_message(tmp_path):
    hold = data_folder_lock.acquire(tmp_path, program="PubPartner (pubpartner_app.py)")
    try:
        result = run_python(TRY_LOCK.format(folder=str(tmp_path)))
        assert result.returncode == 3, result.stdout + result.stderr
        message = result.stdout
        assert "already in use by PubPartner (pubpartner_app.py)" in message
        assert f"process {os.getpid()}" in message and "Close the other window first" in message
        assert "PUBPARTNER_DATA_LOCK=off" in message
        # A different folder is not affected.
        other = tmp_path / "elsewhere"
        assert run_python(TRY_LOCK.format(folder=str(other))).returncode == 0
    finally:
        hold.release()
    result = run_python(TRY_LOCK.format(folder=str(tmp_path)))
    assert result.returncode == 0 and "HELD True" in result.stdout, result.stdout + result.stderr


def test_a_killed_program_never_leaves_the_folder_locked(tmp_path):
    holder = subprocess.Popen([sys.executable, "-c", textwrap.dedent(f"""
        import time
        from modules import data_folder_lock
        data_folder_lock.acquire({str(tmp_path)!r}, program="crashing host")
        print("READY", flush=True)
        time.sleep(120)
    """)], cwd=ROOT, stdout=subprocess.PIPE, text=True)
    try:
        assert holder.stdout.readline().strip() == "READY"
        with pytest.raises(data_folder_lock.DataFolderBusyError) as refused:
            data_folder_lock.acquire(tmp_path, program="second window")
        assert refused.value.holder.get("program") == "crashing host"
        holder.send_signal(signal.SIGKILL)  # no clean-up code runs, like a crash or a closed console window
        holder.wait(timeout=30)
        hold = data_folder_lock.acquire(tmp_path, program="restarted host")
        hold.release()
    finally:
        if holder.poll() is None:
            holder.kill()
            holder.wait(timeout=30)


def test_one_process_can_hold_its_own_folder_more_than_once_and_lets_go_after_the_last_release(tmp_path):
    first = data_folder_lock.acquire(tmp_path, program="host")
    second = data_folder_lock.acquire(tmp_path, program="host")  # the test client starts a host twice in one process
    first.release()
    first.release()  # a second release of the same hold is ignored, never steals another hold's count
    assert data_folder_lock.held_here(tmp_path)
    assert run_python(TRY_LOCK.format(folder=str(tmp_path))).returncode == 3
    second.release()
    assert not data_folder_lock.held_here(tmp_path)
    assert run_python(TRY_LOCK.format(folder=str(tmp_path))).returncode == 0


def test_the_off_switch_skips_the_lock_and_says_the_folder_is_unprotected(tmp_path, monkeypatch, caplog):
    hold = data_folder_lock.acquire(tmp_path, program="host")
    try:
        result = run_python(TRY_LOCK.format(folder=str(tmp_path)), env_extra={"PUBPARTNER_DATA_LOCK": "off"})
        assert result.returncode == 0 and "HELD False" in result.stdout, result.stdout + result.stderr
    finally:
        hold.release()
    monkeypatch.setenv("PUBPARTNER_DATA_LOCK", "off")
    with caplog.at_level("WARNING"):
        unprotected = data_folder_lock.acquire(tmp_path, program="host")
    assert unprotected.status["protected"] is False and "NOT protected" in caplog.text
    assert not data_folder_lock.held_here(tmp_path)


def test_the_standalone_pubpartner_host_holds_its_folder_only_while_it_runs(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    import pubpartner_app

    monkeypatch.setattr(pubpartner_app, "DATA_DIR", tmp_path)
    with TestClient(pubpartner_app.app):
        assert data_folder_lock.held_here(tmp_path)
        refused = run_python(TRY_LOCK.format(folder=str(tmp_path)))
        assert refused.returncode == 3 and "PubPartner (pubpartner_app.py)" in refused.stdout
    assert not data_folder_lock.held_here(tmp_path)
    assert run_python(TRY_LOCK.format(folder=str(tmp_path))).returncode == 0


def test_the_standalone_host_will_not_start_on_a_folder_another_program_holds(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    import pubpartner_app

    monkeypatch.setattr(pubpartner_app, "DATA_DIR", tmp_path)
    holder = subprocess.Popen([sys.executable, "-c", textwrap.dedent(f"""
        import time
        from modules import data_folder_lock
        data_folder_lock.acquire({str(tmp_path)!r}, program="PubCast (main.py)")
        print("READY", flush=True)
        time.sleep(120)
    """)], cwd=ROOT, stdout=subprocess.PIPE, text=True)
    try:
        assert holder.stdout.readline().strip() == "READY"
        with pytest.raises(data_folder_lock.DataFolderBusyError, match="PubCast"):
            with TestClient(pubpartner_app.app):
                pass
        # Refused before anything was written: no user database, no memory folders.
        assert not (tmp_path / "users.db").exists() and not (tmp_path / "pubpartner").exists()
    finally:
        holder.kill()
        holder.wait(timeout=30)


def test_pubcast_holds_its_folder_while_it_runs_and_lets_go_at_shutdown():
    from fastapi.testclient import TestClient
    import main

    folder = Path(main.DATA_DIR)
    # The test session's shared PubCast client may already be running in this process; it keeps its own hold.
    held_before = data_folder_lock.held_here(folder)
    with TestClient(main.app):
        assert data_folder_lock.held_here(folder)
        refused = run_python(TRY_LOCK.format(folder=str(folder.resolve())))
        assert refused.returncode == 3 and "PubCast (main.py)" in refused.stdout
    assert data_folder_lock.held_here(folder) is held_before
    if not held_before:
        assert run_python(TRY_LOCK.format(folder=str(folder.resolve()))).returncode == 0


# ═══════════════════════════════════════════════════════════════ B. a torn row no longer blocks a session

@pytest.mark.asyncio
async def test_a_receipt_row_torn_by_a_power_cut_no_longer_blocks_the_session(tmp_path):
    spine = PubPartnerSpine(tmp_path)
    first = await turn(spine)
    assert first["identity_checkpoint"]["response_number"] == 1
    path = spine.receipts._path("u", "s")
    with path.open("ab") as handle:
        handle.write(TORN)

    second = await turn(spine, text="Still there?")  # before the fix: "receipt chain invalid", every turn after
    assert second["friend_response"] and not second.get("save_errors")
    assert second["identity_checkpoint"]["response_number"] == 2  # the torn row was never a reply
    third = await turn(spine, text="And again.")
    assert third["identity_checkpoint"]["response_number"] == 3

    check = spine.receipts.verify(user_id="u", session_id="s")
    assert check["ok"] is True and check["entries"] == 3 and check["torn_rows"] == [2]
    assert "power cut" in check["warning"]
    rows = [row for _n, row in chain_rows(path)]
    assert rows[1] is None and rows[2]["prev_receipt_hash"] == rows[0]["receipt_chain_hash"]


def test_a_readable_row_that_was_changed_or_removed_still_fails_closed(tmp_path):
    store = PubPartnerReceiptStore(tmp_path)
    for n in range(3):
        store.append(user_id="u", session_id="s", receipt={"n": n})
    path = store._path("u", "s")
    lines = path.read_text(encoding="utf-8").splitlines()

    # Edited content: readable, wrong hash.
    edited = json.loads(lines[1]); edited["n"] = 99
    path.write_text("\n".join([lines[0], json.dumps(edited), lines[2]]) + "\n", encoding="utf-8")
    assert store.verify(user_id="u", session_id="s") == {"ok": False, "line": 2, "error": "receipt hash mismatch"}

    # A good row replaced by garbage: the garbage is skipped, but the next row no longer links, so it fails.
    path.write_text("\n".join([lines[0], "garbage that hides a removed receipt", lines[2]]) + "\n", encoding="utf-8")
    check = store.verify(user_id="u", session_id="s")
    assert check["ok"] is False and check["error"] == "receipt chain break" and check["line"] == 3


def test_a_torn_verbatim_audit_row_no_longer_breaks_the_chain_for_good(tmp_path):
    vault = VerbatimVault(tmp_path)
    vault.store(user_id="u", session_id="s", text="first words")
    audit = vault._audit_path("u", "s")
    with audit.open("ab") as handle:
        handle.write(b'{"event":"store","source_id":"src_')
    vault.store(user_id="u", session_id="s", text="second words")  # before the fix: prev = "UNREADABLE_AUDIT"
    vault.store(user_id="u", session_id="s", text="third words")
    check = vault.verify_session_audit(user_id="u", session_id="s")
    assert check["ok"] is True and check["entries"] == 3 and check["torn_rows"] == [2]
    rows = [row for _n, row in chain_rows(audit) if row]
    assert "UNREADABLE_AUDIT" not in {row["prev_audit_hash"] for row in rows}


def test_a_torn_encounter_row_no_longer_breaks_the_ledger_for_good(tmp_path):
    engine = RelationshipEngine(tmp_path)
    kwargs = dict(user_id="u", friend_id="alex", session_id="s", project_id="p", source_id="src_1",
                  source_sha256="0" * 64, user_excerpt="hi", raw_response="hey", friend_response="hey",
                  provider="mock", model="m")
    engine.record_encounter(**kwargs)
    path = engine._encounters_path("u", "alex")
    with path.open("ab") as handle:
        handle.write(b'{"schema_version":1,"encounter_id":"enc_')
    engine.record_encounter(**kwargs)  # before the fix: prev = "UNREADABLE", and the torn row glued to this one
    check = engine.verify_encounters(user_id="u", friend_id="alex")
    assert check["ok"] is True and check["entries"] == 2 and check["torn_rows"] == [2]


# ═══════════════════════════════════════════════════════════════ C. names two people can never share

COLLIDING = [
    ("a_b", "c"), ("a", "b_c"),                       # glued with "_"
    ("x/y", "s"), ("x y", "s"), ("x_y", "s"),         # unusual characters all became "_"
    ("Josie", "s"), ("josie", "s"), ("JOSIE", "s"),   # one file on a disk that ignores case (Windows)
    ("k" * 130, "s"), ("k" * 130 + "z", "s"),         # different only after character 120
    ("con", "s"), ("nul.txt", "s"),                   # Windows device names
    ("", "s"), ("anon", "s"),                         # empty means "anon"; same person by design
]


def test_every_id_gets_its_own_safe_name_even_on_a_disk_that_ignores_case():
    rng = random.Random(1130)
    alphabet = string.ascii_letters + string.digits + "_-. /~:é"
    ids = {"", "anon", "u_3f9c0aa1b2c3d4e5f6a7", "pubpartner_live", "alex", "Josie Test", "con", "Con", "a" * 300}
    ids |= {"".join(rng.choice(alphabet) for _ in range(rng.randint(1, 40))) for _ in range(4000)}
    ids |= {a for pair in COLLIDING for a in pair}
    owner_of = {}
    for value in ids:
        stem = id_stem(value)
        person = value or "anon"  # an empty id means "anon" everywhere, by design
        key = stem.casefold()  # Windows sees "A" and "a" as one name
        assert owner_of.setdefault(key, person) == person, (value, owner_of[key], stem)
        assert 1 <= len(stem) <= 64 and "/" not in stem and "\\" not in stem and not stem.endswith((".", " "))
        assert stem.split(".")[0] not in {"con", "prn", "aux", "nul", "com1", "lpt1"}
    # The ids PubCast really makes keep their names, so existing folders are never touched.
    for plain in ("u_3f9c0aa1b2c3d4e5f6a7", "pubpartner_live", "alex", "default", "anon"):
        assert id_stem(plain) == plain == legacy_slug(plain)


@pytest.mark.asyncio
async def test_two_people_whose_ids_used_to_glue_together_no_longer_share_receipts_or_a_turn_log(tmp_path):
    spine = PubPartnerSpine(tmp_path)
    await turn(spine, user="a_b", session="c", text="I am the first person.")
    await turn(spine, user="a", session="b_c", text="I am the second person.")
    await turn(spine, user="a", session="b_c", text="Second person again.")
    first = spine.receipts.verify(user_id="a_b", session_id="c")
    second = spine.receipts.verify(user_id="a", session_id="b_c")
    assert (first["entries"], second["entries"]) == (1, 2)  # before the fix: one shared chain of 3
    assert spine._turns_path("a_b", "c") != spine._turns_path("a", "b_c")
    assert len(spine.list_turns(user_id="a_b", session_id="c")["turns"]) == 1
    assert len(spine.list_turns(user_id="a", session_id="b_c")["turns"]) == 2


# ── the move from the old names ────────────────────────────────────────────────

def _to_legacy_layout(data_dir: Path) -> None:
    """Rename every file the current code wrote back to the name the old code gave it. Contents are unchanged
    (the file formats did not change), so this is exactly what an old data folder looks like."""
    base = data_dir / "pubpartner"
    for folder in sorted((base / "verbatim").glob("*/*")):
        record = json.loads(next(folder.glob("src_*.json")).read_text(encoding="utf-8"))
        old = base / "verbatim" / legacy_slug(record["user_id"]) / legacy_slug(record["session_id"])
        if old != folder:
            old.parent.mkdir(parents=True, exist_ok=True)
            folder.rename(old)
    owners = {}  # source id -> (user, session), from the vault records
    for record_file in (base / "verbatim").glob("*/*/src_*.json"):
        record = json.loads(record_file.read_text(encoding="utf-8"))
        owners[record["source_id"]] = (record["user_id"], record["session_id"])
    for log in sorted((base / "sessions").glob("*/*_turns.jsonl")):
        user, session = owners[next(r for _n, r in chain_rows(log) if r)["source"]["id"]]
        log.rename(base / "sessions" / f"{legacy_slug(user)}_{legacy_slug(session)}_turns.jsonl")
    for state in sorted((base / "sessions").glob("*/*.json")):
        doc = json.loads(state.read_text(encoding="utf-8"))
        state.rename(base / "sessions" / f"{legacy_slug(doc['user_id'])}_{legacy_slug(doc['session_id'])}.json")
    for receipts in sorted((base / "receipts").glob("*/*.jsonl")):
        row = next(r for _n, r in chain_rows(receipts) if r)
        receipts.rename(base / "receipts" / f"{legacy_receipt_slug(row['user_id'])}_{legacy_receipt_slug(row['session_id'])}.jsonl")
    for pair in sorted((base / "relationship").glob("*/*")):
        doc = next(r for _n, r in chain_rows(pair / "encounters.jsonl") if r)
        old = base / "relationship" / legacy_slug(doc["user_id"]) / legacy_slug(doc["friend_id"], "friend")
        if old != pair:
            old.parent.mkdir(parents=True, exist_ok=True)
            pair.rename(old)
    for empty in sorted((p for p in base.rglob("*") if p.is_dir()), key=lambda p: -len(p.parts)):
        if not any(empty.iterdir()):
            empty.rmdir()


@pytest.mark.asyncio
async def test_an_old_data_folder_moves_to_the_new_names_and_nothing_is_lost(tmp_path):
    spine = PubPartnerSpine(tmp_path)
    await spine.create_session(user_id="u_3f9c0aa1b2c3d4e5f6a7", session_id="Josie Test", friend={"id": "alex"})
    await turn(spine, user="u_3f9c0aa1b2c3d4e5f6a7", session="Josie Test", text="My red notebook is named Atlas Seven.")
    await turn(spine, user="u_3f9c0aa1b2c3d4e5f6a7", session="Josie Test", text="Remember the notebook.")
    await turn(spine, user="Josie", session="pubpartner_live", text="Capital letters in my name.")
    spine.guidance_store.add(user_id="Josie", friend_id="alex", text="Keep my exact words.")
    before_turns = spine.list_turns(user_id="u_3f9c0aa1b2c3d4e5f6a7", session_id="Josie Test")["turns"]
    _to_legacy_layout(tmp_path)
    (tmp_path / "pubpartner" / "guidance" / f"{id_stem('Josie')}.jsonl").rename(
        tmp_path / "pubpartner" / "guidance" / "Josie.jsonl")
    legacy = sorted(str(p.relative_to(tmp_path)) for p in (tmp_path / "pubpartner").rglob("*")
                    if p.is_file() and p.parent.name in {"sessions", "receipts", "guidance"})
    assert "pubpartner/sessions/u_3f9c0aa1b2c3d4e5f6a7_Josie_Test_turns.jsonl" in legacy
    assert "pubpartner/sessions/u_3f9c0aa1b2c3d4e5f6a7_Josie_Test.json" in legacy
    assert "pubpartner/receipts/Josie_pubpartner_live.jsonl" in legacy

    restarted = PubPartnerSpine(tmp_path)  # the move runs here, before the first turn
    report = restarted.name_migration
    assert report["left_in_place"] == [] and report["moved"] == 9, report
    assert restarted.list_turns(user_id="u_3f9c0aa1b2c3d4e5f6a7", session_id="Josie Test")["turns"] == before_turns
    assert restarted.receipts.verify(user_id="u_3f9c0aa1b2c3d4e5f6a7", session_id="Josie Test")["entries"] == 2
    assert restarted.vault.verify_session_audit(user_id="Josie", session_id="pubpartner_live")["entries"] == 1
    assert restarted.relationship.verify_encounters(user_id="Josie", friend_id="alex")["entries"] == 1
    assert [g["text"] for g in restarted.guidance_store.list(user_id="Josie", friend_id="alex")["guidance"]] == ["Keep my exact words."]
    assert not [p for p in (tmp_path / "pubpartner" / "sessions").iterdir() if p.is_file()]

    nxt = await turn(restarted, user="u_3f9c0aa1b2c3d4e5f6a7", session="Josie Test", text="Third message.")
    assert nxt["identity_checkpoint"]["response_number"] == 3  # the chain carried on, it did not start over
    assert len(restarted.list_turns(user_id="u_3f9c0aa1b2c3d4e5f6a7", session_id="Josie Test")["turns"]) == 3

    again = migrate_legacy_names(tmp_path)  # every start runs it; nothing left to do
    assert again == {"moved": 0, "left_in_place": [], "moves": []}
    log = [row for _n, row in chain_rows(tmp_path / "pubpartner" / MIGRATION_LOG)]
    assert len(log) == 9 and {row["outcome"] for row in log} == {"moved"}


def test_a_file_two_people_really_shared_is_left_alone_logged_once_and_shown_on_the_memory_map(tmp_path):
    receipts = tmp_path / "pubpartner" / "receipts"
    receipts.mkdir(parents=True)
    shared = receipts / "a_b_c.jsonl"
    rows = [{"user_id": "a_b", "session_id": "c", "n": 1}, {"user_id": "a", "session_id": "b_c", "n": 2}]
    shared.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    original = shared.read_bytes()

    first = migrate_legacy_names(tmp_path)
    second = migrate_legacy_names(tmp_path)
    assert shared.read_bytes() == original and first["moved"] == 0
    assert first["left_in_place"] == second["left_in_place"] == [
        {"store": "receipts", "path": "receipts/a_b_c.jsonl",
         "reason": "shared by 2 different owners; splitting it would break its hash chain"}]
    assert len(list(chain_rows(tmp_path / "pubpartner" / MIGRATION_LOG))) == 1  # not one row per start
    store = PubPartnerReceiptStore(tmp_path)
    assert store.verify(user_id="a_b", session_id="c")["entries"] == 0  # neither person is shown the other's rows
    entry = next(s for s in build_memory_map(tmp_path)["stores"] if s["id"] == "file_names")
    assert entry["counts"] == {"moved": 0, "waiting": 1}
    assert "pubpartner/receipts/a_b_c.jsonl" in entry["problems"][0]


@pytest.mark.asyncio
async def test_a_turn_log_that_points_at_another_session_s_messages_is_not_moved(tmp_path):
    spine = PubPartnerSpine(tmp_path)
    await spine.create_session(user_id="Ann", session_id="one", friend={"id": "alex"})
    await turn(spine, user="Ann", session="one", text="first")
    await turn(spine, user="Ann", session="two", text="second")
    _to_legacy_layout(tmp_path)
    sessions = tmp_path / "pubpartner" / "sessions"
    one, two = sessions / "Ann_one_turns.jsonl", sessions / "Ann_two_turns.jsonl"
    one.write_bytes(one.read_bytes() + two.read_bytes())  # a log holding another session's turn
    report = migrate_legacy_names(tmp_path)
    left = {entry["path"]: entry["reason"] for entry in report["left_in_place"]}
    assert left["sessions/Ann_one_turns.jsonl"].startswith("shared by 2 different sessions")
    assert left["sessions/Ann_one.json"] == "kept beside its turn log"
    assert one.exists() and (sessions / "Ann_one.json").exists()
    assert (sessions / id_stem("Ann") / "two_turns.jsonl").exists()


@pytest.mark.asyncio
async def test_nothing_is_moved_over_a_file_that_already_has_the_new_name(tmp_path):
    spine = PubPartnerSpine(tmp_path)
    await turn(spine, user="Ann", session="one", text="old build")
    _to_legacy_layout(tmp_path)
    newer = PubPartnerSpine(tmp_path)  # moves it
    await turn(newer, user="Ann", session="one", text="new build")
    shutil.copy(newer.receipts._path("Ann", "one"), tmp_path / "pubpartner" / "receipts" / "Ann_one.jsonl")
    report = migrate_legacy_names(tmp_path)  # an old build wrote again under the old name, say
    assert report["left_in_place"][0]["reason"].startswith("something already exists at the new name")
    assert newer.receipts.verify(user_id="Ann", session_id="one")["entries"] == 2


def test_the_stones_and_memory_map_read_vault_folders_by_their_records_not_their_names(tmp_path):
    vault = VerbatimVault(tmp_path)
    record = vault.store(user_id="Josie", session_id="Late Night", text="the lantern is blue",
                         metadata={"friend_id": "alex", "audience": "private"})
    folder = vault.root / vault.folder_name("Josie", "Late Night")
    assert folder.name.startswith("late-night~") and folder.parent.name.startswith("josie~")
    assert vault.load_file(next(folder.glob("src_*.json"))).text == "the lantern is blue"
    with pytest.raises(ValueError, match="another user or session"):
        copy = vault.root / vault.folder_name("Ann", "s")
        copy.mkdir(parents=True)
        for f in folder.glob("src_*"):
            shutil.copy(f, copy / f.name)
        vault.load(user_id="Ann", session_id="s", source_id=record.source_id)
    shutil.rmtree(vault.root / vault.folder_name("Ann", "s"))
    chains = build_memory_map(tmp_path, verify=("verbatim",))["chains"]["verbatim"]
    assert chains == {"ok": True, "sessions_checked": 1, "failures": []}
    spine = PubPartnerSpine(tmp_path)
    assert spine.sync_stones(time_budget_s=10)["ingested"] == 1


def test_an_old_guidance_file_whose_name_looks_new_still_moves_when_its_rows_say_whose_it_is(tmp_path):
    from modules.pubpartner_guidance import PubPartnerGuidanceStore

    folder = tmp_path / "pubpartner" / "guidance"
    folder.mkdir(parents=True)
    # "a b" and "a_b" were both saved as a_b.jsonl. This one holds only "a b", so it moves; "a_b" keeps the plain name.
    (folder / "a_b.jsonl").write_text(json.dumps({"user_id": "a b", "friend_id": "*", "text": "SPACE OWNER"}) + "\n",
                                      encoding="utf-8")
    report = migrate_legacy_names(tmp_path)
    assert report["moved"] == 1 and not (folder / "a_b.jsonl").exists()
    store = PubPartnerGuidanceStore(tmp_path)
    assert [g["text"] for g in store.list(user_id="a b")["guidance"]] == ["SPACE OWNER"]
    assert store.list(user_id="a_b")["guidance"] == []
    # A file that really held both is left in place for a person to decide.
    rows = [{"user_id": "x y", "friend_id": "*", "text": "one"}, {"user_id": "x_y", "friend_id": "*", "text": "two"}]
    (folder / "x_y.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    assert migrate_legacy_names(tmp_path)["left_in_place"][0]["path"] == "guidance/x_y.jsonl"

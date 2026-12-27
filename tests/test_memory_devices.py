"""Memory provenance, receipts, controlled recovery, and deletion across actual replicas."""
import json
from contextlib import closing

import pytest

from pubpartner.cartridge import init_cartridge, load_cartridge
from pubpartner.pubpartner_federation.docking import DockingNode


def device(root, role="portable", owner="u"):
    return closing(DockingNode(root, owner_id=owner, role=role))


def write(node, text="Workshop plans"):
    return node.record_knowledge("plan", text=text, friend_id="alex", source_ref="turn1", confirmed=True)


def lose(node, identity):
    with node.store.transaction():
        node.store.db.execute("DELETE FROM entities WHERE entity_id=?", (identity,))


def test_origin_survives_rename_edit_and_three_devices(tmp_path):
    with device(tmp_path/"home", "resident") as home, device(tmp_path/"two") as two:
        with device(tmp_path/"one") as one:
            one.rename("Travel phone")
            identity = write(one)
            origin = one.inventory()["records"][0]["origin"]
            one.dock(home)
        with device(tmp_path/"one") as one:
            assert one.device()["label"] == "Travel phone"
            one.rename("Old phone")
            write(home, "New workshop plans")
            assert home.inventory()["records"][0]["sync"] == "pending"
            home.dock(one)
            home.dock(two)
            row = home.inventory()["records"][0]
            assert row["origin"] == origin and origin["app"] == "PubPartner Horizon"
            assert row["history"][-1]["node"] == home.identity.node_id
            assert len(row["copies"]) == 2 and all(c["same_revision"] for c in row["copies"])
            assert "workshop plans" not in json.dumps(row)
            lose(home, identity)
            assert home.dock(two)["restored"] == 1
            assert home.store.get("knowledge", identity).fields["text"] == "New workshop plans"


def test_wrong_revision_never_replaces_missing_newer_memory(tmp_path):
    with device(tmp_path/"home", "resident") as home, device(tmp_path/"old") as old, device(tmp_path/"live") as live:
        key = write(home)
        home.dock(old)
        write(home, "New plans")
        home.dock(live)
        lose(home, key)
        assert home.dock(old)["status"] == "recovery_pending"
        assert home.store.get("knowledge", key) is None
        assert home.dock(live)["restored"] == 1
        home.dock(old)
        assert old.store.get("knowledge", key).fields["text"] == "New plans"


def test_delete_beats_offline_edits_and_survives_missing_tombstone(tmp_path):
    with device(tmp_path/"home", "resident") as home, device(tmp_path/"phone") as phone:
        key = write(home)
        phone.dock(home)
        home.forget("knowledge", key)
        lose(home, key)
        write(phone, "Offline draft")
        assert home.dock(phone)["status"] == "synced_with_conflicts"
        for node in (home, phone):
            assert node.store.get("knowledge", key).deleted
            assert not node.recall(owner_id="u", friend_id="alex", query="Offline")["items"]
            with pytest.raises(ValueError, match="Deleted"):
                write(node)


def test_corrupt_replica_is_not_recalled_or_acknowledged(tmp_path):
    with device(tmp_path/"home", "resident") as home, device(tmp_path/"phone") as phone:
        key = write(phone)
        with phone.store.transaction():
            phone.store.db.execute("UPDATE entities SET payload=replace(payload,'plans','damage') WHERE entity_id=?", (key,))
        assert phone.inventory()["records"][0]["local"] == "damaged"
        assert not phone.recall(owner_id="u", friend_id="alex", query="damage")["items"]
        with pytest.raises(ValueError, match="integrity"):
            phone.dock(home)
        assert home.inventory()["devices"] == []


def test_cartridge_retains_origin_moving_to_new_phone(tmp_path):
    path = tmp_path/"alex"
    init_cartridge(path, name="Alex", summary="Friend", cadence="plain", vocabulary="plain")
    with load_cartridge(path) as cart:
        with device(tmp_path/"one") as one:
            one.attach_cartridge(cart, "alex")
            cart.memory.add("A lighthouse", "semantic")
            one.stage_cartridge()
            before = one.inventory()["records"][0]
        with device(tmp_path/"two") as two:
            two.attach_cartridge(cart, "alex")
            two.stage_cartridge()
            after = two.inventory()["records"][0]
            assert before["id"] == after["id"]
            assert before["origin"] == after["origin"]
            assert before["origin"]["node"] != two.identity.node_id
        with device(tmp_path/"other", owner="other") as other:
            with pytest.raises(ValueError, match="another owner"):
                other.attach_cartridge(cart, "alex")


def test_character_events_share_local_installation_without_copying_private_text(tmp_path):
    from modules import memory_engine
    import sqlite3

    args = dict(session_id="s", project_id="p", user_id="alex", room_id="room",
                event_type="personal", summary="Private material", character_entry=True)
    event = memory_engine.record_event(tmp_path, **args)
    node = memory_engine.local_node_id(tmp_path)
    assert node not in json.dumps(event)
    with closing(sqlite3.connect(tmp_path/"memory/pubcast_memory.db")) as db:
        assert db.execute("SELECT node FROM memory_event_origins WHERE event_id=?",
                          (event["event_id"],)).fetchone() == (node,)
    with closing(DockingNode(tmp_path/"pubpartner/docking", owner_id="u",
                             role="resident", node_id=node)) as base:
        assert base.device()["node"] == node and base.inventory()["records"] == []


def test_bad_revision_log_cannot_be_acknowledged(tmp_path):
    with device(tmp_path/"home", "resident") as home, device(tmp_path/"phone") as phone:
        write(phone)
        with phone.store.transaction():
            phone.store.db.execute("UPDATE changes SET fields=replace(fields,'plans','other')")
        with pytest.raises(ValueError, match="revision"):
            home.dock(phone)
        assert home.inventory()["records"] == []
        assert not phone.inventory()["records"][0]["copies"]

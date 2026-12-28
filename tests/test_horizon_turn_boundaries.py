import threading
from contextlib import closing

import pytest

from modules.pubpartner_core import PubPartnerSpine
from pubpartner.pubpartner_federation.docking import DockingNode


@pytest.fixture
def partner(tmp_path):
    with closing(DockingNode(tmp_path / "dock", role="resident", owner_id="u")) as node:
        node.record_knowledge("one", text="lantern cobaltmarker", friend_id="alex",
                              source_ref="field", confirmed=True)
        yield PubPartnerSpine(tmp_path, docking_node=node)


async def send(spine, **options):
    return await spine.run_turn(user_id="u", session_id="s", message="lantern", room_id="phone",
                                friend="alex", provider={"provider":"mock"}, **options)


@pytest.mark.asyncio
@pytest.mark.parametrize("task", [{"audience":"private","visibility":"public"}, {"audience":" Shared "}])
async def test_restrictive_visibility_wins_in_both_directions(partner, task):
    turn = await send(partner, task=task)
    assert turn["provider_result"]["ok"]
    assert "cobaltmarker" not in turn["llm_prompt_json"]
    assert "docking_capture" not in turn
    assert len(partner.docking_node.inventory()["records"]) == 1


@pytest.mark.asyncio
async def test_zero_recall_applies_to_horizon(partner):
    turn = await send(partner, max_memories=0)
    assert "cobaltmarker" not in turn["llm_prompt_json"]


@pytest.mark.asyncio
async def test_docking_io_off_host_loop(partner, monkeypatch):
    loop = threading.get_ident()
    calls = {}
    for name in ("record_experience", "recall"):
        original = getattr(partner.docking_node, name)
        def observe(*args, _name=name, _fn=original, **kwargs):
            calls[_name] = threading.get_ident()
            return _fn(*args, **kwargs)
        monkeypatch.setattr(partner.docking_node, name, observe)
    turn = await send(partner)
    assert "cobaltmarker" in turn["llm_prompt_json"]
    assert turn["docking_capture"]["status"] == "recorded"
    assert len(calls) == 2 and loop not in calls.values()


@pytest.mark.asyncio
async def test_replacement_does_not_inherit_in_flight_text(partner, tmp_path, monkeypatch):
    original = partner.provider_dispatcher.dispatch
    with closing(DockingNode(tmp_path / "new", role="resident", owner_id="u")) as replacement:
        async def switch(*args, **kwargs):
            partner.docking_node = replacement
            return await original(*args, **kwargs)

        monkeypatch.setattr(partner.provider_dispatcher, "dispatch", switch)
        turn = await send(partner)
        assert turn["provider_result"]["ok"]
        assert turn["docking_capture"] == {"status": "skipped", "reason": "enrollment_changed"}
        assert not replacement.inventory()["records"]

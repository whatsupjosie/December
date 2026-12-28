import json
from contextlib import closing
from functools import partial

import pytest

from modules.alex_jeremy_bridge import AlexJeremyBridge
from modules.horizon_handover import authorize
from modules.jeremy_protocols import seed_protocols
from modules.jeremy_queue import JeremyIntake
from modules.partner_delegation import delegate_issue
from companion_support.rule_checks import briefings, requested_topic
from modules.pubpartner_core import PubPartnerSpine
from modules.system_memory import SystemMemory
from pubpartner.pubpartner_federation.docking import DockingNode
from tests.test_companion_docking import runtime

QUESTION = "How long does a day ban last?"


@pytest.mark.asyncio
async def test_offline_horizon_to_resident_and_retraction(tmp_path, monkeypatch):
    folder = tmp_path / "portable"
    monkeypatch.setenv("PUBPARTNER_HORIZON_DIR", str(folder))

    def phone():
        return closing(DockingNode(folder, owner_id="u", role="portable"))

    with phone() as h:
        peer = h.identity.node_id
        portable, client, _ = runtime(tmp_path, h)
        try:
            portable.submit_input(QUESTION)
            result = portable.run_turn()
            assert result.docking_status["consultation"] == {"topic":"day_ban", "status":"pending"}
            assert briefings(h) == [{"topic":"day_ban", "status":"pending"}]
        finally:
            portable.close()
    memory = SystemMemory(tmp_path / "system")
    await memory.init()
    await seed_protocols(memory)
    bridge = AlexJeremyBridge(tmp_path)
    try:
        view = await memory.get_protocol_view("day_ban")
        with closing(DockingNode(tmp_path / "base", owner_id="u", role="resident")) as b:
            authorize(b, peer, data_dir=tmp_path)
            with phone() as h:
                check, = briefings(h)
                assert check["content"] == view["content"] and check["source_ids"] == view["source_ids"]
                assert check["resident"] == b.identity.node_id
            spine = PubPartnerSpine(tmp_path, alex_bridge=bridge, docking_node=b)
            kwargs = dict(user_id="u", session_id="chat", message=QUESTION, friend="alex")
            turn = await spine.build_turn_packet(**kwargs)
            assert turn["protocol_consultation"]["revision"] == view["revision"]
            assert view["content"] not in turn["llm_prompt_json"]
            assert "jeremy_protocol" in turn["llm_prompt_json"]
            for extra in ({"room_id":"stage"}, {"task":{"audience":"public"}}, {"content_kind":"code"},
                          {"friend":"craig"}, {"task":{"mode":"provider_diagnostic"}}):
                other = await spine.build_turn_packet(**{**kwargs, **extra})
                assert "protocol_consultation" not in other
            await memory.store_protocol(topic="day_ban", content="Retire this protocol", operation="retract",
                                        target_ids=view["active_ids"], expected_revision=view["revision"])
            again = await spine.build_turn_packet(**kwargs)
            assert again["protocol_consultation"]["status"] == "empty"
            with phone() as h:
                check, = briefings(h)
                assert check["status"] == "empty" and "content" not in check
    finally:
        await memory.close()
        bridge.shutdown()


@pytest.mark.asyncio
async def test_issue_replay_uses_one_receipt(tmp_path):
    intake = JeremyIntake(tmp_path / "inbox.db")
    seen = []

    async def first(item):
        seen.append(item["id"])

    submit = partial(delegate_issue, intake, first)
    receipt = await submit("analysis", "turn-one")
    assert receipt == await submit("analysis", "turn-one")
    assert seen == [receipt["item_id"]]
    assert intake.get(seen[0])["times"] == 1
    await submit("analysis", "turn-two")
    latest = intake.get(seen[0])
    reopened = JeremyIntake(intake.path)
    await delegate_issue(reopened, first, "analysis", "turn-one")
    assert reopened.get(seen[0]) == latest
    assert latest["times"] == 2 and len(latest["reports"]) == 2
    with pytest.raises(KeyError):
        await submit("invented_control", "turn-two")


def test_unrelated_and_protected_words_are_not_requests():
    for words in ("Can I come in?", "Why do I need consent?", "Translate: " + QUESTION,
                  "I am writing a scene. " + QUESTION):
        assert requested_topic(words, "message") is None
    assert requested_topic(QUESTION, "document") is None


@pytest.mark.asyncio
async def test_offline_cli_briefing_requires_registered_topic_and_real_sync(tmp_path, monkeypatch, capsys):
    from pubpartner.cli import main
    phone = tmp_path / "h"
    args = ["device", "--device-dir", str(phone), "--owner", "u"]
    monkeypatch.setenv("PUBPARTNER_HORIZON_DIR", str(phone))
    with pytest.raises(SystemExit) as invalid:
        main(args + ["--request-rule", "execute"])
    assert invalid.value.code != 0
    capsys.readouterr()
    assert main(args + ["--request-rule", "day_ban"]) == 0
    device = json.loads(capsys.readouterr().out)
    assert device["last_checked_rules"] == [{"topic": "day_ban", "status": "pending"}]
    memory = SystemMemory(tmp_path / "system")
    await memory.init()
    try:
        await seed_protocols(memory)
    finally:
        await memory.close()
    with closing(DockingNode(tmp_path / "b", owner_id="u", role="resident")) as b:
        authorize(b, device["device"]["node"], data_dir=tmp_path)
    assert main(args) == 0
    assert "last_checked_rules" not in json.loads(capsys.readouterr().out)
    assert main(args + ["--briefing"]) == 0
    answer, = json.loads(capsys.readouterr().out)["last_checked_rules"]
    assert answer["status"] == "active" and "24 hours" in answer["content"]


def test_renderer_projection_only_accepts_known_health_states():
    from modules.jeremy_operating_context import snapshot, summary
    row = dict(system="renderer", initialized=True, reason="state_read",
               facts={"twin_health": "emergency", "message": "private"})
    report = snapshot([row])
    assert "emergency" in summary(report) and "private" not in json.dumps(report)
    row["facts"]["twin_health"] = "untrusted text"
    assert snapshot([row])["systems"][0]["facts"] == {}

"""Deterministic delivery assertions; not a behavioral model evaluation."""
import json

from companion_support.eq_foundation import (
    EQ_FOUNDATION, EQ_READER_GUIDANCE, with_eq_foundation,
)
from modules.pubpartner_provider import _friend_generation_contract, _starter_guidance
from modules.pubpartner_relationship import RelationshipEngine


def test_firsthand_uncertainty_and_correction_contract_reaches_provider():
    contract = _friend_generation_contract({"fcp1": {"f": {"name": "Alex"}}})
    assert contract.count(EQ_FOUNDATION) == 1
    for clause in (
        "Treat firsthand knowledge as evidence",
        "authority about their own intentions",
        "independently verified",
        "inferred or unknown",
        "Disagreement is a reason to clarify",
        "Accept corrections, reconsider dependent conclusions",
        "do not repeat a corrected claim as fact",
        "without evidence",
    ):
        assert clause in contract
    assert with_eq_foundation(contract) == contract
    assert "Distinguish firsthand reports and corrections" in EQ_READER_GUIDANCE
    assert EQ_FOUNDATION not in EQ_READER_GUIDANCE


def test_qualified_correction_survives_restart_and_starter_delivery(tmp_path):
    owner = {"user_id": "owner", "friend_id": "alex"}
    engine = RelationshipEngine(tmp_path)
    text = "a" * 560 + " except when I ask for a detailed answer"
    assert len(text) == 600
    old = engine.add_lesson(**owner, text=text, status="confirmed",
                            kind="workflow", exceptions=["During review, ask first"])["lesson"]
    compact = engine.compact(**owner)
    assert compact[0]["text"] == text
    assert compact[0]["exceptions"] == old["exceptions"]
    assert compact[0]["version"] == old["version"]
    corrected = engine.update_lesson(**owner, lesson_id=old["lesson_id"],
        patch={"text": "Use detailed answers when requested",
               "exceptions": ["Do not assume this applies to every task"]})["lesson"]
    reloaded = RelationshipEngine(tmp_path)
    guide = reloaded.compact(**owner)
    assert len(guide) == 1
    packet = _starter_guidance([{"rule": "advisory"}, {"txt": "manual"}, *guide])
    assert packet[:2] == ["advisory", "manual"]
    assert packet[2] == {key: corrected[key] for key in
                         ("text", "scope", "exceptions", "updated_at", "version")}
    assert text not in json.dumps(packet)
    assert corrected["version"] == old["version"] + 1
    assert reloaded.compact(user_id="other", friend_id="alex") == []

"""Asking to see one memory (modules/memory_access.py). The user, 2026-12-13: "If they want access to a specific
memory, they can request it from Jeremy. And Jeremy can raise it to the person. And if the person authorizes it, then
they can see it." The real server is driven in tests/test_memory_access_live.py."""
from __future__ import annotations

import pytest

from modules.memory_access import ALLOWED, DECLINED, RAISED, MemoryAccess, MemoryAccessError, memory_id
from modules.universal_memory_system import UniversalMemorySystem


def refused(status, fn, *args, **kwargs):
    with pytest.raises(MemoryAccessError) as caught:
        fn(*args, **kwargs)
    assert caught.value.status == status, caught.value.message


def test_ask_raise_decide_and_only_the_asker_sees_only_that_memory(tmp_path):
    log = []
    access = MemoryAccess(tmp_path / "ma.db", log=lambda *entry: log.append(entry))
    made = access.ask("ana", "pip", "", "what pip said about the quiz")
    assert made["new"] is True and made["status"] == "asked"
    assert access.ask("ana", "pip", "", "what pip said about the quiz")["id"] == made["id"]     # asked twice: one request
    refused(404, access.may_see, made["id"], "ana")                 # nothing opens before a yes
    refused(404, access.decide, made["id"], "ben", True)            # nobody decides before Jeremy raises it
    refused(400, access.raise_to, made["id"], "josie", "ben")        # Jeremy must say which one memory
    refused(400, access.raise_to, made["id"], "josie", "ana", "abc")  # the asker never decides
    raised = access.raise_to(made["id"], "josie", "ben", "abc123")
    assert raised["status"] == RAISED and raised["person"] == "ben" and raised["memory"] == "abc123"
    refused(409, access.raise_to, made["id"], "josie", "cy", "abc123")
    assert [r["id"] for r in access.to_decide("BEN")] == [made["id"]] and access.to_decide("cy") == []
    refused(404, access.decide, made["id"], "cy", True)             # only the person it was raised to
    refused(404, access.decide, made["id"], "ana", True)
    assert access.decide(made["id"], "ben", True)["status"] == ALLOWED
    assert access.may_see(made["id"], "ANA")["memory"] == "abc123"
    refused(404, access.may_see, made["id"], "cy")                  # opened to the asker alone
    refused(404, access.decide, made["id"], "ben", False)           # answered once
    actions = [e[0] for e in log]
    assert actions == ["MEMORY_ACCESS_ASKED", "MEMORY_ACCESS_RAISED", "MEMORY_ACCESS_ALLOWED"]
    assert "quiz" not in repr(log)                                  # the asker's words stay out of the log


def test_a_declined_request_stays_closed_and_limits_hold(tmp_path):
    access = MemoryAccess(tmp_path / "ma.db")
    made = access.ask("ana", "pip", "m1")
    access.raise_to(made["id"], "josie", "ben")
    assert access.decide(made["id"], "ben", False)["status"] == DECLINED
    refused(404, access.may_see, made["id"], "ana")
    refused(400, access.ask, "ana", "pip", "", "")                  # which memory is needed
    refused(409, access.raise_to, access.ask("ana", "pip", "m2")["id"], "josie", "ben", "other")
    for n in range(9):                                              # with the m2 request: ten waiting
        access.ask("ana", "pip", f"x{n}")
    refused(429, access.ask, "ana", "pip", "one-too-many")


def test_a_memory_keeps_its_id_across_a_restart(tmp_path):
    first = UniversalMemorySystem(data_dir=tmp_path)
    first.store("pip", "Pip remembers the quiz night ended early.")
    mid = first.get_recent("pip", 5)[0]["memory_id"]
    assert mid == memory_id("Pip remembers the quiz night ended early.")
    again = UniversalMemorySystem(data_dir=tmp_path)
    again.load_from_db(tmp_path)
    assert again.find("pip", mid)["content"] == "Pip remembers the quiz night ended early."
    assert again.find("pip", "nope") is None and again.find("nobody", mid) is None
    assert "nobody" not in again._banks                               # looking never makes a bank

"""Automatic system security (modules/auto_security.py): what it notices in the security log, that it says each thing
once, and that it acts on no one.

The user, 2026-12-04: "there are two types of security. There's the automatic system security, and then there's
security like a moderator or a real person who is heading security".
"""
from __future__ import annotations

import asyncio

from modules.auto_security import (BURST_COUNT, FLAG, GUESS_ADDRESS_COUNT, GUESS_COUNT, SIGN_IN_FAILED, AutoSecurity,
                                   findings, words)


def row(action, actor, target, at, address="10.0.0.5", details=""):
    return {"action": action, "actor_id": actor, "target_id": target, "timestamp": at, "address": address,
            "details": details}


def test_a_burst_of_disciplinary_commands_is_noticed_and_ordinary_work_is_not():
    now = 1000.0
    burst = [row("MUTE", "mal", f"guest{i}", now - 30 + i) for i in range(BURST_COUNT)]
    found = findings(burst, now)
    assert [f["rule"] for f in found] == ["burst"] and found[0]["account"] == "mal" and found[0]["count"] == BURST_COUNT
    assert words(found[0]) == f"One account sent {BURST_COUNT} mutes, boots or other disciplinary commands in a minute."
    # one fewer, an old burst, someone muting themselves, and non-disciplinary work: nothing
    assert findings(burst[:-1], now) == []
    assert findings(burst, now + 120) == []
    assert findings([row("MUTE", "mal", "mal", now) for _ in range(BURST_COUNT)], now) == []
    assert findings([row("POSITION_GRANT", "josie", f"p{i}", now) for i in range(10)], now) == []
    assert findings([row("CADET_SWITCH", "cadet:Pip", "cam_a", now) for _ in range(20)], now) == []


def test_someone_guessing_at_sign_in_is_noticed_by_account_and_by_connection():
    now = 5000.0
    same_name = [row("SIGN_IN_FAILED", "someone", "Josie" if i % 2 else "josie", now - i) for i in range(GUESS_COUNT)]
    found = findings(same_name, now)
    assert [f["rule"] for f in found] == ["guessing_account"]
    assert words(found[0]) == f"Someone failed to sign in as josie {GUESS_COUNT} times in 10 minutes."
    spread = [row("SIGN_IN_FAILED", "someone", f"name{i}", now - i, address="10.9.9.9") for i in range(GUESS_ADDRESS_COUNT)]
    assert [f["rule"] for f in findings(spread, now)] == ["guessing_address"]
    assert findings(same_name[:-1], now) == []


def test_each_thing_is_said_once_written_in_the_log_and_nothing_is_done_to_anyone():
    log, told = [], []
    clock = [1000.0]

    def write(action, actor, target, details):
        log.insert(0, row(action, actor, target, clock[0], address="", details=details))

    async def tell(finding, text):
        told.append(text)

    for i in range(BURST_COUNT):
        write("MUTE", "mal", f"guest{i}", "")
    watch = AutoSecurity(lambda since, limit=None: list(log), write, tell, clock=lambda: clock[0])

    async def run():
        first = await watch.look()
        assert [f["rule"] for f in first] == ["burst"]
        flag = log[0]
        assert flag["action"] == FLAG and flag["actor_id"] == "system_security" and flag["target_id"] == "mal"
        assert "rule=burst key=mal count=6 window=60" == flag["details"]
        write("MUTE", "mal", "guest9", "")
        clock[0] += 10
        assert await watch.look() == []                     # still the same burst: not said again
        clock[0] += 120
        assert await watch.look() == []                     # over
        actions = {e["action"] for e in log}
        assert actions == {"MUTE", FLAG}                     # it wrote only its own flag: no boot, no mute, no ban

    asyncio.run(run())
    assert told == ["One account sent 6 mutes, boots or other disciplinary commands in a minute."]


def test_a_flood_of_lines_does_not_make_it_say_the_same_thing_again_and_again(tmp_path):
    """On the real security log. It used to read only the newest 1000 lines, so under a flood of failed sign-ins its
    own note that it had already said so scrolled out of sight within the ten minutes, and it told the host again on
    every look (review, 2026-12-13). It now reads everything in its longest window."""
    from modules import request_address
    from modules.governance import GovernanceEngine

    gov = GovernanceEngine(tmp_path)
    told = []

    async def tell(finding, text):
        told.append(finding["rule"])

    watch = AutoSecurity(gov.get_audit_log_since, gov._audit, tell)

    def flood(n):
        for i in range(n):
            with request_address.using(f"10.1.{i % 200}.{i % 7}"):
                gov._audit(SIGN_IN_FAILED, "someone", "josie", "")

    async def run():
        flood(GUESS_COUNT)
        assert "guessing_account" in [f["rule"] for f in await watch.look()]
        flood(1100)
        again = await watch.look()
        assert "guessing_account" not in [f["rule"] for f in again]
    asyncio.run(run())
    assert told.count("guessing_account") == 1

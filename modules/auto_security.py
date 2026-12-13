"""Automatic system security: the part of security that is the program itself, not a person.

The user, 2026-12-04 (handoffs/CRICKET_PLAN_2026-12-04.md, section 8): "Well, there are two types of security.
There's the automatic system security, and then there's security like a moderator or a real person who is heading
security". And on who hears of a problem: "that's a great question to elevate to security. And if security, and if
not security, Jeremy Cricket."

What it does today: it reads the security log every few seconds and notices two things a person would want to know
about at once. It writes what it noticed in the security log and tells security (or, with nobody on security duty,
Jeremy Cricket). It does nothing to anyone on its own: how much automatic security may do by itself is the user's
decision and is still open (the plan's section 7: "How much may automatic security do on its own?").

[C] What it watches, and the numbers (Claude's, for the user to change):
- One account sending many disciplinary commands in a short time (mutes, boots, bans, freezes, time-outs, takeovers,
  mixer mutes and solos): BURST_COUNT or more within BURST_SECONDS.
- Someone failing to sign in again and again: GUESS_COUNT failed sign-ins for one account name, or GUESS_ADDRESS_COUNT
  from one connection, within GUESS_SECONDS. The password is never written anywhere.
Each thing is said once per window, however long it goes on, so the log and the host line are not flooded.
"""
from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, Awaitable, Callable, Dict, Iterable, List, Optional

logger = logging.getLogger(__name__)

ACTOR = "system_security"
FLAG = "AUTO_SECURITY_FLAG"
SIGN_IN_FAILED = "SIGN_IN_FAILED"

DISCIPLINE = frozenset({"BAN", "MUTE", "FREEZE", "TIMEOUT", "POSSESS", "MIXER_MUTE", "MIXER_SOLO"})
BURST_COUNT, BURST_SECONDS = 6, 60
GUESS_COUNT, GUESS_ADDRESS_COUNT, GUESS_SECONDS = 5, 10, 600
EVERY_SECONDS = 5
LOG_DEPTH = 1000

RULE_WORDS = {
    "burst": "One account sent {count} mutes, boots or other disciplinary commands in {minutes}",
    "guessing_account": "Someone failed to sign in as {who} {count} times in {minutes}",
    "guessing_address": "One connection failed to sign in {count} times in {minutes}",
}


def _minutes(seconds: int) -> str:
    return "a minute" if seconds == 60 else f"{seconds // 60} minutes"


def _same(a: Any, b: Any) -> bool:
    return str(a or "").casefold() == str(b or "").casefold()


def _details(entry: Dict[str, Any]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for part in str(entry.get("details") or "").replace(",", " ").split():
        if "=" in part:
            key, _, value = part.partition("=")
            out[key] = value
    return out


def findings(entries: Iterable[Dict[str, Any]], now: float) -> List[Dict[str, Any]]:
    """What the log shows right now, before deciding whether it was already said."""
    entries = list(entries)
    found: List[Dict[str, Any]] = []
    since = now - BURST_SECONDS
    by_actor: Dict[str, List[Dict[str, Any]]] = {}
    for e in entries:
        if float(e.get("timestamp") or 0) >= since and str(e.get("action")) in DISCIPLINE \
                and e.get("target_id") and not _same(e.get("actor_id"), e.get("target_id")):
            by_actor.setdefault(str(e.get("actor_id") or "").casefold(), []).append(e)
    for key, rows in by_actor.items():
        if len(rows) >= BURST_COUNT:
            found.append({"rule": "burst", "key": key, "account": str(rows[0].get("actor_id")), "address": "",
                          "count": len(rows), "window": BURST_SECONDS,
                          "people": sorted({str(r.get("target_id")) for r in rows})})
    since = now - GUESS_SECONDS
    failed = [e for e in entries if str(e.get("action")) == SIGN_IN_FAILED and float(e.get("timestamp") or 0) >= since]
    by_name: Dict[str, List[Dict[str, Any]]] = {}
    by_address: Dict[str, List[Dict[str, Any]]] = {}
    for e in failed:
        by_name.setdefault(str(e.get("target_id") or "").casefold(), []).append(e)
        if e.get("address"):
            by_address.setdefault(str(e.get("address")), []).append(e)
    for key, rows in by_name.items():
        if key and len(rows) >= GUESS_COUNT:
            found.append({"rule": "guessing_account", "key": key, "account": str(rows[0].get("target_id")),
                          "address": "", "count": len(rows), "window": GUESS_SECONDS, "people": []})
    for key, rows in by_address.items():
        if len(rows) >= GUESS_ADDRESS_COUNT:
            found.append({"rule": "guessing_address", "key": key, "account": "", "address": key,
                          "count": len(rows), "window": GUESS_SECONDS, "people": []})
    return found


def words(finding: Dict[str, Any]) -> str:
    return RULE_WORDS[finding["rule"]].format(count=finding["count"], minutes=_minutes(finding["window"]),
                                              who=finding["account"]) + "."


class AutoSecurity:
    """Reads the log, writes what it noticed, and tells security or Jeremy Cricket. Never acts on anyone."""

    def __init__(self, read_log: Callable[[int], List[Dict[str, Any]]], write_log: Callable[[str, str, str, str], Any],
                 tell: Callable[[Dict[str, Any], str], Awaitable[None]], clock: Callable[[], float] = time.time):
        self.read_log, self.write_log, self.tell, self.clock = read_log, write_log, tell, clock
        self._task: Optional[asyncio.Task] = None
        self.last_error = ""

    def _already_said(self, entries: List[Dict[str, Any]], finding: Dict[str, Any], now: float) -> bool:
        since = now - finding["window"]
        for e in entries:
            if str(e.get("action")) == FLAG and float(e.get("timestamp") or 0) >= since:
                d = _details(e)
                if d.get("rule") == finding["rule"] and d.get("key") == finding["key"]:
                    return True
        return False

    async def look(self) -> List[Dict[str, Any]]:
        """One look at the log. Returns what was newly noticed."""
        now = self.clock()
        entries = self.read_log(LOG_DEPTH)
        said: List[Dict[str, Any]] = []
        for finding in findings(entries, now):
            if self._already_said(entries, finding, now):
                continue
            self.write_log(FLAG, ACTOR, finding["account"] or finding["address"],
                           f"rule={finding['rule']} key={finding['key']} count={finding['count']}"
                           f" window={finding['window']}")
            said.append(finding)
            try:
                await self.tell(finding, words(finding))
            except Exception:
                logger.exception("automatic security could not tell anyone")
        return said

    def start(self) -> None:
        if self._task is None or self._task.done():
            self._task = asyncio.get_running_loop().create_task(self._run())

    async def stop(self) -> None:
        task, self._task = self._task, None
        if task is not None:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    async def _run(self) -> None:
        while True:
            try:
                await self.look()
                self.last_error = ""
            except asyncio.CancelledError:
                raise
            except Exception as exc:                  # a bad look never stops the next one
                self.last_error = str(exc)[:200]
                logger.exception("automatic security look failed")
            await asyncio.sleep(EVERY_SECONDS)

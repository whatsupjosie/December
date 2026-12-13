"""Automatic system security: the part of security that is the program itself, not a person.

The user, 2026-12-04 (handoffs/CRICKET_PLAN_2026-12-04.md, section 8): "Well, there are two types of security.
There's the automatic system security, and then there's security like a moderator or a real person who is heading
security". And on who hears of a problem: "that's a great question to elevate to security. And if security, and if
not security, Jeremy Cricket."

It reads the security log every few seconds. What it notices about people it writes down and tells security (or, with
nobody on security duty, Jeremy Cricket), and it does nothing to anyone. The user, 2026-12-13: "let it act alone on
trouble with the system, not on trouble with people, and never let it do anything that can't be undone." So on trouble
with the system it also acts at once, through modules/security_holds.py, and every act is a hold a person lifts with
one press:
- A flood of failed sign-ins from one connection: sign-ins from that connection are held.
- An unknown source sending commands to the show's controls (refused, or with no sign-in from another computer):
  commands from that connection are held.
- Several connections trying the same control without permission: that control is locked (staff accounts and the
  owner still use it).
- A spam flood: the account's chat is slowed to one message every SLOW_SECONDS.
(A suspicious upload is quarantined where it arrives, in main.py's upload route.) The owner and this computer itself
(127.0.0.1) are never held, nor a connection the owner or a staff account signed in from.

[C] What it watches, and the numbers (Claude's, for the user to change):
- One account sending many disciplinary commands in a short time (mutes, boots, bans, freezes, time-outs, takeovers,
  mixer mutes and solos): BURST_COUNT or more within BURST_SECONDS.
- Someone failing to sign in again and again: GUESS_COUNT failed sign-ins for one account name, or GUESS_ADDRESS_COUNT
  from one connection, within GUESS_SECONDS. The password is never written anywhere.
- Holds: HOLD_SIGN_IN_COUNT failed sign-ins from one connection in GUESS_SECONDS; COMMAND_COUNT refused or unsigned
  control commands from one connection in COMMAND_SECONDS; TAMPER_ADDRESSES different connections on one control in
  COMMAND_SECONDS; FLOOD_COUNT refused floods from one account in FLOOD_SECONDS. Only what happened after a person
  lifted a hold counts towards putting it back.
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
CONTROL_REFUSED, CONTROL_UNSIGNED, CHAT_FLOOD_REFUSED = "CONTROL_REFUSED", "CONTROL_UNSIGNED", "CHAT_FLOOD_REFUSED"
INVESTIGATION_DECIDED = "INVESTIGATION_DECIDED"
HOLD_SIGN_IN_COUNT = GUESS_ADDRESS_COUNT
COMMAND_COUNT, COMMAND_SECONDS, TAMPER_ADDRESSES = 5, 60, 3
FLOOD_COUNT, FLOOD_SECONDS = 3, 60
PEOPLE_SECONDS = 600                # a decision or a flag older than this is not drafted after a restart
EVERY_SECONDS = 5
# Each look reads everything in its longest window, not a fixed number of lines: under a flood, a fixed number let its
# own "already said" line scroll out of sight. A ceiling keeps one look cheap even then.
WINDOW = max(BURST_SECONDS, GUESS_SECONDS, COMMAND_SECONDS, FLOOD_SECONDS, PEOPLE_SECONDS)
LOG_CEILING = 50_000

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


def acts(entries: Iterable[Dict[str, Any]], now: float,
         lifted: Callable[[str, str], float] = lambda kind, key: 0.0) -> List[Dict[str, Any]]:
    """What the log shows that automatic security acts on by itself: trouble with the system only."""
    entries = list(entries)
    out: List[Dict[str, Any]] = []

    def recent(action_names, window: int) -> List[Dict[str, Any]]:
        return [e for e in entries if str(e.get("action")) in action_names
                and float(e.get("timestamp") or 0) >= now - window]

    def grouped(rows, key_of) -> Dict[str, List[Dict[str, Any]]]:
        out_: Dict[str, List[Dict[str, Any]]] = {}
        for r in rows:
            k = key_of(r)
            if k:
                out_.setdefault(k, []).append(r)
        return out_

    def after_lift(rows, kind: str, key: str) -> List[Dict[str, Any]]:
        since = lifted(kind, key)
        return [r for r in rows if float(r.get("timestamp") or 0) > since]

    for address, rows in grouped(recent({SIGN_IN_FAILED}, GUESS_SECONDS), lambda r: str(r.get("address") or "")).items():
        rows = after_lift(rows, "sign_in", address)
        if len(rows) >= HOLD_SIGN_IN_COUNT:
            out.append({"kind": "sign_in", "key": address, "rule": "guessing_address", "count": len(rows),
                        "window": GUESS_SECONDS, "who": ""})
    commands = recent({CONTROL_REFUSED, CONTROL_UNSIGNED}, COMMAND_SECONDS)
    for address, rows in grouped(commands, lambda r: str(r.get("address") or "")).items():
        rows = after_lift(rows, "commands", address)
        if len(rows) >= COMMAND_COUNT:
            out.append({"kind": "commands", "key": address, "rule": "unknown_commands", "count": len(rows),
                        "window": COMMAND_SECONDS, "who": ""})
    for control, rows in grouped(commands, lambda r: str(r.get("target_id") or "")).items():
        rows = after_lift(rows, "control", control)
        addresses = {str(r.get("address") or "") for r in rows} - {""}
        if len(addresses) >= TAMPER_ADDRESSES:
            out.append({"kind": "control", "key": control, "rule": "tampered_control", "count": len(addresses),
                        "window": COMMAND_SECONDS, "who": ""})
    for account, rows in grouped(recent({CHAT_FLOOD_REFUSED}, FLOOD_SECONDS),
                                 lambda r: str(r.get("actor_id") or "").casefold()).items():
        rows = after_lift(rows, "slow", account)
        if len(rows) >= FLOOD_COUNT:
            out.append({"kind": "slow", "key": account, "rule": "chat_flood", "count": len(rows),
                        "window": FLOOD_SECONDS, "who": str(rows[0].get("actor_id"))})
    return out


def act_words(act: Dict[str, Any]) -> str:
    from .security_holds import SLOW_SECONDS, control_words
    span = _minutes(act["window"])
    said = {
        "sign_in": f"Automatic security is holding sign-ins from one connection after {act['count']} failed attempts"
                   f" in {span}.",
        "commands": f"Automatic security is holding commands from one connection that sent {act['count']} commands to"
                    f" the show's controls without permission in {span}.",
        "control": f"Automatic security has locked {control_words(act['key'])} after {act['count']} different"
                   f" connections tried to use it without permission in {span}. Staff and the owner can still use it.",
        "slow": f"Automatic security has slowed {act['who']}'s chat to one message every {SLOW_SECONDS} seconds after a"
                f" spam flood.",
    }[act["kind"]]
    return said + " A person can undo it with one press on the Positions page."


def people_anchors(entries: Iterable[Dict[str, Any]], now: float) -> List[Dict[str, Any]]:
    """Log lines about people that get a drafted next step for the host: an investigation that a person decided was
    "on purpose", with the account it traced to. Only after a person has decided that, because whether someone meant
    it is never automatic security's to decide. (A burst of disciplinary commands is only told: whoever can send one
    is staff or holds a position, and automatic security drafts nothing against them.) The host decides; nothing
    here acts."""
    out = []
    for e in entries:
        if float(e.get("timestamp") or 0) < now - PEOPLE_SECONDS:
            continue
        d = _details(e)
        if str(e.get("action")) == INVESTIGATION_DECIDED and d.get("outcome") == "on_purpose" and e.get("target_id"):
            out.append({"anchor": e, "target": str(e["target_id"]), "why": "investigation"})
    return out


def words(finding: Dict[str, Any]) -> str:
    return RULE_WORDS[finding["rule"]].format(count=finding["count"], minutes=_minutes(finding["window"]),
                                              who=finding["account"]) + "."


class AutoSecurity:
    """Reads the log, writes what it noticed, and tells security or Jeremy Cricket. Holds trouble with the system (each
    hold undone with one press); drafts the next step for trouble with people and leaves it to the host."""

    def __init__(self, read_log: Callable[..., List[Dict[str, Any]]], write_log: Callable[[str, str, str, str], Any],
                 tell: Callable[[Dict[str, Any], str], Awaitable[None]], clock: Callable[[], float] = time.time, *,
                 holds: Any = None, protected: Optional[Callable[[str], Awaitable[bool]]] = None,
                 consider: Optional[Callable[[Dict[str, Any]], Awaitable[None]]] = None):
        self.read_log, self.write_log, self.tell, self.clock = read_log, write_log, tell, clock
        self.holds, self.protected, self.consider = holds, protected, consider
        self._task: Optional[asyncio.Task] = None
        self.last_error = ""

    def _read(self, now: float) -> List[Dict[str, Any]]:
        """``read_log(since, limit)``: every security-log line since then (modules/governance.get_audit_log_since)."""
        return self.read_log(now - WINDOW, LOG_CEILING)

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
        entries = self._read(now)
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
        if self.holds is not None:
            said.extend(await self._act(entries, now))
        if self.consider is not None:
            for found in people_anchors(self._read(now) if said else entries, now):
                try:
                    await self.consider(found)
                except Exception:
                    logger.exception("automatic security could not draft a next step")
        return said

    async def _act(self, entries: List[Dict[str, Any]], now: float) -> List[Dict[str, Any]]:
        """Trouble with the system: hold it at once. Never this computer, a trusted connection or a protected account."""
        done: List[Dict[str, Any]] = []
        for act in acts(entries, now, self.holds.last_lifted):
            if act["kind"] in ("sign_in", "commands") and self.holds.trusted(act["key"]):
                continue
            if act["kind"] == "slow" and self.protected is not None and await self.protected(act["who"]):
                continue
            said = act_words(act)
            held = self.holds.hold(act["kind"], act["key"], act["rule"], said, f"count={act['count']}")
            if not held.get("new"):
                continue
            done.append(dict(act, hold=held["id"]))
            try:
                await self.tell(dict(act, hold=held["id"], acted=True), said)
            except Exception:
                logger.exception("automatic security could not tell anyone")
        return done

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

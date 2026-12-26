"""HTTP side of positions (modules/positions.py), boot notices and reading the security log.

Only the owner opens sessions and gives or takes back positions. The signed-in account from the server-verified token
decides every answer; nothing the page claims about itself is trusted.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Dict, List

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from . import security_log
from .positions import AUTHORITIES, HOUSE, POSITION_NAMES, PRESETS, PositionError, Positions
from .route_security import current_identity

PRESENT_FOR = 90.0          # a signed-in page asks every few seconds; after this long without it, the person is away
LOG_DEPTH = 1000


class Presence:
    """Who has a signed-in page open right now."""

    def __init__(self, clock: Callable[[], float] = time.time, also: Callable[[str], bool] = lambda _u: False) -> None:
        self.clock, self.also = clock, also
        self._seen: Dict[str, float] = {}

    def touch(self, user: str) -> None:
        self._seen[str(user).casefold()] = self.clock()

    def present(self, user: str) -> bool:
        seen = self._seen.get(str(user).casefold())
        return (seen is not None and self.clock() - seen <= PRESENT_FOR) or self.also(user)


@dataclass
class PositionsHost:
    people: Callable[[], Awaitable[List[Dict[str, str]]]]     # [{"user", "name", "role"}]
    inside: Callable[[], List[Dict[str, str]]]                # people in the world now: [{"user", "name"}]
    lift: Callable[[Dict[str, Any], str, str], Awaitable[None]]   # governance's own undo, with its rules
    read_log: Callable[[int], List[Dict[str, Any]]]
    write_log: Callable[[str, str, Any, str], None]
    verify_log: Callable[[], Dict[str, Any]]
    barred: Callable[[str], bool]
    changed: Callable[[], Awaitable[None]]
    muted: Callable[[str], bool]
    standing: Callable[[], List[Dict[str, str]]]              # everyone out now: [{"user", "kind", "reason", "by"}]
    role_of: Callable[[str], Awaitable[str]]
    held: Callable[[str], Any]                                # their running stay in the waiting room, or None
    bring_back: Callable[[Dict[str, Any], str], Awaitable[None]]   # ends it, with the waiting room's own rules
    talks: Callable[[Dict[str, Any]], Awaitable[List[Dict[str, Any]]]]   # the talking-tos this person may see to
    appoint_talk: Callable[[Dict[str, Any], str, str], Awaitable[None]]  # (identity, target, appointee)
    decide_talk: Callable[[Dict[str, Any], str, str], Awaitable[None]]   # (identity, target, outcome)
    frozen: Callable[[str], bool] = lambda _user: False      # frozen by staff right now
    chat_banned: Callable[[str], bool] = lambda _user: False  # out of text chat until lifted
    chat_bans: Callable[[], List[Dict[str, Any]]] = lambda: []   # everyone out of chat now: [{"user", "by", "reason"}]
    muted_by: Callable[[str], Any] = lambda _user: None      # who muted them, while it stands
    session_closed: Callable[[str], Awaitable[bool]] | None = None


def create_positions_router(positions: Positions, presence: Presence, host: PositionsHost) -> APIRouter:
    router = APIRouter(prefix="/api/positions", tags=["positions"])

    def person(identity: Dict[str, Any] = Depends(current_identity)) -> Dict[str, Any]:
        if not identity.get("authenticated"):
            raise HTTPException(403, "Sign in first.")
        if host.barred(identity["user_id"]):
            raise HTTPException(403, "You can't do that from here.")
        presence.touch(identity["user_id"])
        return identity

    def owner(identity: Dict[str, Any] = Depends(person)) -> Dict[str, Any]:
        if identity.get("role") != "owner":
            raise HTTPException(403, "Only the owner of this PubCast copy gives out positions.")
        return identity

    async def body_of(request: Request) -> Dict[str, Any]:
        try:
            body = await request.json()
        except ValueError:
            raise HTTPException(400, "body must be JSON") from None
        if not isinstance(body, dict):
            raise HTTPException(400, "body must be an object")
        return body

    def refused(exc: PositionError) -> HTTPException:
        return HTTPException(exc.status, exc.message)

    @router.get("/me")
    async def me(identity: Dict[str, Any] = Depends(person)):
        user, role = identity["user_id"], identity.get("role")
        held = positions.held(user)
        can = positions.authorities(user, role)
        inside = []
        if {"boot", "ban", "ban_day", "mute", "waiting_room", "chat_ban"} & can:
            for p in host.inside():
                if p["user"].casefold() != user.casefold():
                    stay = host.held(p["user"]) or {}
                    muter = host.muted_by(p["user"]) if host.muted(p["user"]) else None
                    inside.append(dict(p, muted=host.muted(p["user"]), waiting_until=stay.get("until", 0),
                                       chat_banned=host.chat_banned(p["user"]),
                                       owners_mute=bool(muter and role != "owner" and await host.role_of(str(muter)) == "owner"),
                                       waiting_kind=(stay.get("kind") or "hold") if stay else "",
                                       record=positions.warnings_today(p["user"]),
                                       system_warnings=positions.system_warnings_today(p["user"]),
                                       frozen=host.frozen(p["user"]),
                                       may_escalate=positions.ladder_refusal(user, role, p["user"]) is None))
        mine = {p["user"].casefold(): p["name"] for p in await host.people()}
        out = []
        if "unban" in can:
            for ban in host.standing():
                owners = role != "owner" and await host.role_of(ban["by"]) == "owner"
                out.append(dict(ban, name=mine.get(ban["user"].casefold(), ban["user"]),
                                by_name=mine.get(ban["by"].casefold(), ban["by"]), owners_decision=owners))
        chat_out = []
        if "chat_ban" in can:
            for ban in host.chat_bans():
                owners = role != "owner" and await host.role_of(ban["by"]) == "owner"
                chat_out.append(dict(ban, name=mine.get(ban["user"].casefold(), ban["user"]),
                                     by_name=mine.get(ban["by"].casefold(), ban["by"]), owners_decision=owners))
        return {"ok": True, "owner": role == "owner", "authorities": sorted(can), "chat_out": chat_out,
                "positions": [{"position": POSITION_NAMES[h["position"]], "session": h["session"], "saved": h["saved"]} for h in held],
                "notices": [dict(n, target_name=mine.get(n["target"].casefold(), n["target"]),
                                 by_name=mine.get(n["by"].casefold(), n["by"])) for n in positions.notices_for(user, role)],
                "inside": inside, "out": out, "talks": await host.talks(identity),
                "recording_switches": positions.recording_switches(user, role),
                "may_admit": role in ("mod", "admin", "owner")}     # the older waiting room is not delegable yet

    # Josie, 2026-12-13: guests "should be blocked from recording" unless the host lifts that ban for everyone.
    @router.get("/recording")
    async def recording(room: str = Query("", max_length=80), identity: Dict[str, Any] = Depends(person)):
        """May the person asking record on their own device in `room`? Every studio page that records asks first."""
        answer = positions.may_record(identity["user_id"], identity.get("role"), room.strip())
        answer["may_switch"] = positions.may_switch_recording(identity["user_id"], identity.get("role"),
                                                              answer["session_id"])
        return dict(answer, ok=True)

    @router.post("/recording")
    async def switch_recording(request: Request, identity: Dict[str, Any] = Depends(person)):
        """The host lets everyone record (anyone: true), or puts the ban on guests back (false). session_id "" is the
        owner's own switch for anywhere no open session covers."""
        body = await body_of(request)
        session_id = body.get("session_id", HOUSE)
        if not isinstance(session_id, str):
            raise HTTPException(400, "session_id must be text.")
        try:
            out = positions.set_anyone_records(session_id, body.get("anyone"), identity["user_id"], identity.get("role"))
        except PositionError as exc:
            raise refused(exc) from None
        await host.changed()
        return dict(out, ok=True)

    @router.get("")
    async def everything(identity: Dict[str, Any] = Depends(owner)):
        return {"ok": True, "sessions": positions.sessions(open_only=False)[:50], "assignments": positions.assignments(),
                "saved": positions.saved(), "holdings": positions.holdings(), "people": await host.people(),
                "positions": [{"id": k, "name": POSITION_NAMES[k], "authorities": sorted(v)} for k, v in PRESETS.items()],
                "authorities": AUTHORITIES, "house_records": positions.house_records()}

    async def known(user: Any) -> str:
        people = await host.people()
        for p in people:
            if isinstance(user, str) and p["user"].casefold() == user.strip().casefold():
                if p["role"] == "owner":
                    raise HTTPException(400, "The owner already holds every position.")
                return p["user"]
        raise HTTPException(404, "There is nobody with that account here yet.")

    @router.post("/sessions", status_code=201)
    async def open_session(request: Request, identity: Dict[str, Any] = Depends(owner)):
        body = await body_of(request)
        try:
            made = positions.open_session(body.get("name"), body.get("kind"), body.get("rooms"), identity["user_id"])
        except PositionError as exc:
            raise refused(exc) from None
        await host.changed()
        return {"ok": True, "session": made}

    @router.post("/sessions/{session_id}/close")
    async def close_session(session_id: str, identity: Dict[str, Any] = Depends(owner)):
        try:
            positions.close_session(session_id, identity["user_id"])
        except PositionError as exc:
            raise refused(exc) from None
        result = {"ok": True}
        if host.session_closed is not None:
            verified = await host.session_closed(session_id)
            result["cricket_cleanup"] = "verified" if verified else "pending"
        await host.changed()
        return result

    @router.post("/sessions/{session_id}/grants", status_code=201)
    async def grant(session_id: str, request: Request, identity: Dict[str, Any] = Depends(owner)):
        body = await body_of(request)
        user = await known(body.get("user"))
        try:
            grant_id = positions.grant(session_id, user, body.get("position"), body.get("extras"), identity["user_id"])
        except PositionError as exc:
            raise refused(exc) from None
        await host.changed()
        return {"ok": True, "id": grant_id}

    @router.post("/grants/{grant_id}/revoke")
    async def revoke(grant_id: str, identity: Dict[str, Any] = Depends(owner)):
        try:
            positions.revoke(grant_id, identity["user_id"])
        except PositionError as exc:
            raise refused(exc) from None
        await host.changed()
        return {"ok": True}

    @router.post("/saved", status_code=201)
    async def save(request: Request, identity: Dict[str, Any] = Depends(owner)):
        body = await body_of(request)
        user = await known(body.get("user"))
        try:
            saved_id = positions.save_assignment(user, body.get("position"), body.get("extras"), body.get("sessions"),
                                                 identity["user_id"])
        except PositionError as exc:
            raise refused(exc) from None
        await host.changed()
        return {"ok": True, "id": saved_id}

    @router.post("/saved/{saved_id}/remove")
    async def remove_saved(saved_id: str, identity: Dict[str, Any] = Depends(owner)):
        try:
            positions.remove_saved(saved_id, identity["user_id"])
        except PositionError as exc:
            raise refused(exc) from None
        await host.changed()
        return {"ok": True}

    def my_notice(notice_id: str, identity: Dict[str, Any]) -> Dict[str, Any]:
        user, role = identity["user_id"], identity.get("role")
        try:
            note = positions.notice(notice_id)
        except PositionError as exc:
            raise refused(exc) from None
        if role != "owner" and (not positions.hears_of_boots(user) or note["target"].casefold() == user.casefold()):
            raise HTTPException(404, "There is no such notice.")
        return note

    @router.post("/notices/{notice_id}/seen")
    async def seen(notice_id: str, identity: Dict[str, Any] = Depends(person)):
        my_notice(notice_id, identity)
        positions.mark_seen(notice_id, identity["user_id"])
        return {"ok": True}

    @router.post("/talks/{target}/appoint")
    async def appoint(target: str, request: Request, identity: Dict[str, Any] = Depends(person)):
        body = await body_of(request)
        user = await known(body.get("appointee"))
        try:
            await host.appoint_talk(identity, target, user)
        except PositionError as exc:
            raise refused(exc) from None
        await host.changed()
        return {"ok": True}

    @router.post("/talks/{target}/decide")
    async def decide(target: str, request: Request, identity: Dict[str, Any] = Depends(person)):
        body = await body_of(request)
        outcome = body.get("outcome")
        if outcome not in ("glitch", "last_warning", "let_go"):
            raise HTTPException(400, "outcome must be glitch, last_warning or let_go")
        await host.decide_talk(identity, target, outcome)
        await host.changed()
        return {"ok": True}

    @router.post("/notices/{notice_id}/undo")
    async def undo(notice_id: str, identity: Dict[str, Any] = Depends(person)):
        note = my_notice(notice_id, identity)
        if note["kind"] == "talking":
            raise HTTPException(409, "A talking-to ends when they are let in or let go.")
        waiting = note["kind"] == "waiting"
        if not positions.can(identity["user_id"], identity.get("role"), "waiting_room" if waiting else "unban"):
            raise HTTPException(403, "Your position can't let people back in. Ask the owner.")
        if waiting:
            await host.bring_back(identity, note["target"])
        else:
            await host.lift(identity, note["target"], identity["user_id"])
        await host.changed()
        return {"ok": True}

    @router.get("/log")
    async def log(related_to: int | None = Query(None, ge=1), limit: int = Query(100, ge=1, le=500),
                  identity: Dict[str, Any] = Depends(person)):
        user, role = identity["user_id"], identity.get("role")
        is_owner = role == "owner"
        may_read = is_owner or positions.can(user, role, "read_log")
        entries = security_log.visible(host.read_log(LOG_DEPTH), user, is_owner, may_read)
        if related_to is not None:
            entries = security_log.related(entries, related_to)
        else:
            entries = entries[:limit]
        if may_read:                                          # who looked is itself recorded
            host.write_log(security_log.READ_ACTION, user, None,
                           f"entries={len(entries)}" + (f" related_to={related_to}" if related_to else ""))
        out: Dict[str, Any] = {"ok": True, "whole_log": may_read, "entries": [
            {k: e.get(k) for k in ("log_id", "timestamp", "action", "actor_id", "target_id", "details", "why")
             + (("address",) if may_read else ()) if k in e}
            for e in entries[:500]]}
        if is_owner:
            out["intact"] = host.verify_log()
        return out

    return router


__all__ = ["create_positions_router", "PositionsHost", "Presence", "PRESENT_FOR"]

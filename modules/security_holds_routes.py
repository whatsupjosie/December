"""Routes for what automatic security did and drafted (modules/security_holds.py), under /api/security.

- GET  /api/security/holds                 what it is holding and what it held before, with who lifted it
- POST /api/security/holds/{id}/lift       the one press that undoes a hold
- GET  /api/security/suggestions           what it drafted for the host, with the related events
- POST /api/security/suggestions/{id}/send the host's one press: send the drafted warning
- POST /api/security/suggestions/{id}/set-aside   the host decides not to
- GET  /api/security/rooms                 per room, what it may do when nobody is on duty
- POST /api/security/rooms                 the owner's choice for one room

Who: holds and drafts are for the owner, staff accounts and anyone whose position answers security or may send
warnings. The per-room choice is the owner's alone.
"""
from __future__ import annotations

from typing import Any, Awaitable, Callable, Dict, List

from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel

from .security_holds import ROOM_CHOICE_WORDS, ROOM_CHOICES, SecurityHolds


class RoomChoice(BaseModel):
    room: str
    choice: str


def create_security_holds_router(holds: SecurityHolds, current_identity, *,
                                 may_lift: Callable[[Dict[str, Any]], bool],
                                 may_warn: Callable[[Dict[str, Any]], bool],
                                 related: Callable[[Dict[str, Any]], List[Dict[str, Any]]],
                                 send: Callable[[Dict[str, Any], Dict[str, Any]], Awaitable[Dict[str, Any]]],
                                 lifted: Callable[[Dict[str, Any], Dict[str, Any]], Awaitable[None]],
                                 rooms: Callable[[], Dict[str, str]],
                                 on_change: Callable[[], Awaitable[None]]) -> APIRouter:
    router = APIRouter(prefix="/api/security", tags=["Automatic security"])

    def signed_in(identity: Dict[str, Any]) -> str:
        if not identity.get("authenticated"):
            raise HTTPException(401, "Sign in first.")
        return str(identity["user_id"])

    def may_see(identity: Dict[str, Any]) -> bool:
        return may_lift(identity) or may_warn(identity)

    @router.get("/holds")
    async def list_holds(identity: Dict[str, Any] = Depends(current_identity)):
        signed_in(identity)
        if not may_see(identity):
            raise HTTPException(403, "Only the owner, staff and security see what automatic security is holding.")
        return {"holds": holds.all(), "may_lift": may_lift(identity)}

    @router.post("/holds/{hold_id}/lift")
    async def lift_hold(hold_id: str, identity: Dict[str, Any] = Depends(current_identity)):
        by = signed_in(identity)
        if not may_lift(identity):
            raise HTTPException(403, "Only the owner, staff and security undo what automatic security did.")
        try:
            done = holds.lift(hold_id, by)
        except KeyError:
            raise HTTPException(404, "There is no such hold.") from None
        if done.get("new"):
            await lifted(done, identity)
            await on_change()
        return {"ok": True, "hold": done}

    @router.get("/suggestions")
    async def list_suggestions(identity: Dict[str, Any] = Depends(current_identity)):
        signed_in(identity)
        if not may_see(identity):
            raise HTTPException(403, "Only the owner, staff and whoever may send warnings see these.")
        out = []
        for s in holds.suggestions():
            out.append(dict(s, related=related(s) if s["status"] == "open" else []))
        return {"suggestions": out, "may_send": may_warn(identity)}

    @router.post("/suggestions/{sid}/send")
    async def send_suggestion(sid: str, identity: Dict[str, Any] = Depends(current_identity)):
        signed_in(identity)
        if not may_warn(identity):
            raise HTTPException(403, "Only the host, staff and the owner send warnings.")
        try:
            found = holds.suggestion(sid)
        except KeyError:
            raise HTTPException(404, "There is no such draft.") from None
        if found["status"] != "open":
            raise HTTPException(409, "That draft was already decided.")
        if not found["level"]:
            raise HTTPException(409, "There is no warning to send: the next step is the host's to take.")
        result = await send(found, identity)
        await on_change()
        return dict(result, ok=True)

    @router.post("/suggestions/{sid}/set-aside")
    async def set_aside(sid: str, identity: Dict[str, Any] = Depends(current_identity)):
        by = signed_in(identity)
        if not may_warn(identity):
            raise HTTPException(403, "Only the host, staff and the owner decide these.")
        try:
            done = holds.decide(sid, "set_aside", by)
        except KeyError:
            raise HTTPException(404, "There is no such draft.") from None
        if not done["changed"]:
            raise HTTPException(409, "That draft was already decided.")
        holds.log("AUTO_SECURITY_SET_ASIDE", by, done["target"], f"suggestion={sid}")
        await on_change()
        return {"ok": True}

    @router.get("/rooms")
    async def list_rooms(identity: Dict[str, Any] = Depends(current_identity)):
        signed_in(identity)
        if not may_see(identity):
            raise HTTPException(403, "Only the owner, staff and security see this.")
        chosen = holds.room_choices()
        names = rooms()
        return {"rooms": [{"room": r, "name": n, "choice": chosen.get(r, "")} for r, n in names.items()],
                "choices": [{"choice": c, "words": ROOM_CHOICE_WORDS[c]} for c in ROOM_CHOICES],
                "may_choose": identity.get("role") == "owner"}

    @router.post("/rooms")
    async def choose_room(body: RoomChoice = Body(...), identity: Dict[str, Any] = Depends(current_identity)):
        by = signed_in(identity)
        if identity.get("role") != "owner":
            raise HTTPException(403, "Only the owner chooses what automatic security may do in a room.")
        if body.room not in rooms():
            raise HTTPException(404, "There is no such room.")
        if body.choice not in ROOM_CHOICES:
            raise HTTPException(400, "Choose notice or warnings.")
        holds.set_room_choice(body.room, body.choice, by)
        await on_change()
        return {"ok": True}

    return router

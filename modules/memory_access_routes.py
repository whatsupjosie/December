"""The web side of asking to see one memory (modules/memory_access.py has the rules and the user's words).

POST /api/memory/access                 ask to see one memory: {character, memory (its id, if known), why}
GET  /api/memory/access                 your requests, the ones waiting on your answer, and (Jeremy's reader) the ones
                                        waiting to be raised
POST /api/memory/access/{id}/raise      Jeremy raises it to the person the memory belongs to: {person, memory}
POST /api/memory/access/{id}/decide     that person answers: {allow: true or false}
GET  /api/memory/access/{id}/memory     the asker reads the one memory, once it is allowed
"""
from __future__ import annotations

from typing import Any, Awaitable, Callable, Dict

from fastapi import APIRouter, Depends, HTTPException, Request

from .memory_access import MemoryAccess, MemoryAccessError
from .route_security import current_identity


def create_memory_access_router(access: MemoryAccess, memory: Callable[[], Any],
                                may_read: Callable[[Dict[str, Any], str], bool],
                                jeremy_reader: Callable[[Dict[str, Any]], bool],
                                account_exists: Callable[[str], Awaitable[bool]],
                                intake: Any = None) -> APIRouter:
    """``memory()`` is the running memory system (modules/universal_memory_system.py); ``may_read`` says who reads a
    character's memories directly (modules/memory_routes.may_read); ``jeremy_reader`` is whoever reads Jeremy's intake
    (the owner for now); ``intake`` is Jeremy's intake (modules/jeremy_queue.JeremyIntake)."""
    router = APIRouter(prefix="/api/memory/access", tags=["memory"])

    def person(identity: Dict[str, Any]) -> str:
        if not identity.get("authenticated"):
            raise HTTPException(403, "Sign in first.")
        return identity["user_id"]

    async def body_of(request: Request) -> Dict[str, Any]:
        try:
            body = await request.json()
        except ValueError:
            raise HTTPException(400, "body must be JSON") from None
        if not isinstance(body, dict):
            raise HTTPException(400, "body must be an object")
        return body

    def system():
        found = memory()
        if found is None:
            raise HTTPException(503, "The memory system is not running.")
        return found

    def refused(exc: MemoryAccessError):
        return HTTPException(exc.status, exc.message)

    @router.post("")
    async def ask(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
        user = person(identity)
        body = await body_of(request)
        character, wanted = str(body.get("character") or "").strip(), str(body.get("memory") or "").strip()
        if may_read(identity, character):
            raise HTTPException(409, "You can read that character's memories already.")
        # No check here that the memory exists: ids are made from a memory's own words, so a refusal for a made-up id
        # would let anyone test a guessed sentence. Jeremy finds out when he settles which memory it is (raise).
        try:
            made = access.ask(user, character, wanted, body.get("why") or "")
        except MemoryAccessError as exc:
            raise refused(exc) from None
        if made["new"] and intake is not None:
            # Jeremy Cricket raises it to Jeremy: who asked and which memory, never the memory's words
            item = intake.raise_item("jeremy_cricket", f"memory request {made['id']}", "small",
                                     f"Someone asked to see one of {character}'s memories. Name the person it belongs "
                                     f"to and raise it to them; only their yes opens it.")
            access.attach_intake(made["id"], item["id"])
            made = dict(access.get(made["id"]), new=True)
        return {"ok": True, "request": made,
                "told": "Jeremy Cricket passed your request to Jeremy. The person the memory belongs to decides."}

    @router.get("")
    async def overview(identity: Dict[str, Any] = Depends(current_identity)):
        user = person(identity)
        out: Dict[str, Any] = {"ok": True, "mine": access.mine(user), "to_decide": [], "to_raise": None}
        mem = memory()
        for item in access.to_decide(user):
            # the person deciding sees the memory that is theirs to open or keep closed
            found = mem.find(item["character"], item["memory"]) if mem is not None else None
            out["to_decide"].append(dict(item, content=(found or {}).get("content", "")))
        if jeremy_reader(identity):
            out["to_raise"] = access.to_raise()
        return out

    @router.post("/{request_id}/raise")
    async def raise_it(request_id: str, request: Request, identity: Dict[str, Any] = Depends(current_identity)):
        user = person(identity)
        if not jeremy_reader(identity):
            raise HTTPException(403, "Only Jeremy raises these.")
        body = await body_of(request)
        to = str(body.get("person") or "").strip()
        if not to or not await account_exists(to):
            raise HTTPException(404, "There is nobody with that account here yet.")
        asked = access.get(request_id)
        settled = str(body.get("memory") or "").strip() or (asked or {}).get("memory", "")
        if asked is not None and settled and system().find(asked["character"], settled) is None:
            raise HTTPException(404, "There is no such memory.")
        try:
            made = access.raise_to(request_id, user, to, settled)
        except MemoryAccessError as exc:
            raise refused(exc) from None
        if intake is not None and made["intake_id"]:
            try:
                intake.done(made["intake_id"], user, f"Raised to {to}.")
            except Exception:
                pass                                              # the request itself is raised either way
        return {"ok": True, "request": made}

    @router.post("/{request_id}/decide")
    async def decide(request_id: str, request: Request, identity: Dict[str, Any] = Depends(current_identity)):
        user = person(identity)
        body = await body_of(request)
        if not isinstance(body.get("allow"), bool):
            raise HTTPException(400, "Say allow: true or false.")
        try:
            return {"ok": True, "request": access.decide(request_id, user, body["allow"])}
        except MemoryAccessError as exc:
            raise refused(exc) from None

    @router.get("/{request_id}/memory")
    async def read_one(request_id: str, identity: Dict[str, Any] = Depends(current_identity)):
        user = person(identity)
        try:
            granted = access.may_see(request_id, user)
        except MemoryAccessError as exc:
            raise refused(exc) from None
        found = system().find(granted["character"], granted["memory"])
        if found is None:
            raise HTTPException(404, "That memory is no longer kept.")
        access.opened(request_id, user)
        return {"ok": True, "character": granted["character"], "memory": found}

    return router


__all__ = ["create_memory_access_router"]

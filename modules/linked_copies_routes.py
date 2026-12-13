"""Routes for linked copies (modules/linked_copies.py), under /api/linked-copies.

The owner makes, joins and ends links. Whoever may boot on this copy sees which copies are linked and can boot someone
here and on every linked copy with one press. The /remote routes are for the other copy only: they carry no sign-in,
only the link's signature.
"""
from __future__ import annotations

import json
from typing import Any, Awaitable, Callable, Dict

from fastapi import APIRouter, Depends, HTTPException, Request

from .linked_copies import LinkError, LinkedCopies

MAX_BODY = 4096


def _plain(request: Request) -> str:
    return f"{request.url.scheme}://{request.url.netloc}"


def create_linked_copies_router(links: LinkedCopies, current_identity, *,
                                may_boot: Callable[[Dict[str, Any]], Awaitable[bool]],
                                boot_here: Callable[[Dict[str, Any], str, str], Awaitable[None]],
                                boot_from_link: Callable[[Any, str, str, str], Awaitable[None]],
                                tell: Callable[[str], Awaitable[None]]) -> APIRouter:
    router = APIRouter(prefix="/api/linked-copies", tags=["Linked copies"])

    def owner_only(identity: Dict[str, Any]) -> str:
        if not identity.get("authenticated") or identity.get("role") != "owner":
            raise HTTPException(403, "Only the owner links this copy to another.")
        return str(identity["user_id"])

    async def body_of(request: Request) -> Dict[str, Any]:
        raw = await request.body()
        if len(raw) > MAX_BODY:
            raise HTTPException(413, "Too long.")
        try:
            out = json.loads(raw or b"{}")
        except ValueError:
            raise HTTPException(400, "That wasn't JSON.") from None
        if not isinstance(out, dict):
            raise HTTPException(400, "That wasn't JSON.")
        return out

    def failed(exc: LinkError) -> HTTPException:
        return HTTPException(exc.status, exc.message)

    @router.get("")
    async def list_links(identity: Dict[str, Any] = Depends(current_identity)):
        owner = bool(identity.get("authenticated")) and identity.get("role") == "owner"
        booter = bool(identity.get("authenticated")) and await may_boot(identity)
        if not owner and not booter:
            raise HTTPException(403, "Only the owner, and whoever may boot people here, see the linked copies.")
        shown = links.all()
        if not owner:          # a security person sees which copies a boot reaches, not codes or addresses
            shown = [{"id": s["id"], "name": s["name"], "state": s["state"]} for s in shown if s["state"] == "linked"]
        return {"links": shown, "may_link": owner, "may_boot": booter}

    @router.post("/offer", status_code=201)
    async def offer(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
        by = owner_only(identity)
        body = await body_of(request)
        try:
            return links.offer(body.get("name", ""), body.get("address") or _plain(request), by)
        except LinkError as exc:
            raise failed(exc) from None

    @router.post("/join", status_code=201)
    async def join(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
        by = owner_only(identity)
        body = await body_of(request)
        try:
            made = await links.join(body.get("code", ""), body.get("name", ""), body.get("address") or _plain(request), by)
        except LinkError as exc:
            raise failed(exc) from None
        await tell(f"This copy is now linked to {made['link']['name']}. A boot from security there can reach this "
                   "copy too, if this copy's owner has given that person the power to boot here.")
        return made

    @router.delete("/{link_id}")
    async def end(link_id: str, identity: Dict[str, Any] = Depends(current_identity)):
        by = owner_only(identity)
        try:
            out = await links.end(link_id, by)
        except LinkError as exc:
            raise failed(exc) from None
        return out

    @router.post("/boot")
    async def boot(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
        if not identity.get("authenticated") or not await may_boot(identity):
            raise HTTPException(403, "Only someone who may boot people here can do that.")
        body = await body_of(request)
        target = " ".join(str(body.get("user_id") or "").split())[:128]
        reason = " ".join(str(body.get("reason") or "").split())[:300]
        if not target:
            raise HTTPException(400, "Whose account? Type their account name.")
        by = str(identity["user_id"])
        await boot_here(identity, target, reason)          # this copy's own rules first: if it can't happen here, stop
        copies = await links.boot_everywhere(by, target, reason)
        reached = sum(1 for c in copies if c["result"] == "booted")
        links.log("LINKED_BOOT", by, target, f"copies={len(copies)} booted={reached}")
        await tell(f"{by} booted {target} here and asked every linked copy to boot them too "
                   f"({reached} of {len(copies)} did). The host can let them back in here.")
        return {"ok": True, "here": "booted", "copies": [{"name": c["name"], "result": c["result"]} for c in copies]}

    # ---- the other copy's calls -----------------------------------------------------------------------------------
    async def checked(request: Request, states=("linked",)):
        raw = await request.body()
        if len(raw) > MAX_BODY:
            raise HTTPException(413, "Too long.")
        try:
            row = links.check({k.lower(): v for k, v in request.headers.items()}, request.method, request.url.path, raw,
                              states)
        except LinkError as exc:
            raise failed(exc) from None
        try:
            payload = json.loads(raw or b"{}")
        except ValueError:
            raise HTTPException(400, "That wasn't JSON.") from None
        return row, payload if isinstance(payload, dict) else {}

    @router.post("/remote/hello")
    async def remote_hello(request: Request):
        row, payload = await checked(request, states=("offered",))
        try:
            row = links.hello(row["id"], payload.get("address", ""))
        except LinkError as exc:
            raise failed(exc) from None
        await tell(f"This copy is now linked to {row['name']}. A boot from security there can reach this copy too, "
                   "if this copy's owner has given that person the power to boot here.")
        return {"ok": True}

    @router.post("/remote/end")
    async def remote_end(request: Request):
        row, _ = await checked(request)
        links.ended_by_other(row["id"])
        await tell(f"{row['name']} ended its link with this copy.")
        return {"ok": True}

    @router.post("/remote/boot")
    async def remote_boot(request: Request):
        row, payload = await checked(request)
        by = " ".join(str(payload.get("by") or "").split())[:128]
        target = " ".join(str(payload.get("target") or "").split())[:128]
        reason = " ".join(str(payload.get("reason") or "").split())[:300]
        if not by or not target:
            raise HTTPException(400, "Who booted whom is missing.")
        try:
            await boot_from_link(row, by, target, reason)
        except HTTPException as exc:
            links.log("LINKED_BOOT_REFUSED", by, target, f"from={row['name']} why={exc.detail}"[:300])
            raise
        await tell(f"{by}, from {row['name']}, booted {target} from every linked copy, this one included. "
                   "The host can let them back in here.")
        return {"ok": True}

    return router

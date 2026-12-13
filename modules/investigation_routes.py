"""Routes for the investigation at three reports (modules/investigation.py). Prefix /api/cricket/investigations.

Security and the owner see them. The user, 2026-12-04: "that's a great question to elevate to security. And if
security, and if not security, Jeremy Cricket." So when no one from security is on duty, opening one also puts it in
Jeremy's intake, which the owner reads.
"""
from __future__ import annotations

import logging
from typing import Any, Awaitable, Callable, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request

from .route_security import current_identity
from .investigation import (CHECKS, LOOK_BACK, NEEDS_ACCOUNT, OUTCOMES, InvestigationError, Investigations,
                            reading, trace)

logger = logging.getLogger(__name__)


def create_investigation_router(investigations: Investigations, line: Any, viewer: Callable[[Dict[str, Any]], Any],
                                read_log: Callable[[float], List[Dict[str, Any]]],
                                accounts_at: Callable[[str], List[str]],
                                write_log: Callable[[str, str, Optional[str], str], Any],
                                security_on_duty: Callable[[], bool] = lambda: False, intake: Any = None,
                                on_open: Optional[Callable[[Dict[str, Any]], Awaitable[Any]]] = None,
                                on_jeremy: Optional[Callable[[Dict[str, Any]], Awaitable[Any]]] = None):
    """``viewer(identity)`` is the Cricket line's Viewer. ``read_log(since)`` gives every security-log entry since a
    time (all of them, however busy the log was); ``accounts_at(address)`` every account the whole log has seen at one
    address. ``on_open`` is told of a new investigation (the host line);
    ``on_jeremy`` of a new item in Jeremy's intake (Jeremy's first look)."""
    router = APIRouter(prefix="/api/cricket/investigations", tags=["cricket"])

    async def investigate(report_id: str) -> Optional[Dict[str, Any]]:
        """Called by the Cricket line when a new report joins others as the same problem."""
        made = investigations.consider(line.incident_people(report_id))
        if not made or not made["new"]:
            return made
        found = made["investigation"]
        if not security_on_duty() and intake is not None:
            item = intake.raise_item("jeremy_cricket", f"investigation {found['id']}", "important",
                                     f"{len(found['people'])} different people reported the same problem, and no one "
                                     "from security is on duty. The checklist waits under Looking into it in the "
                                     "Cricket panel.", "")
            if item.get("new") and on_jeremy is not None:
                try:
                    await on_jeremy(item)
                except Exception:
                    logger.exception("Jeremy did not take his first look at %s", item["id"])
        if on_open is not None:
            try:
                await on_open(found)
            except Exception:
                logger.exception("the host line was not told of investigation %s", found["id"])
        return made
    router.investigate = investigate  # type: ignore[attr-defined]

    def staff(identity: Dict[str, Any], room: str = "") -> Any:
        if not identity.get("authenticated"):
            raise HTTPException(403, "Sign in first.")
        seen = viewer(identity)
        if not (seen.is_owner or seen.may_handle("security", room)):
            raise HTTPException(403, "Only security and the owner can see investigations.")
        return seen

    def refused(exc: InvestigationError) -> HTTPException:
        return HTTPException(exc.status, exc.message)

    async def body_of(request: Request) -> Dict[str, Any]:
        try:
            body = await request.json()
        except ValueError:
            raise HTTPException(400, "body must be JSON") from None
        if not isinstance(body, dict):
            raise HTTPException(400, "body must be an object")
        return body

    def one(investigation_id: str, identity: Dict[str, Any]) -> tuple:
        try:
            found = investigations.get(investigation_id)
        except InvestigationError as exc:
            raise refused(exc) from None
        try:
            seen = staff(identity, found["room"])
        except HTTPException:
            raise HTTPException(404, "There is no such investigation.") from None
        return found, seen

    @router.get("")
    async def list_them(identity: Dict[str, Any] = Depends(current_identity)):
        seen = staff(identity)
        items = [i for i in investigations.all() if seen.is_owner or seen.may_handle("security", i["room"])]
        return {"ok": True, "items": items, "checks": CHECKS, "outcomes": OUTCOMES, "needs_account": list(NEEDS_ACCOUNT)}

    @router.get("/{investigation_id}/trace")
    async def trace_it(investigation_id: str, identity: Dict[str, Any] = Depends(current_identity)):
        found, seen = one(investigation_id, identity)
        since = found["first_report"] - LOOK_BACK
        commands = trace(read_log(since), found["people"], since)
        for group in commands:
            group["accounts_at_address"] = accounts_at(group["address"])
        write_log("INVESTIGATION_TRACED", seen.user, None,
                  f"investigation={found['id']} incident={found['incident']} accounts={len(commands)}")
        return {"ok": True, "commands": commands, "reading": reading(commands, found["people"])}

    @router.post("/{investigation_id}/check")
    async def check(investigation_id: str, request: Request, identity: Dict[str, Any] = Depends(current_identity)):
        _, seen = one(investigation_id, identity)
        body = await body_of(request)
        try:
            return {"ok": True, "investigation": investigations.check(investigation_id, seen.user, body.get("item"),
                                                                       body.get("answer"))}
        except InvestigationError as exc:
            raise refused(exc) from None

    @router.post("/{investigation_id}/decide")
    async def decide(investigation_id: str, request: Request, identity: Dict[str, Any] = Depends(current_identity)):
        _, seen = one(investigation_id, identity)
        body = await body_of(request)
        try:
            return {"ok": True, "investigation": investigations.decide(investigation_id, seen.user, body.get("outcome"),
                                                                        body.get("account", ""))}
        except InvestigationError as exc:
            raise refused(exc) from None

    return router


__all__ = ["create_investigation_router"]

"""One person's own mute list: who they have chosen not to hear. See modules/speech_limits.py."""
from __future__ import annotations

from typing import Any, Callable, Dict

from fastapi import APIRouter, Depends, HTTPException, Request

from modules.route_security import current_identity
from modules.speech_limits import SpeechError, SpeechLimits


def create_mute_router(limits: SpeechLimits, name_of: Callable[[str], str] = lambda user: user) -> APIRouter:
    router = APIRouter(prefix="/api/speech", tags=["speech"])

    def person(identity: Dict[str, Any] = Depends(current_identity)) -> Dict[str, Any]:
        if not identity.get("authenticated"):
            raise HTTPException(403, "Sign in first.")
        return identity

    @router.get("/mutes")
    async def mine(identity: Dict[str, Any] = Depends(person)):
        return {"ok": True, "mutes": limits.personal_list(identity["user_id"])}

    @router.post("/mutes")
    async def mute(request: Request, identity: Dict[str, Any] = Depends(person)):
        try:
            body = await request.json()
        except ValueError:
            raise HTTPException(400, "body must be JSON") from None
        if not isinstance(body, dict):
            raise HTTPException(400, "body must be an object")
        target = body.get("user_id")
        try:
            shown = body.get("name") if isinstance(body.get("name"), str) and body["name"].strip() else \
                (name_of(target) if isinstance(target, str) else "")        # a label for their own list, nothing more
            limits.personal_mute(identity["user_id"], target, shown)
        except SpeechError as exc:
            raise HTTPException(exc.status, exc.message) from None
        return {"ok": True, "mutes": limits.personal_list(identity["user_id"])}

    @router.delete("/mutes/{user_id}")
    async def unmute(user_id: str, identity: Dict[str, Any] = Depends(person)):
        try:
            limits.personal_unmute(identity["user_id"], user_id)
        except SpeechError as exc:
            raise HTTPException(exc.status, exc.message) from None
        return {"ok": True, "mutes": limits.personal_list(identity["user_id"])}

    return router

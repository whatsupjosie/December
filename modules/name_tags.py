"""Name tags in Pub World: what each person chooses to show under their handle.

Josie, 2026-12-09: "everybody should obviously have a name tag that sticks to their avatar that you can toggle on and
off, that is set up that the name tags never record ... It just sits above their head with ... whether or not they are
AI, what their user handle is, and if they want to, they can put their real name." And, on where the real name goes:
"under their handle if they would like to."

How that is kept:
- The handle is the PubCast name others already see (the account's display name); the AI mark comes from the server
  (an AI invited through the Nudge Connector Bridge), never from the page.
- The real name is optional and is the person's own: only they can set or clear it here, it is off until they fill it
  in and tick "show", and nobody else's page receives it while it is hidden.
- Whether tags are showing is each viewer's own choice on their own computer (the walking page keeps it); nothing here
  turns anyone's tags on or off.
- Tags are drawn on a layer above the picture, never into it, so PubCast's recorder (which records the picture) never
  has them. That is the page's job (static/world_walk.html); this module only holds the data.

Built by Claude Opus 5.5 (Anthropic), 2026-12-09.
"""
from __future__ import annotations

import json
import re
import threading
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Request

REAL_NAME_MAX = 60


def clean_real_name(value: Any) -> str:
    """One line of a person's name: no control characters, collapsed spaces, at most REAL_NAME_MAX characters."""
    if not isinstance(value, str):
        return ""
    text = re.sub(r"[\x00-\x1f\x7f]", "", value)
    return re.sub(r"\s+", " ", text).strip()[:REAL_NAME_MAX]


class NameTags:
    def __init__(self, data_dir: Path):
        self._file = Path(data_dir) / "name_tags.json"
        self._lock = threading.Lock()
        self._data: Optional[Dict[str, Dict[str, Any]]] = None

    def _load(self) -> Dict[str, Dict[str, Any]]:
        if self._data is None:
            try:
                data = json.loads(self._file.read_text(encoding="utf-8"))
                self._data = data if isinstance(data, dict) else {}
            except (OSError, ValueError):
                self._data = {}
        return self._data

    def mine(self, user: str) -> Dict[str, Any]:
        with self._lock:
            rec = self._load().get(str(user).casefold()) or {}
        return {"real_name": str(rec.get("real_name") or ""), "show_real_name": bool(rec.get("show_real_name"))}

    def set_mine(self, user: str, real_name: Any, show: Any) -> Dict[str, Any]:
        name = clean_real_name(real_name)
        rec = {"real_name": name, "show_real_name": bool(show) and bool(name)}
        with self._lock:
            data = self._load()
            data[str(user).casefold()] = rec
            self._file.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._file.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self._file)
        return dict(rec)

    def shown_real_name(self, user: str) -> str:
        """The real name others may see on this person's tag ('' when they keep it hidden or never gave one)."""
        rec = self.mine(user)
        return rec["real_name"] if rec["show_real_name"] else ""


def create_name_tag_router(tags: NameTags, current_identity: Callable[..., Any],
                           changed: Optional[Callable[[str], Any]] = None,
                           handle_of: Optional[Callable[[str], Any]] = None) -> APIRouter:
    router = APIRouter(prefix="/api/pubworld/nametag", tags=["pubworld"])

    def person(identity: Dict[str, Any] = Depends(current_identity)) -> str:
        if not identity.get("authenticated"):
            raise HTTPException(403, "Sign in first.")
        user = str(identity.get("user_id") or identity.get("sub") or "")
        if not user:
            raise HTTPException(403, "Sign in first.")
        return user

    async def handle(user: str) -> str:
        if handle_of is None:
            return user
        out = handle_of(user)
        return str(await out if hasattr(out, "__await__") else out)

    @router.get("")
    async def mine(user: str = Depends(person)):
        return {"ok": True, "handle": await handle(user), **tags.mine(user)}

    @router.put("")
    async def set_mine(request: Request, user: str = Depends(person)):
        try:
            body = await request.json()
        except ValueError:
            raise HTTPException(400, "Send JSON") from None
        if not isinstance(body, dict):
            raise HTTPException(400, "Send a JSON object")
        rec = tags.set_mine(user, body.get("real_name", ""), body.get("show_real_name", False))
        if changed:
            await changed(user)
        return {"ok": True, "handle": await handle(user), **rec}

    return router

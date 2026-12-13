"""Require the ``mod`` role for shared production-control routes when auth is enforced.

The audit (Round 2) found 24 mutating routes that steer the live broadcast, switcher,
stage, audio devices, microphones and the camera boxer with no authorisation signal at
all. Those routers are registered late in the lifespan from many modules, so the
policy lives in one auditable place instead of 24 edits: a pure-ASGI guard with an
explicit table.

Behaviour is unchanged unless ``PUBCAST_ENFORCE_AUTH`` is on (the same switch every
other guarded route follows), and then it applies the same ``mod`` policy that
``/api/production/state`` and the camera switch already use.
"""
from __future__ import annotations

import re
from typing import Awaitable, Callable

from fastapi import HTTPException
from fastapi.security import HTTPBearer
from starlette.requests import Request
from starlette.responses import JSONResponse

from .route_security import auth_enforced, require_role

_bearer = HTTPBearer(auto_error=False)
_mod = require_role("mod")

_SEG = r"[^/]+"
# (method, path pattern). Reads stay as they were; only state-changing calls are listed.
CONTROL_ROUTES: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (method, re.compile("^" + pattern + "$"))
    for method, pattern in (
        ("POST", r"/api/choreo/(start|stop)"),
        ("POST", r"/api/vision/cameras/register"),
        ("POST", r"/api/vision/broadcast/(start|stop|camera/switch|camera/auto)"),
        ("POST", r"/api/vision/scene/update"),
        ("POST", rf"/api/switcher/(preview|cut|ptz)/{_SEG}"),
        ("POST", r"/api/switcher/(cut|transition)"),
        ("POST", rf"/api/stage/(load|actor)/{_SEG}"),
        ("DELETE", rf"/api/stage/actor/{_SEG}"),
        ("POST", r"/api/stage/screen/focus"),
        ("POST", r"/api/audio/devices/(refresh|select|test)"),
        ("POST", r"/api/mic/profiles"),
        ("DELETE", rf"/api/mic/profiles/{_SEG}"),
        ("POST", r"/api/boxer/override"),
        ("POST", r"/api/performance/profile"),
    )
)


def is_control_route(method: str, path: str) -> bool:
    return any(m == method and rx.match(path) for m, rx in CONTROL_ROUTES)


def control_of(path: str) -> str:
    """Which control a route steers: the part after /api/ (switcher, stage, audio, mic, boxer, vision, ...)."""
    parts = path.strip("/").split("/")
    return parts[1] if len(parts) > 1 else ""


# Automatic security (modules/security_holds.py). The host sets LOG to the security log's writer and HELD to
# (address, control, role) -> refusal. A refused command, or one with no sign-in from another computer when sign-in is
# not required, is written down (at most once a second for one connection and control, so a flood cannot bury the
# log); a held connection or a locked control is refused with 423 before anything else happens.
LOG = None
HELD = None
OWN_COMPUTER = frozenset({"127.0.0.1", "::1", "localhost", ""})
_last_logged: dict = {}


def _note(action: str, who: str, control: str, address: str) -> None:
    if LOG is None:
        return
    import time
    key, now = (action, address, control), time.monotonic()
    if now - _last_logged.get(key, -10.0) < 1.0:
        return
    _last_logged[key] = now
    if len(_last_logged) > 5000:
        _last_logged.clear()
    from .request_address import using
    try:
        with using(address):
            LOG(action, who or "someone", control, "control command")
    except Exception:
        pass


def _token_identity(request: Request, credentials) -> tuple[str, str]:
    if credentials is None:
        return "", ""
    from .route_security import decode_access_token
    payload = decode_access_token(credentials.credentials) or {}
    return str(payload.get("sub") or ""), str(payload.get("role") or "")


class ControlPlaneGuardMiddleware:
    def __init__(self, app: Callable[..., Awaitable[None]]) -> None:
        self.app = app

    async def __call__(self, scope: dict, receive: Callable, send: Callable) -> None:
        if scope["type"] == "http" and is_control_route(scope["method"], scope["path"]):
            request = Request(scope, receive)
            credentials = await _bearer(request)
            address = (scope.get("client") or ("",))[0] or ""
            control = control_of(scope["path"])
            who, role = _token_identity(request, credentials)
            held = HELD(address, control, role) if HELD is not None else ""
            if held:
                await JSONResponse({"detail": held}, status_code=423)(scope, receive, send)
                return
            if auth_enforced():
                try:
                    await _mod(request, credentials)
                except HTTPException as exc:
                    _note("CONTROL_REFUSED", who, control, address)
                    await JSONResponse({"detail": exc.detail}, status_code=exc.status_code,
                                       headers=getattr(exc, "headers", None))(scope, receive, send)
                    return
            elif not who and address not in OWN_COMPUTER:
                _note("CONTROL_UNSIGNED", "", control, address)
        await self.app(scope, receive, send)

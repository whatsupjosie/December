"""The connection address behind the request being handled, for the security log.

The user, 2026-12-04, on tracing a cut microphone: "if they say, okay, this originated from a command that came from this
IP address who is hosting this individual, well, now it's linked to an account number." The Cricket plan (item 3)
recorded the gap: "Not done: addresses are not recorded."

:class:`AddressMiddleware` sits on the app and puts the address the connection came from into a context variable for
the length of each HTTP request or WebSocket. ``governance._audit`` reads :func:`current` and writes it on the entry,
so every security-log line written while handling a request carries the address without each caller passing it.

The address is what the connection itself reports (the ASGI ``client``). Forwarded headers are not trusted, the same
rule ``auth_routes`` keeps for its rate limits: PubCast runs local-first, and a header is whatever the sender typed.
Behind a proxy every entry shows the proxy's address, which is honest about what was seen.

An address points at a connection, not a person: a household or a café shares one, and a phone's changes. The log
says a command "came from this address", never that someone did it (the Cricket plan, Investigation).
"""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from typing import Iterator

_ADDRESS: ContextVar[str] = ContextVar("pubcast_request_address", default="")


def current() -> str:
    """The address of the connection being handled now, or "" outside any request (startup, timers, tests)."""
    return _ADDRESS.get()


@contextmanager
def using(address: str) -> Iterator[None]:
    """Write log lines as coming from ``address``: for a line written later than the request it records (a retried
    write), so it carries the address that request came from, not the address of whoever is connected now."""
    token = _ADDRESS.set(str(address or "")[:64])
    try:
        yield
    finally:
        _ADDRESS.reset(token)


def address_of(scope) -> str:
    client = scope.get("client") if isinstance(scope, dict) else None
    if not client:
        return ""
    host = client[0] if isinstance(client, (list, tuple)) else client
    return str(host or "")[:64]


class AddressMiddleware:
    """Plain ASGI middleware, so it covers WebSockets as well as HTTP (Starlette's BaseHTTPMiddleware does not)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope.get("type") not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        token = _ADDRESS.set(address_of(scope))
        try:
            await self.app(scope, receive, send)
        finally:
            _ADDRESS.reset(token)

"""Session-bound disclosure gate for Jeremy/Alex; no cartridge content is stored.

Trusted adapters supply authenticated owner identity, wallet unlock state and a
fresh policy snapshot. Never expose this class directly to a request body.
The adapter must serialize policy mutations with delivery, and recheck at the
actual provider/recipient boundary. This module does not implement wallet auth.
"""
from dataclasses import dataclass, field
from threading import RLock
from typing import Callable
import secrets
import time

from .user_cartridge_policy import Decision, Grant, Record, decide_read


@dataclass(frozen=True)
class Request:
    owner: str
    recipient: str
    program: str
    provider: str
    context: str
    record_id: str
    record_version: str


@dataclass(frozen=True)
class Snapshot:
    request: Request
    revision: str
    record: Record
    grant: Grant
    unlocked: bool = False
    lockdown: bool = True
    provider_allowed: bool = False
    sources_allowed: bool = False


@dataclass(frozen=True)
class Review:
    decision: Decision
    challenge: str | None = field(default=None, repr=False)


@dataclass(frozen=True)
class _Pending:
    snapshot: Snapshot
    expires: float
    approved: bool = False


class DisclosureGate:
    """One authenticated, unlocked user session. Not a public API.

    load_snapshot must resolve the *exact* request from trusted identity,
    recipient registration, record content version and current user policy.
    The session adapter must close this object on logout/lock or token expiry.
    """

    def __init__(self, owner: str, load_snapshot: Callable[[Request], Snapshot | None],
                 *, clock: Callable[[], float] = time.monotonic):
        if not isinstance(owner, str) or not owner.strip():
            raise ValueError('verified owner required')
        self._owner = owner
        self._load = load_snapshot
        self._clock = clock
        self._closed = False
        self._pending: dict[str, _Pending] = {}
        self._lock = RLock()

    def _snapshot(self, request: Request) -> Snapshot | None:
        if self._closed or not isinstance(request, Request) or request.owner != self._owner:
            return None
        if not all(isinstance(v, str) and v.strip() for v in vars(request).values()):
            return None
        snapshot = self._load(request)
        if (not isinstance(snapshot, Snapshot) or snapshot.request != request
                or not isinstance(snapshot.revision, str) or not snapshot.revision
                or snapshot.record.record_id != request.record_id):
            return None
        return snapshot

    @staticmethod
    def _decision(snapshot: Snapshot) -> Decision:
        r = snapshot.request
        return decide_read(owner=r.owner, recipient=r.recipient, authenticated=True,
                           unlocked=snapshot.unlocked is True, lockdown=snapshot.lockdown is not False,
                           record=snapshot.record, grant=snapshot.grant,
                           provider_allowed=snapshot.provider_allowed is True,
                           sources_allowed=snapshot.sources_allowed is True)

    def _prune(self) -> None:
        now = self._clock()
        self._pending = {k: v for k, v in self._pending.items() if v.expires > now}

    def review(self, request: Request) -> Review:
        with self._lock:
            self._prune()
            snapshot = self._snapshot(request)
            if snapshot is None:
                return Review(Decision.DENY)
            decision = self._decision(snapshot)
            if decision not in (Decision.ASK, Decision.REVIEW):
                return Review(decision)
            for key, item in self._pending.items():
                if item.snapshot == snapshot and not item.approved:
                    return Review(decision, key)
            if len(self._pending) >= 128:
                return Review(Decision.DENY)
            key = secrets.token_urlsafe(32)
            self._pending[key] = _Pending(snapshot, self._clock() + 120)
            return Review(decision, key)

    def approve(self, challenge: str, *, authenticated_owner: str) -> bool:
        """Called only by the owner's verified approval handler, never an AI."""
        with self._lock:
            self._prune()
            item = self._pending.get(challenge)
            if self._closed or authenticated_owner != self._owner or item is None or item.approved:
                return False
            current = self._snapshot(item.snapshot.request)
            if current != item.snapshot or self._decision(current) not in (Decision.ASK, Decision.REVIEW):
                self._pending.pop(challenge, None)
                return False
            self._pending[challenge] = _Pending(item.snapshot, item.expires, True)
            return True

    def authorize(self, request: Request, *, challenge: str | None = None) -> bool:
        """Fresh decision immediately before use; one-time approval is consumed."""
        with self._lock:
            self._prune()
            snapshot = self._snapshot(request)
            item = self._pending.pop(challenge, None) if challenge is not None else None
            if snapshot is None:
                return False
            decision = self._decision(snapshot)
            if challenge is None:
                return decision is Decision.ALLOW
            return (decision in (Decision.ASK, Decision.REVIEW) and item is not None
                    and item.approved and item.snapshot == snapshot)

    def close(self) -> None:
        with self._lock:
            self._closed = True
            self._pending.clear()

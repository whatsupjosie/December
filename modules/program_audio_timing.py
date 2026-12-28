"""Short-lived, account-scoped control of a Studio mixer from Audio Console."""
from __future__ import annotations

import time
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field

from .auth import role_gte
from .route_security import current_identity


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


Millis = Annotated[float, Field(ge=-5000, le=5000)]


class Reading(Strict):
    offsetMs: float
    meanMs: float
    seconds: int = Field(ge=0, le=60)
    count: int = Field(ge=1, le=300)
    ready: bool


class Input(Strict):
    id: int = Field(ge=1)
    label: str = Field(max_length=160)
    reference: Literal["desk-first-packet", "local-mixer-input"]
    measurement: Reading | None
    correctionMs: Millis
    delayMs: float = Field(ge=0, le=10000)


class Receipt(Strict):
    key: str = Field(max_length=36)
    applied: bool


class Snapshot(Strict):
    revision: int = Field(ge=0)
    feeds: list[Input] = Field(max_length=32)
    holdMs: float = Field(ge=0, le=5000)
    receipt: Receipt | None = None


class Change(Strict):
    revision: int = Field(ge=0)
    mode: Literal["auto", "apply", "reset"]
    ids: list[int] = Field(min_length=1, max_length=32)
    values: list[Millis] = Field(min_length=1, max_length=32)


async def operator(response: Response, identity=Depends(current_identity)):
    response.headers['Cache-Control'] = 'no-store'
    if not identity.get('authenticated') or not identity.get('payload', {}).get('sub'):
        raise HTTPException(401, 'Sign in to use remote timing')
    if not role_gte(identity['role'], 'mod'):
        raise HTTPException(403, 'Operator account required')
    return identity['user_id']


def wire_feed_timing(router: APIRouter, now=time.monotonic):
    """Use the existing command poll for demand. Never relay sound or room keys."""
    watching, desks = {}, {}
    ttl = 3.0

    def expire():
        t = now()
        for owner, until in list(watching.items()):
            if until <= t:
                del watching[owner]
        for key, slot in list(desks.items()):
            if slot['until'] <= t or key[0] not in watching:
                del desks[key]
            elif slot['pending'] and slot['deadline'] <= t:
                slot['pending'] = None

    def wanted(identity):
        expire()
        return (identity.get('authenticated') and role_gte(identity['role'], 'mod')
                and identity.get('user_id') in watching)

    @router.get('/feed-timing')
    async def list_desks(user=Depends(operator)):
        expire()
        watching[user] = now() + 5
        return [{'desk': desk, **slot['snapshot'].model_dump()}
                for (owner, desk), slot in desks.items() if owner == user]

    @router.post('/feed-timing/{desk}')
    async def sync(desk: UUID, snapshot: Snapshot, user=Depends(operator)):
        expire()
        key = (user, desk)
        if not snapshot.feeds or user not in watching:
            desks.pop(key, None)
            return None
        if key not in desks and sum(owner == user for owner, _ in desks) >= 8:
            raise HTTPException(429, 'Too many active mixers')
        ids = [f.id for f in snapshot.feeds]
        if len(ids) != len(set(ids)):
            raise HTTPException(422, 'Duplicate input')
        slot = desks.setdefault(key, {'pending': None})
        pending = slot['pending']
        if pending and (pending['revision'] != snapshot.revision or pending['ids'] != ids
                        or (snapshot.receipt and snapshot.receipt.key == pending['key'])):
            slot['pending'] = None
        slot.update(snapshot=snapshot, until=now()+ttl)
        return slot['pending']

    @router.post('/feed-timing/{desk}/apply')
    async def queue(desk: UUID, change: Change, user=Depends(operator)):
        expire()
        slot = desks.get((user, desk))
        if not slot:
            raise HTTPException(404, 'Mixer unavailable')
        snap = slot['snapshot']
        if (slot['pending'] or change.revision != snap.revision
                or change.ids != [f.id for f in snap.feeds] or len(change.ids) != len(change.values)):
            raise HTTPException(409, 'Mixer changed or busy. Review the feeds.')
        if change.mode == 'auto' and any(not f.measurement or not f.measurement.ready
                                         or f.measurement.seconds != 60 or f.measurement.count != 300
                                         for f in snap.feeds):
            raise HTTPException(409, 'Wait for a fresh minute on every input.')
        key = str(uuid4())
        slot.update(pending={'key': key, **change.model_dump()}, deadline=now()+ttl)
        return {'key': key}

    return wanted

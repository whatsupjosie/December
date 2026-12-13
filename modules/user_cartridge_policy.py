"""Pure authorization decisions for the user-owned cartridge. No storage or I/O.

Only trusted server adapters may construct these inputs. This is not an
authentication or encryption mechanism. Unknown permissions fail closed.
"""
from dataclasses import dataclass
from enum import Enum


class Access(str, Enum):
    NONE = 'none'
    PUBLIC = 'public'
    GENERAL = 'general'
    SHARED = 'shared'
    SELECTED = 'selected'
    TRUSTED = 'trusted'


class Visibility(str, Enum):
    PUBLIC = 'public'
    GENERAL = 'general'
    PRIVATE = 'private'
    SEALED = 'sealed'


class Ask(str, Enum):
    ALWAYS = 'always'
    NEW = 'new'
    BATCH = 'batch'
    EXISTING = 'existing'
    NEVER = 'never'


class Decision(str, Enum):
    ALLOW = 'allow'
    DENY = 'deny'
    ASK = 'ask'
    REVIEW = 'review'


@dataclass(frozen=True)
class Record:
    owner: str
    record_id: str
    visibility: Visibility
    participants: frozenset[str] = frozenset()
    # Each source restriction must be checked independently by the caller.
    # A derivative with unresolved provenance is never eligible for release.
    provenance_verified: bool = False


@dataclass(frozen=True)
class Grant:
    owner: str
    recipient: str
    access: Access = Access.NONE
    ask: Ask = Ask.EXISTING
    selected: frozenset[str] = frozenset()


def decide_read(*, owner: str, recipient: str, authenticated: bool,
                unlocked: bool, lockdown: bool, record: Record,
                grant: Grant, provider_allowed: bool,
                sources_allowed: bool, approved_this_request: bool = False) -> Decision:
    """Decide disclosure only, never direct file access or authority to write.

    Authentication, unlock, provider and provenance inputs must be supplied
    from independent trusted server checks, not from request payloads.
    Reevaluate immediately before delivery; no durable permission is mutated.
    """
    if (not owner or not recipient or not authenticated or not unlocked or lockdown
            or not provider_allowed or not sources_allowed
            or not record.provenance_verified or record.owner != owner
            or grant.owner != owner or grant.recipient != recipient
            or not record.record_id or not isinstance(record.visibility, Visibility)
            or not isinstance(grant.access, Access) or not isinstance(grant.ask, Ask)
            or record.visibility is Visibility.SEALED or grant.access is Access.NONE):
        return Decision.DENY
    eligible = (
        record.visibility is Visibility.PUBLIC
        or (record.visibility is Visibility.GENERAL and grant.access in
            {Access.GENERAL, Access.SHARED, Access.SELECTED, Access.TRUSTED})
        or (record.visibility is Visibility.PRIVATE and (
            grant.access is Access.TRUSTED
            or (grant.access is Access.SHARED and recipient in record.participants)
            or (grant.access is Access.SELECTED and record.record_id in grant.selected)))
    )
    if approved_this_request:
        return Decision.ALLOW
    if eligible and grant.ask is not Ask.ALWAYS:
        return Decision.ALLOW
    if grant.ask in {Ask.ALWAYS, Ask.NEW}:
        return Decision.ASK
    if grant.ask is Ask.BATCH:
        return Decision.REVIEW
    return Decision.DENY

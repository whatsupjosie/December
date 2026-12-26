"""Closed-session housekeeping. No free-text commands or equipment authority."""
from dataclasses import dataclass
from .cricket_roster import STANDING


@dataclass(frozen=True)
class Retirement:
    case_id: str
    session_id: str
    retired: int


def retire_crickets(case, positions, roster):
    """Jeeves accepts a single typed request and independently checks its target."""
    sid = case["ref"]
    if (case["source"] != "cricket_cleanup" or case["status"] != "open"
            or not case["id"] or not sid or sid == STANDING or not positions.is_closed(sid)):
        raise ValueError("Expected an open case for a confirmed closed session")
    count = roster.retire_session(sid)
    return Retirement(case["id"], sid, count)

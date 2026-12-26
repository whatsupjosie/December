# PubCast AI — memory_routes.py
# Copyright © 2024–2026 Josie Curtsey Cobbley (Joshua Cobbley)
# Rear View Foresight LLC — All Rights Reserved
# Feic Mo Chroí — See My Heart

"""
Universal Memory System API Routes
Persistent memory storage and retrieval
"""

import inspect
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from .auth import role_gte
from .route_security import auth_enforced, current_identity, require_role
from .universal_memory_system import MemoryPersistenceError

# A character's memories hold lines from every room it has been in, so only the owner
# and staff (roles mod, admin and owner) may read or add to them. A signed-in caller may
# also read the bank under their own id. When sign-in is not enforced (local
# single-user mode) the checks pass, the same as require_role everywhere else.
# Chosen 2026-12-12 while the owner left the choice open; widen it here if she decides
# otherwise (USER_MANUAL.md, "Character memory").
_STAFF_ROLE = "mod"


def may_read(identity: Dict[str, Any], character_id: str) -> bool:
    """Whether this signed-in person may read a character's memories directly. Anyone else asks to see one memory
    (modules/memory_access.py: Jeremy raises it to the person, and only their yes opens it)."""
    if not auth_enforced():
        return True
    if role_gte(str(identity.get("role") or "guest"), _STAFF_ROLE):
        return True
    return character_id == str(identity.get("user_id") or "")


def _require_read_access(identity: Dict[str, Any], character_id: str) -> None:
    if may_read(identity, character_id):
        return
    raise HTTPException(403, "Only the owner and staff can read a character's memories")

router = APIRouter(prefix="/api/memory", tags=["memory"])

class MemoryEntryRequest(BaseModel):
    """Request to store a memory."""
    character_id: str = Field(..., min_length=1, max_length=128)
    content: str = Field(..., min_length=1, max_length=20000)
    memory_type: str = Field("conversation", min_length=1, max_length=64)
    importance: float = Field(0.5, ge=0.0, le=1.0)

_memory_system = None

def set_memory_instance(memory_instance):
    """Set global memory instance (called from main.py)."""
    global _memory_system
    _memory_system = memory_instance

@router.post("/store")
async def store_memory(
    request: MemoryEntryRequest,
    identity: Dict[str, Any] = Depends(require_role(_STAFF_ROLE)),
):
    """Store a new memory (owner and staff only)."""
    if not _memory_system:
        raise HTTPException(503, "Memory system not initialized")
    try:
        stored = _memory_system.store(
            request.character_id,
            request.content,
            memory_type=request.memory_type,
            importance=request.importance,
            require_persistence=True,
        )
        entry_id = await stored if inspect.isawaitable(stored) else stored
        return {"entry_id": entry_id, "status": "stored"}
    except MemoryPersistenceError as exc:
        raise HTTPException(503, str(exc)) from None
    except Exception as e:
        raise HTTPException(500, f"Memory storage error: {e}")

@router.get("/{character_id}/recent")
async def get_recent_memories(
    character_id: str,
    limit: int = Query(20, ge=1, le=200),
    identity: Dict[str, Any] = Depends(current_identity),
):
    """Get recent memories for a character (sign-in required; owner and staff)."""
    _require_read_access(identity, character_id)
    if not _memory_system:
        raise HTTPException(503, "Memory system not initialized")
    try:
        memories = _memory_system.get_recent(character_id, limit)
        return {"character": character_id, "memories": memories, "count": len(memories)}
    except Exception as e:
        raise HTTPException(500, f"Memory retrieval error: {e}")

@router.get("/{character_id}/search")
async def search_memories(
    character_id: str,
    query: str = Query(..., min_length=1, max_length=500),
    limit: int = Query(10, ge=1, le=200),
    identity: Dict[str, Any] = Depends(current_identity),
):
    """Search memories for a character (sign-in required; owner and staff)."""
    _require_read_access(identity, character_id)
    if not _memory_system:
        raise HTTPException(503, "Memory system not initialized")
    try:
        results = _memory_system.search(character_id, query, limit)
        return {"character": character_id, "results": results, "count": len(results)}
    except Exception as e:
        raise HTTPException(500, f"Memory search error: {e}")

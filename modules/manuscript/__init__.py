"""
Manuscript intelligence for PubPartner.

2i owns the manuscript. This owns what was learned from it.

The HTTP layer is modules/manuscript_intelligence.py: it takes the writer
from the signed-in identity, keeps one store per writer, and sends
generation through the PubPartner spine. The donor's own router, which
trusted a user_id field in the request body, was not carried
(original kept on the archive branch, 2026-12-11).
"""
from .models import (
    Authority,
    CommitResult,
    ContinuityFlag,
    Entity,
    EntityKind,
    FlagSeverity,
    MemoryType,
    Provenance,
    StyleProfile,
    VoiceSignal,
    VoiceSignalType,
    normalize_name,
)
from .hashing import djb2_hash, hash_chapter
from .inference import (
    CallableProvider,
    InferenceProvider,
    NullProvider,
    parse_json_object,
)
from .store import ManuscriptStore
from .pipeline import ManuscriptPipeline
from .voice import build_profile, profile_to_guidance

__version__ = "1.0.0"

__all__ = [
    "Authority", "CommitResult", "ContinuityFlag", "Entity", "EntityKind",
    "FlagSeverity", "MemoryType", "Provenance", "StyleProfile", "VoiceSignal",
    "VoiceSignalType", "normalize_name",
    "djb2_hash", "hash_chapter",
    "CallableProvider", "InferenceProvider", "NullProvider", "parse_json_object",
    "ManuscriptStore", "ManuscriptPipeline",
    "build_profile", "profile_to_guidance",
]

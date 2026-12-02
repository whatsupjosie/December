"""The one place that says which AI model PubCast uses by default.

Owner's choice, 2026-11-30: Gemma 4 E2B at Q4, "until we find something better".
Changing the model for PubPartner (Alex and Jeremy), 2i, the manuscript tools and every other
caller that asks the local launcher means changing DEFAULT_MODEL_ALIAS here (or setting
PUBCAST_DEFAULT_MODEL for one run). Nothing else should hold its own default.

The alias must exist in modules/model_registry.py. The registry pins the file name and SHA-256, so
the launcher refuses a file that is not the registered one. Ollama tags are NOT the same thing: the
Ollama library lists gemma4:e2b at 4.6 to 7.5 GB without naming its quantization, so it is not
known to be the Q4 file chosen here. This module therefore names the launcher alias only.
"""
from __future__ import annotations

import os
import re

DEFAULT_MODEL_ALIAS = "gemma4-e2b"

# The same alias grammar the model registry enforces.
_ALIAS_RE = re.compile(r"^[a-z0-9][a-z0-9._:-]*$")


def default_alias() -> str:
    """The default model alias: PUBCAST_DEFAULT_MODEL when set and well-formed, else the built-in choice."""
    requested = os.getenv("PUBCAST_DEFAULT_MODEL", "").strip().lower()
    if requested and _ALIAS_RE.match(requested):
        return requested
    return DEFAULT_MODEL_ALIAS


__all__ = ["DEFAULT_MODEL_ALIAS", "default_alias"]

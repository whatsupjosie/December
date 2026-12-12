"""The one place that says which AI model PubCast uses by default.

Owner's choice, 2026-11-30: Gemma 4 E2B at Q4, "until we find something better".
Owner's choice, 2026-12-11, for 2i on its own: "Lets test both 4b in 2i and 2b in pub" (Gemma 4 E4B at Q4
for 2i started on its own; PubCast, and 2i inside PubCast, keep E2B, since one computer runs one model).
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
DEFAULT_2I_MODEL_ALIAS = "gemma4-e4b"

# The same alias grammar the model registry enforces.
_ALIAS_RE = re.compile(r"^[a-z0-9][a-z0-9._:-]*$")


def default_alias(program: str = "pubcast") -> str:
    """The default model alias for a program: its setting when set and well-formed, else the built-in choice.

    "pubcast" (also used by everything that asks the local launcher inside PubCast): PUBCAST_DEFAULT_MODEL.
    "2i" (2i started on its own by the launcher): PUBCAST_2I_DEFAULT_MODEL.
    """
    if program == "2i":
        setting, builtin = "PUBCAST_2I_DEFAULT_MODEL", DEFAULT_2I_MODEL_ALIAS
    else:
        setting, builtin = "PUBCAST_DEFAULT_MODEL", DEFAULT_MODEL_ALIAS
    requested = os.getenv(setting, "").strip().lower()
    if requested and _ALIAS_RE.match(requested):
        return requested
    return builtin


__all__ = ["DEFAULT_MODEL_ALIAS", "DEFAULT_2I_MODEL_ALIAS", "default_alias"]

"""2i's three paces for the writing partner: conversation, prose, writing prose.

Owner, 2026-12-11: "In 2i, we can afford to be a little slower because we're talking about
manuscript writing. And we can even change that to almost quick answer for conversational,
and then prose, and then writing prose."

A pace sets how long a reply may run and how much remembered material goes in with the turn.
On a local model those two decide how long the wait is, so conversation answers nearly at once,
prose takes longer, and writing prose takes the longest and carries the most context.

Where 2i asks for each pace (2i/2i-assets/reach.js and modules/manuscript_intelligence.py):
  conversation   - the partner chat beside the page
  prose          - Collab's "Generate next" and the scene reading in the narrative room
  writing_prose  - the narrative room's scene draft ("Rereading and reconsidering...")

The numbers are a starting point, not measured on a real model yet; change them here and every
host (PubCast, PubPartner, 2i on its own) follows, because they all reach the writing partner
through modules/pubpartner_routes.py and modules/manuscript_intelligence.py.

A local launcher model never gets more than its registry's reply_tokens
(modules/pubpartner_provider.py caps it). Hosted models reached with a key
(modules/llm_framework.py) keep their own reply length; the pace still sets the memories.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

PACES: Dict[str, Dict[str, int]] = {
    "conversation": {"max_tokens": 192, "max_memories": 3},
    "prose": {"max_tokens": 448, "max_memories": 6},
    "writing_prose": {"max_tokens": 896, "max_memories": 12},
}


def pace_settings(pace: Any) -> Optional[Dict[str, int]]:
    """The settings for a pace name, or None when no pace (or an unknown one) was asked for."""
    if not isinstance(pace, str):
        return None
    return PACES.get(pace.strip().lower())


def with_pace(provider: Any, pace: Any) -> Any:
    """A copy of a provider config with the pace's reply length, unless the config already sets one.

    A provider given only by name (a string) is left as it is.
    """
    settings = pace_settings(pace)
    if settings is None or not isinstance(provider, dict) or "max_tokens" in provider:
        return provider
    return {**provider, "max_tokens": settings["max_tokens"]}

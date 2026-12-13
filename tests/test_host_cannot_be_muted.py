"""The user, 2026-12-13: "You can't mute the host." Nobody can put the host on their own mute list, and a mute made
before someone became host does not silence them while they host. The real server is driven in
tests/test_host_cannot_be_muted_live.py."""
from __future__ import annotations

import pytest

from modules.speech_limits import SpeechError, SpeechLimits


def test_nobody_can_mute_the_host_for_themselves(tmp_path):
    limits = SpeechLimits(tmp_path / "speech.db", audit=lambda *entry: None)
    hosts = set()
    limits.is_host = lambda user: user.casefold() in hosts
    limits.personal_mute("ana", "hal")                       # not the host yet: allowed
    assert limits.hides("ana", "hal") is True
    hosts.add("hal")
    assert limits.hides("ana", "hal") is False                 # hosting now: heard
    with pytest.raises(SpeechError) as refused:
        limits.personal_mute("ben", "HAL")
    assert refused.value.status == 403 and refused.value.message == "You can't mute the host."
    limits.personal_mute("ben", "cy")                          # anyone else: still allowed
    assert limits.hides("ben", "cy") is True
    hosts.clear()
    assert limits.hides("ana", "hal") is True                  # no longer hosting: their own choice stands again


def test_a_broken_host_check_spares_nobody(tmp_path):
    limits = SpeechLimits(tmp_path / "speech.db", audit=lambda *entry: None)

    def broken(user):
        raise RuntimeError("no positions")
    limits.is_host = broken
    limits.personal_mute("ana", "hal")
    assert limits.hides("ana", "hal") is True

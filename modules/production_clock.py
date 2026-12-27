"""Host timing shared by the sequencer, switcher ingress and capture.

Media stamps have Unix scale for compatibility with existing piece manifests.
Only differences within this host run are meaningful. Keep real UTC for audit
records, file mtimes and native renderer requests. Persist relative offsets.
"""
import time

_ORIGIN = time.time() - time.monotonic()


def now() -> float:
    return time.monotonic()


def media_time() -> float:
    return _ORIGIN + now()


def host_time(stamp: float) -> float:
    return stamp - _ORIGIN

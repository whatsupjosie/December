# Cadet manual switcher intent · 2026-12-26

These are the three original donor patches from `whatsupjosie/December` branch `cricket-hardening-2026-12-16`, tip `9aa3369d`. The owner’s takeover rule is in `START_HERE/CRICKET_CADETS_PLAN_2026-12-13.md`. Accepted switch intent travels through a separate subscriber from changed Program/Preview events. The installed `modules/cameras.py` and `tests/test_cricket_cadet_switch_intent.py` match the donor blobs `e16f79e24d481707a14b9890c65a3ab0b8f0d681` and `c53a809c9a2a649175e3f727531bcbf015f116be`. The Cadet subscriber change was applied to December’s active lifecycle without bringing in the donor branch’s other changes.

A Studio host on the old version accepted the manual Program command and kept the Cadet waiting. With the recovered connection, signed-in manual Program, Preview and Take commands each released the exact active order even when both camera selections stayed the same. The authority test rejected a guest and an invalid command. The isolated CameraManager test verified that idempotent commands did not add change events and the Cadet’s own commands did not release the order.

*Codex, 2026-12-26.*

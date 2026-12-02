# Parts finish pass (2026-11-30)

Her words: "I want everything finished installed, except for the one or two items where there's a conflict you need to talk to me about."

## Installed in main-assembly today

| What | Commit | Evidence | Ledger |
| --- | --- | --- | --- |
| PubPartner memory A, B, C (one program per data folder; torn rows no longer block; collision-proof names with a proven move) | 17602b7, fecb645 | 19 new tests; old-code data opened by the new code; real hosts refused; whole suite compared with 7723ded | `docs/PUBPARTNER_MEMORY_ABC_2026-11-30.md` |
| Renderer crates, vendored (parts-assembly item 4) | 91f8e1a | offline locked build; Rust tests 23 and 11 | `rust_crate/VENDORED.md`; Parts-Live-Archive `renderer-crates-vendored/` |

Already in main-assembly before today (checked on GitHub on Nov 30): stepping stones, the memory tune-up and cartridge
continuity (be3f305); the EQ half (5bce15a; PEQ installed, switched off); Sir Purfluous (baaf8e7); Avatar from a picture
(7581733); the mini console (956666f); affect v2, off by default (62dcff5).

parts-assembly item 24 (EQ and PubPartner prep branches): checked. Both are older than main-assembly, which has everything
on them in a newer form; only their standalone scaffolding was not installed. Nothing left to install.

## Waiting on her: real conflicts

Each of these competes with something already running, or has a choice only she can make. Recommendations are Claude's,
for her to accept or reject.

1. **Camera Engine v2** (`modules/camera_engine.py`): would replace `modules/cameras.py` and `modules/director_engine.py`, which
   are running. Recommendation: keep it parked until it can be watched on a real set; swapping the live director blind is
   the riskier choice.
2. **VDI engine** (`modules/vdi_engine.py`, chat-based "Voice Dominance Index"): EVO uses the other VDI
   (`modules/evo/vdi_engine.py`, face and audio, with `VDISignals`). It also reported 0 active users while 5 were chatting
   (not looked into). Recommendation: fix that count, then feed its chat score into the running VDI as an extra input
   rather than replacing it.
3. **October Airlock** (item 1): a second waiting room beside the live one. Recommendation: decide which waiting room is
   the one; running both is the danger.
4. **Camera pause rebuild** (item 5): a patch that clashes with `capture.py` and `recording_modes.py`; needs a hand rebase and
   a try on Windows.
5. **PubPartner Nov 22 commits** (item 23): a second cartridge-memory path. Item 14's path is installed and tested.
   Recommendation: keep item 14's and archive item 23, unless she wants something particular from the Nov 22 version.
6. **ws_renderer.rs, the other version** (item 21): lacks the camera control main-assembly's renderer uses. Recommendation:
   leave it as reference.
7. **3D character from her four drawings, v1** (item 20): her call, TRELLIS on her Hugging Face account or stop.

## Collections, not parts

Not installable as they stand: they are gathered material for later work, not finished pieces. Sir Purfluous's other files
(item 10), Pete and RePete (11), the story bible (12), avatars and motion capture (13, "the next thing we work on"),
the pre-dec studio line (16: six unmerged branches, about 900 files; finishing the control-room engine and operator branches
is a project of its own and overlaps the running studio), the two reference studios (17) and the saved plans (22).

## Addendum, 2026-12-01 (the text above is unchanged)

Item 5 in the list above (PubPartner Nov 22 commits) was out of date when I wrote it: the parts list already recorded that both commits were inside December's `pubpartner` branch, which main-assembly used as its base. On 2026-12-01 she decided to keep the installed memory path and leave item 23 archived. Item 2 (VDI engine): on 2026-12-01 the chat engine was added as an extra input to the installed VDI rather than replacing it, and the "0 active users" count was reproduced (it counts only people with session records). Both are written up in `handoffs/decisions/DECISION_2026-12-01_VDI_CHAT_AND_NOV22_MEMORY.md`.

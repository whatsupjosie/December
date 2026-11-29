# Parts-Live-Archive

Her words for this repo: "the finished parts that we're actually using... the stars that made it out of the pile."

Each folder is one finished part that has been installed into main-assembly in the December repo. A part comes here only after it was fixed up, proven to work, installed, and a handoff was written in the same session. Her words: "that session isn't over until a handoff is written, documenting that the piece has been installed, and then the part itself is moved out of part assembly into parts archive."

In each part's folder:

- `HANDOFF.md`: the installation handoff, the same file as in main-assembly: what it is, where it came from, how it was proven, where it plugs in.
- `INSTALL.patch`: exactly what the part changed in main-assembly, so it can be read or applied again.
- `files/`: the part's files as they stand in main-assembly right after it was installed, at their real paths.

Parts are copied here. The originals in the storage repos (pre-dec, Beyond-October and the others) are left where they are.

## Parts

| Part | Installed in main-assembly | From |
| --- | --- | --- |
| [liars-dice](liars-dice/) | 2026-11-25, main-assembly 2547e26 | pre-dec `claude/liars-dice-bar-2026-11-24` 736273e |
| [camera-fixes](camera-fixes/) | 2026-11-25, main-assembly e98e3e28 | pre-dec `claude/camera-fixes-2026-11-21` 4ad7c0d |
| [live-sources](live-sources/) | 2026-11-25, main-assembly 2d0edaa1 | pre-dec `claude/live-sources-2026-11-22` f1d634e |
| [2i-unified](2i-unified/) | 2026-11-25, main-assembly 89012cf7 | pre-dec `integration/2i-unified-2026-11-20` c514284 |
| [pubpartner](pubpartner/) | 2026-11-29, main-assembly be3f305 (handoff c961398) | December `claude/pubpartner-recall-stones-2026-11-28` be75c72 and its stack; pre-dec `feat/pubpartner-cartridge-context-2026-11-22` 7b8c7ea; pre-dec studio-line provider files and tests |
| [director-dock](director-dock/) | 2026-11-29, December `claude/parts-integration-2026-11-29` | pre-dec director-dock merge 2d0be28d (f66f285, 17b29be); parts-assembly `patches/director-dock/` |
| [slate-launcher](slate-launcher/) | 2026-11-29, December `claude/parts-integration-2026-11-29` | pre-dec studio-assembly 2541c09 (her picks "Performers too", "Roll call is enough"); parts-assembly `patches/slate-button-crew-only/` |
| [studio-long-take](studio-long-take/) | 2026-11-29, December `claude/parts-integration-2026-11-29` | Beyond-October `codex/main-debug-20261119` 884c1cd, blob 45d34e44; parts-assembly `tools/acceptance/studio_long_take.py` |

`pubpartner/` also has `from-parts-assembly/`: the parts-assembly folders and files that were moved out of parts-assembly when PubPartner was installed, at their parts-assembly paths. The connector baseline and the calibration patches were moved there later the same day, once their browser tests passed. `pubpartner/UPDATE_2026-11-29.patch` is the one later change to main-assembly for that part: a test-only fix (main-assembly 4e15ee9).

`director-dock/`, `slate-launcher/` and `studio-long-take/` each also have `from-parts-assembly/`: the original parts-assembly material for that part, at its parts-assembly path, unchanged (SHA-256 checked when copied).

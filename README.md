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
| [avatar-from-picture](avatar-from-picture/) | 2026-11-29, December `claude/parts-tuneup-2026-11-29` 7581733 | December `claude/avatar-from-image-2026-11-27` fc91915; parts-assembly `patches/avatar-from-picture/` |
| [mini-console](mini-console/) | 2026-11-29, December `claude/parts-tuneup-2026-11-29` c241792 and 956666f (Pub World) | pre-dec `codex/restore-mini-console` 59675d6 via c805cca9; parts-assembly `patches/mini-console/` |
| [eq](eq/) | 2026-11-29, December `claude/parts-tuneup-2026-11-29` 5bce15a | December `claude/eq-prep-2026-11-27` 41ccde7 (from `alex` 769645a; engines from pre-dec d727f09) |
| [sir-purfluous](sir-purfluous/) | 2026-11-29, December `claude/parts-tuneup-2026-11-29` baaf8e7 | pre-dec `claude/purfluous-cue-cards-2026-11-24` f762b3e and `claude/purfluous-more-cards-2026-11-24` a959a35; parts-assembly `patches/sir-purfluous/` |
| [renderer-crates-vendored](renderer-crates-vendored/) | 2026-11-30, December `claude/parts-finish-2026-11-30` 91f8e1a | parts-assembly `rust_crate/vendor/` (item 4), from pre-dec `claude/renderer-crates-vendored-2026-11-24` |

`pubpartner/` also has `from-parts-assembly/`: the parts-assembly folders and files that were moved out of parts-assembly when PubPartner was installed, at their parts-assembly paths. The connector baseline and the calibration patches were moved there later the same day, once their browser tests passed. `pubpartner/UPDATE_2026-11-29.patch` is the one later change to main-assembly for that part: a test-only fix (main-assembly 4e15ee9).

`director-dock/`, `slate-launcher/`, `studio-long-take/`, `avatar-from-picture/`, `mini-console/` and `sir-purfluous/` each also have `from-parts-assembly/`: the original parts-assembly material for that part, at its parts-assembly path, unchanged (SHA-256 checked when copied).

The four parts of the Nov 29 evening (`avatar-from-picture/`, `mini-console/`, `eq/`, `sir-purfluous/`): their INSTALL.patch is the diff from main-assembly 8d52fed to the branch tip for that part's files (checked: each applies to 8d52fed), and `files/` was compared byte for byte with the branch. `mini-console/` and `sir-purfluous/` were in this repo once before, on Nov 25, and were removed when those first installs were withdrawn; these are new copies. `eq/` has no `from-parts-assembly/`: it was prepared on December branches, not parked as files in parts-assembly.

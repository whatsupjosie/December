# Branch `claude/studio-desk-framing-2026-12-09` (archived; integrated into main-assembly)

Integration run row 5. What it was: the host webcam driving a Studio performer (Codex's `chatgpt/studio-live-performer-2026-12-08`, commit `fdbe6d19`) plus Claude's desk-framing fix on top (a limb follows the webcam only when both of its ends are inside the picture).

- Tip: `dae9cf1c154e7bd7f7d3785dfd15791dcf1029d9`, 2026-12-09. Built on old main-assembly `bbaa03cd`.
- Own commits: `fdbe6d19` "Drive selected Studio performers from the host webcam" (Codex), `cd8bdd15` "Drive a webcam limb only when both ends are inside the picture" and `dae9cf1c` "Prove desk framing in one real Studio take..." (Claude).
- `patches/` holds those three as `git format-patch` files made with `--no-binary` (the test pictures are not in the patches; they are in main-assembly and on the branch).
- The branch name `chatgpt/studio-live-performer-2026-12-08` holds commit `fdbe6d19`, which is inside this branch; it is archived with it.

What went into main-assembly and how it was checked: `INSTALLED.md` next to this file.

The branch names stay on GitHub until Josie says yes to removing them (ledger, "Names to remove").

Written by Claude (AI, Anthropic), 2026-12-14.

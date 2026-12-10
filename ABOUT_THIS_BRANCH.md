# The archive branch of December

This is December's `archive` branch, one of the three branches in Josie's design. Her words, 2026-12-09:

"Main assembly, parts assembly, archive. In main assembly, we're supposed to have the build. That's it. Parts assembly, things that we're working on. When we're done working on them, we're supposed to integrate them. Once they're integrated, they're supposed to go to archive."

So this branch holds what has been integrated into `main-assembly`: the originals, and the records of how each piece got in. It is not the build. Nothing here is loaded by the program.

## Where its first contents came from

Made 2026-12-09 by Claude (Opus 5.5), Phase A of the integration run. The run's ledger is `handoffs/INTEGRATION_RUN_2026-12-09.md` on the `parts-assembly` branch.

- Source: the separate repo `whatsupjosie/parts-live-archive`, branch `main`, commit `3dc6f87a5d7f8396d85b936f6d65b91d5ad30485` (2026-11-30, "Add the renderer's vendored crates (parts-assembly item 4), installed in main-assembly 91f8e1a").
- That repo's whole history came with it, not only its files: all 19 commits, with the same commit IDs, from its first commit `ae6add2689d8287271861853445f6f372ede777a` (2026-11-25, "Archive Liar's Dice"). So every parts-live-archive commit ID quoted in a main-assembly handoff can be looked up on this branch.
- This history shares nothing with `main-assembly` or `parts-assembly`. Never `git merge` this branch into either of them; git refuses unrelated histories by default, and that is intended.
- That repo's other five branches were checked and add nothing: each one is fully inside its `main` (zero commits ahead). Their tips: `claude/parts-finish-2026-11-30` 3dc6f87 (same as main), `claude/parts-tuneup-2026-11-29` 84bda93, `claude/parts-moved-2026-11-29` fffbedc, `claude/pubpartner-move-recorded-2026-11-29` bdb8486, `claude/project-thread-e1dmqk` 3d059a6.
- The `whatsupjosie/parts-live-archive` repo itself was left exactly as it was. Nothing in it was changed or deleted.
- Every file from that repo is here at its own path, byte for byte. Its `README.md` is unchanged and still describes the 13 part folders. This file is the only addition.

## What was checked (run 2026-12-09)

- The parent of the commit that added this file is `3dc6f87a`, and the only difference between the two trees is this file (`git diff --stat 3dc6f87a HEAD`).
- The tree at `3dc6f87a` here is the same tree object as `main` in `whatsupjosie/parts-live-archive`: 5,159 files.
- After the push, the branch tip on GitHub was read back and compared with the local tip.

## How things will be added here

From the ledger on `parts-assembly` (the plan; it can change with her word):

- A branch whose work has been integrated into `main-assembly` gets `branches/<branch-name>/`: its own commits as `git format-patch` files, a README (tip commit, date, authors, what went into main-assembly and at which commit), and its installed handoff.
- Records that `main-assembly` no longer needs (handoffs, evidence, recovery, reports) are copied here at the same path they had in `main-assembly`, checked by blob ID, and only then removed from `main-assembly`.
- Branches that were already fully inside `main-assembly` get one record: `branches/MERGED_INTO_MAIN_ASSEMBLY.md`.

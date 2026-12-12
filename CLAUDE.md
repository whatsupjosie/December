> **START HERE (2026-12-12).** Before any build, rebuild or repair, read the folder [START_HERE/](START_HERE/README.md) in the order its README gives: the owner's design rule, the quality standards, the workflow, the session rules and the heart-and-mind blueprint. Josie, 2026-12-12: "I think we should probably put it and our quality standards and the rules and workflow all in the same folder, such that every AI reads those first before they dive in on a build or rebuild or repair."

> **December has three branches (the owner, 2026-12-09, her words):** "Main assembly, parts assembly, archive. In main assembly, we're supposed to have the build. That's it. Parts assembly, things that we're working on. When we're done working on them, we're supposed to integrate them. Once they're integrated, they're supposed to go to archive." Don't create or push any other branch: "Why are you making this another separate branch? That's the exact opposite fucking point I'm trying to make!" Push only `main-assembly`, `parts-assembly` and `archive`, plus a program's own branch (`2i`, `pubpartner`, `alex`, `blackbox`, `iteration-wallet`, `code-collector`) when the push specifically involves that program. The owner, 2026-12-12: "They should be allowed for pushes, assuming that the push specifically involves them." Always by fast-forward, never forced. Never `main`. The run that brings December into this shape is in progress. Its ledger is `handoffs/INTEGRATION_RUN_2026-12-09.md` on the `parts-assembly` branch; read it before any work.

> **Owner's design is the spec (2026-12-02):** read [START_HERE/OWNER_DESIGN_IS_THE_SPEC.md](START_HERE/OWNER_DESIGN_IS_THE_SPEC.md) before anything else. Her own words, not summaries, decide what gets built; "done" means verified through the real page, the real model and the prompt it actually receives.

> **Read first:** [ABOUT.md](ABOUT.md), [START_HERE/QUALITY_STANDARDS.md](START_HERE/QUALITY_STANDARDS.md) and [ENGINEERING_HANDOFF_BEYOND_OCTOBER.md](ENGINEERING_HANDOFF_BEYOND_OCTOBER.md). Then the protocol below. Work on the three branches above only; `main` changes only with the owner's authorization.

---

# Build integration protocol (all AI and human collaborators)

Read `STATUS.md` before any modifications. This is a single Foresight/Reach
Build; `static/foresight_counter.html` is the Counter entry and
`static/foresight_counter.js` owns tray physics. `static/foresight_programs.js`
provides content. `main.py` and `run_reach.py` own the local authenticated host
and launcher. `2i/writers-room-v22.html` owns 2i editing/chat, not the tray.

**Do not** overlay an old Prime/Horizon/NowCurtsey donor on top of the newer
Counter or communications runtime. Those repositories are for targeted reuse
with provenance and regression testing. Do not rewrite Josie's text, layouts,
identity metadata, or design choices. Avoid stubs and fabricated pass claims.

Do not auto-install optional browser, GPU, model or Node dependencies on app
startup. Core operation is offline-first. Treat `data/secure`, `data/users.db`,
private accounts, vaults and Blackbox recordings as runtime data, not code.
Never place them in public artifacts. The canonical PubPartner Alex vessel is
not interchangeable with a recovered donor. Preserve its SHA-1 Git blob ID
`96fa66a728d07d5ff43b0d3d7fc17a466765cec1`.

Each change needs: reason, exact paths, source provenance, targeted tests,
regression checks, and a clear tested/untested ledger. Preserve the previous
version before editing. Windows commands must work with PowerShell 5.

Next goal: **fully commission the Foresight Counter inside Build**, not
implement disconnected features in another repository. Verify real launch,
menus, five distinct tray sizes, 2i hosting, file open/save/reopen, rollback on
failed write, quit and restart, graphics compatibility mode, and actual UI
behavior. Don't count a route as a working service or a DOM mock as production.

## User manual (added 2026-12-04 at the owner's direction)

`USER_MANUAL.md` at the repository root is the official user manual. This applies to every contributor: AI, person or
organization.

1. When you build or change anything a person needs to know how to use in the program, add or update its entry in
   the same piece of work. One entry for each feature and function.
2. Say how to reach it, how to use it and how to troubleshoot it. Check each statement against the running code.
   It must be accurate and current to your contribution, and say what was and was not tested.
3. Sign and date every entry you submit, with enough to trace it (branch, commit, session). When you change an
   entry, add your own signed, dated line and keep the earlier ones.
4. If the feature is not yet in the branch the manual is on, say so in the entry.
5. Do not add a table of contents or reorder entries. Placement is decided later with the owner.

The owner's words, 2026-12-04: "make an entry for every feature and function that you were working on ... you're
responsible for making sure that information is in the manual and is accurate, current to your contribution ... We
should add this to the workflow overall." And: "make sure every entry is signed and dated by the AI or person or
entity that submits it, so we can easier track its creation and other information we may need later."

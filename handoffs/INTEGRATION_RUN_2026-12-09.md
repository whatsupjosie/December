# Integration run: one program, three branches (started 2026-12-09)

This is the living ledger for one continuous run. It lives on `parts-assembly`, because the run is work in progress. Whoever works on it reads this whole file first. After each step, they update the **Cursor** and append to the **Progress log**. Written for a cold reader by Claude (Opus 5.5), session https://claude.ai/code/session_013UWB24RoKpBUHrxB475eKF.

Labels: RAN = run and seen. READ = opened and read. COUNTED = measured by a git command, not read. GUESS = reasoning, not checked.

## The owner's design (her words, unchanged; this is the spec)

2026-12-09: "Those are the 3 branches that are supposed to be in main assembly. There's in December, there's supposed to be 3 branches. Main assembly, parts assembly, archive. In main assembly, we're supposed to have the build. That's it. Parts assembly, things that we're working on. When we're done working on them, we're supposed to integrate them. Once they're integrated, they're supposed to go to archive. It's really fucking simple, and I laid this out already."

Also 2026-12-09:
- "if it's ready integrate it for God's sakes don't just park it there"
- "You're supposed to be integrating it all into one fucking program, not just making another pile."
- "Why are you making this another separate branch? That's the exact opposite fucking point I'm trying to make!"
- On deleting two leftover branches: "No, those files you put into archives. That's one of the folders that's supposed to be in main assembly."
- "Not in one turn. Pace yourself. I don't want you to get confused or lost, or fall down a rabbit hole or lose context."

From 2026-12-02 (main-assembly docs/OWNER_DESIGN_IS_THE_SPEC.md): her original words are the spec. "Done" means verified through the real path: the real page, the real host, the real model, the prompt it actually receives.

So December is:
- `main-assembly`: the build, and nothing else.
- `parts-assembly`: pieces being worked on.
- `archive`: what has been integrated: the originals, and the records of how it got in.
- (`main` is untouched until main-assembly replaces it, by her decision.)

## Where December stands (COUNTED 2026-12-09, main-assembly `ba6565b2`)

- **`archive` branch: none existed when this was counted. Phase A made it (2026-12-09, tip `125ca309`; see the Progress log).** Before that, the archive was a separate repo, `whatsupjosie/parts-live-archive` (memory notes: created Nov 24), where earlier sessions had moved finished parts. That repo's whole history is now the start of `archive`; the repo itself is unchanged.
- **89 branches on GitHub instead of 3.**
  - 45 are already fully inside main-assembly. Their names are leftovers.
  - 26 hold work that isn't in main-assembly. They come to 16 pieces, because many are stacked (the map below).
  - The rest share no history with main-assembly: your program branches, and branches built on parts-assembly.
- **main-assembly is not "the build only".** It holds about 8,100 files. Among them: 523 handoff files, 401 evidence files, 148 recovery files, old run folders, and 156 reports and manifests at the top level. It started as a full copy of pre-dec's main, which carried the old pile.

## Rules

1. **Only the three branches.** Never create or push any other branch. Work in local clones of `main-assembly`, `parts-assembly` and `archive`, and push only those.
2. Never push to `main`. Never force-push. Push `main-assembly`, `parts-assembly` and `archive` by fast-forward only.
3. **Nothing is lost:**
   - A file leaves main-assembly or parts-assembly only after the same file (same blob ID) is pushed to `archive`, and that is checked.
   - Branch names on GitHub are not deleted unless she says yes.
   - Nothing on her machine is deleted.
4. Commit as Claude (`Claude <noreply@anthropic.com>`), never as Josie. End every commit message with the session's `Co-Authored-By` and `Claude-Session` lines.
5. **No GitHub Actions.** Don't use CI to test. Don't bring `.github/workflows/` files into main-assembly. The renderer line, studio-multicam-recording, studio-mocap-wiring, debug-all-systems and filament-foundry-art carry workflow files: archive those files, don't install them. main-assembly already has three (2i-beta-acceptance, 2i-chromium-smoke, camera-cadet-integration-gate). They aren't build, so they go to archive in Phase C.
6. Keep the Alex vessel blob `96fa66a728d07d5ff43b0d3d7fc17a466765cec1` (`data/pubpartner/vessels/alex.pubpartner`). After any whole-suite run, check `git status`, and restore the vessel and any rewritten screenshots with `git checkout -- <path>` before committing.
7. Alex's personal memories of Josie never go into Alex Core, System Alex or anything public. Systems say "the user".
8. Don't rewrite Josie's words, layouts or design choices. If her design and a branch disagree, her design wins. Ask her rather than choosing.
9. parts-assembly is never `git merge`d into main-assembly. Parts are copied by path (its PARTS.md says so).
10. PowerShell 5 syntax for any Windows command you give her.
11. For each installed piece, add a USER_MANUAL.md entry in main-assembly (the manual is part of the build), signed and dated, if a person uses it. The installed handoff (the record) goes to `archive`, not main-assembly.

## Setup that worked here (RAN 2026-12-09, Linux sandbox)

- `pip install --break-system-packages -r requirements.txt -r requirements-dev.txt`
- Browser tests here: the repo's Playwright expects Chromium build 1194, and this sandbox has 1243. Shim (RAN; it made `tests/test_pubpartner_connections.py` go from 4 failed to 30 passed):
  - `mkdir -p /tmp/pwb/chromium_headless_shell-1194/chrome-linux`
  - `ln -s /opt/pw-browsers/chromium_headless_shell-1243/chrome-headless-shell-linux64/chrome-headless-shell /tmp/pwb/chromium_headless_shell-1194/chrome-linux/headless_shell`
  - Then run pytest with `PLAYWRIGHT_BROWSERS_PATH=/tmp/pwb`. Some tests read `PLAYWRIGHT_CHROMIUM_EXECUTABLE` instead; `/usr/bin/google-chrome` exists. From an earlier session (not re-run here): WebGL in Chrome needs `--use-angle=swiftshader --enable-unsafe-swiftshader`.
- **Browser tests that use `production_browser` (in `tests/test_production25d_browser.py`) launch with `chromium_sandbox=True`. As root in this sandbox that launch fails, and pytest reports the tests as SKIPPED ("Chromium unavailable"), not failed.** Fix (RAN 2026-12-10; changes nothing in the repo): make `/tmp/pwb/chrome-nosandbox`, a two-line bash script that runs `exec /opt/pw-browsers/chromium_headless_shell-1243/chrome-headless-shell-linux64/chrome-headless-shell --no-sandbox "$@"`, `chmod +x` it, and set `PLAYWRIGHT_CHROMIUM_EXECUTABLE=/tmp/pwb/chrome-nosandbox` as well as `PLAYWRIGHT_BROWSERS_PATH=/tmp/pwb`. Always check the pytest summary for "skipped".
- Two recording browser tests fail on clean main-assembly in this sandbox, at `tests/test_participant_audio_browser.py:127`: `test_two_peers_mix_controls_separate_durable_stems_and_original_server_export` and `test_independently_admitted_guests_mix_record_reconnect_and_export`. The studio stops the take with "Local saving cannot keep up" because each save takes 2 to 3.7 s inside the busy studio page here (1.4 ms on an idle page). Measured 2026-12-10; details in archive `branches/participant-audio-generation-fix/INSTALLED.md`. Compare them against clean main-assembly; don't count them as new.
- One known environment failure: `tests/test_pubpartner_menus_browser.py::test_workspace_import_restores_appearance_and_rejects_partial_layout` logs "Chromium sandboxing failed!". It fails the same way on main-assembly `91779538`.
- Also present: cargo 1.97, node 22, ffmpeg 6.1.
- Long pytest runs: write output to a file and wait for it. The sandbox's tool call times out at 2 minutes. Whole-suite runs take several minutes per chunk.


## The steps, in order

**Phase A: make the archive branch (one session).** DONE 2026-12-09, `archive` at `125ca309`. Step 1 was done differently on purpose, as the Progress log says: instead of an orphan with only the latest files, `archive` took parts-live-archive's whole history (its own root, still sharing nothing with main-assembly), so its commit IDs, which 20 main-assembly handoffs quote, resolve inside December.
1. Create `archive` in December as its own set of files, the way parts-assembly is (`git checkout --orphan archive`).
2. Copy in the whole `whatsupjosie/parts-live-archive` repo at its own paths, plus a README that says where it came from (that repo's commit ID). Check that the tree matches.
3. Leave the parts-live-archive repo as it is (rule 3).
4. Push `archive`.

**Phase B: the 16 pieces (one session each), using the readiness test and the map below.**
- **Ready:** integrate into main-assembly (merge the piece's branch locally into your main-assembly clone, test, push main-assembly). Then archive the original: on `archive`, add `branches/<branch-name>/` with the branch's own commits as `git format-patch` files, a README (tip commit, date, authors, what went into main-assembly and at which commit), and the installed handoff.
- **Still being worked on:** put it in parts-assembly the way it already does parts (`patches/<name>/` plus a PARTS.md entry). Row 5's desk-framing fix is already there, as PARTS.md item 25.
- After either, the branch's work lives in one of the three branches. Its name goes on the "names to remove" list below.

**Phase C: main-assembly holds only the build (one chunk per session).**
1. Working definition of "build", Claude's reading, for her to correct: what the program needs to run, be tested and be used. That is the host and launchers (main.py, run_*.py, start and START files), modules/, companion_support/, pubpartner/, static/, 2i/, assets/, bin/, rust_crate/, config/, shipped data/, tests/, conftest.py, the tools the program or tests call, the requirements files, USER_MANUAL.md, and the instruction files AIs read (CLAUDE.md, AGENTS.md, WORKFLOW.md, README.md, STATUS.md).
2. Not build: handoffs/, evidence/, recovery/, old run folders (run2_rust, run3_bridge, run5_*), experiments/, saved-workflows-inactive/, patches and .patch files, top-level reports, audits, manifests and merge logs, and docs that are records rather than instructions.
3. For each chunk:
   - check references first: search code, tests and pages for each path, because some tests read or write under handoffs/
   - copy the chunk to `archive` at the same path, push it, and check the blobs
   - remove it from main-assembly, fix links in instruction files to point at `archive`
   - run the tests and push.
4. Suggested order: evidence/, recovery/, old run folders, top-level reports, handoffs/ (last; it is the most referenced).

**Phase D: the other branches (one session).**
- **Program branches:** `2i`, `alex`, `blackbox`, `code-collector`, `iteration-wallet`, `pubpartner`, plus `claude/eq-prep-2026-11-27` (built on alex). Main-assembly's WORKFLOW.md quotes her earlier design: "Their own folders are for them, so they are separate individuals ready to go and do what we need without everyone else's baggage." That conflicts with "3 branches", so ask her which stands. Don't move them until she answers. **ANSWERED 2026-12-10: the six program branches stay, beside the three. Her words are in "Her answer on the program branches" below. Don't move them into `archive` or fold them into the three.**
- **Branches built on parts-assembly:** `claude/parts-*`, `claude/pubpartner-*`, `camera-operator-hardening-2026-12-03`. Check that each one's content is in parts-assembly. If it's missing, add it there per rule 9, then add the name to the list.
- **The 45 branches already fully inside main-assembly:** nothing to move. Write one record on `archive` (`branches/MERGED_INTO_MAIN_ASSEMBLY.md`: name, tip commit, date), then add them to the list.
- **Then show her the "names to remove" list.** Branch names come off GitHub only if she says yes (rule 3).

## How to decide "ready" for a piece

It's ready only when all of these hold:

1. **Its own words don't hold it back.** Read its handoff(s). If it says held, blocked, unverified or not accepted, the stated blocker must be fixed and proven in this run, or the piece is not ready.
2. **Her words agree.** Read her original design words for that feature first: memory notes, design docs and the handoffs that quote her. If the branch built something she didn't ask for, or contradicts her, it is not ready. Write down the difference and ask her.
3. **It merges onto current main-assembly**, with every conflict resolved so both sides keep working. Main-assembly may already hold part of it by copy (see "same_in_MA" below). Never let an older branch overwrite newer main-assembly work.
4. **Tests pass:**
   - its own tests
   - the tests for every area it touches, with real-browser tests via the shim
   - no new failure compared with clean main-assembly. Compare by running the same tests on a worktree of `origin/main-assembly`.
5. **It works through the real path:** the real host (`main.py`), the real page in Chromium, and the real prompt for anything that reaches a model. A route that exists, or a test of an isolated piece, doesn't count as working.

If it isn't ready, don't merge it. In the ledger, write what is missing and what would make it ready. Then move to the next piece. Don't spend the run on one blocked piece.

## The map (COUNTED 2026-12-09 against main-assembly `6f55e028`)

"Ahead" means commits not in main-assembly. "same_in_MA" means changed files whose exact content is already in main-assembly (probably copied in by path). "differs" means the file exists in both but the content is different, which can just mean main-assembly kept working on it afterwards. "missing" means the file isn't in main-assembly at all.

Many branches are stacked inside each other, so integrate the **tip** of each line, and its lower branches come with it.

| # | Piece (tip branch) | Contains | Ahead | Files: same / differs / missing | What it says about itself (READ from its commits and handoff names) |
|---|---|---|---|---|---|
| 1 | `participant-audio-generation-fix` | | 2 | 0 / 1 / 1 | Guard participant mic disconnect by connection generation, plus a regression test. **DONE 2026-12-10: in main-assembly (`27c0d7ca`, manual `502cc662`), original on archive (`55d8b42b`).** |
| 2 | `claude/studio-debug-2026-12-06` | | 4 | 0 / 4 / 1 | Sound files and mic stop together with the take; stage redraw eased while saving. Handoff `handoffs/STUDIO_DEBUG_2026-12-06.md` |
| 3 | `chatgpt/shared-eq-human-context-2026-12-09` | | 1 | 0 / 16 / 10 | "Share contextual EQ guidance and preserve qualified personal lessons". Made today, before the peekaboo work went in, and touches the same EQ area. Check rule 7 (Alex's memories of Josie) and reconcile with `companion_support/play_frame.py` |
| 4 | `capture/performance-fidelity-2026-12-06` | | 12 | 0 / 4 / 5 | Facial geometry tests; Alex's advisory role in performance reviews. Handoff `handoffs/ALEX_PERFORMANCE_FIDELITY_2026-12-06.md`. Another branch says the capture engine was "reconciled from" it, so part may already be in |
| 5 | `claude/studio-desk-framing-2026-12-09` | `chatgpt/studio-live-performer-2026-12-08` | 3 | 0 / 7 / 26 | Webcam drives Studio performers; limbs move only when both ends are in the picture. Handoffs `STUDIO_LIVE_PERFORMER_2026-12-08.md`, `STUDIO_DESK_FRAMING_2026-12-09.md` |
| 6 | `claude/camera-cadet-live-2026-12-05` | | 4 | 1 / 7 / 1 | "Camera Cadet never waits"; Rust mirror coalescing; typewriter bottom-row keys (main-assembly already has a commit "Let clicks reach the lower 2i typewriter keys": check for a duplicate) |
| 7 | Renderer and recording line. Tips: `chatgpt/day-audit-2026-12-09` and `chatgpt/studio-mocap-wiring-2026-12-06` (2 commits of its own: hand and face tracking through mocap) | rust-receiver-authority, renderer-continuous, renderer-stage, studio-multicam-recording, recording-reconciliation | 19 + 2 | 0 / 29 / 54 | The biggest and riskiest piece. Follow `handoffs/MAIN_ASSEMBLY_EXECUTION_QUEUE.md` (in main-assembly; day-audit has a newer copy). Today's manual entry (ChatGPT) says the native multicamera recorder is "held in parts-assembly: a real delayed-resume test still exceeds its existing synchronization bound." The renderer handoff says Windows and real GPU are unverified. Do it in substeps, one branch level at a time, lowest first |
| 8 | Walking girl line. Tip: `walking-girl-shape-lab-2026-11-30` | walking-girl-rig, walking-girl-selectable, walking-girl-visual-benchmark | 7 | 10 / 18 / 14 | The rig has an installed handoff (`handoffs/installed/WALKING_GIRL_RERIG_2026-11-30.md`), so it is probably already in by copy. Shape lab and benchmark are experiments ("experimental comic render lab"). Decide per commit; an experiment isn't a program feature unless her words say so |
| 9 | `claude/avatar-from-image-2026-11-27` | | 7 | 69 / 10 / 3 | Mostly already in main-assembly. Bring over only what's missing or newer; never overwrite newer main-assembly files |
| 10 | `claude/primp-to-main-assembly-2026-11-27` | | 5 | 0 / 8 / 13 | Primp/Foundry side button with her brush and dress-form art; Energy Sphere in the Foundry |
| 11 | `gpt/fix-avatar-foundry-alpha-glb` | | 85 | 0 / 14 / 17 | Jouel jaw reset, stale dialogue on avatar switch, morph weights. Many near-identical commits; judge by the end state, not commit by commit |
| 12 | `gpt/filament-foundry-art-2026-11-28` | | 24 | 0 / 6 / 7 | Alpha studio walkthrough proof; adds a CI workflow (rule 5) |
| 13 | `claude/debug-all-systems-2026-12-06` | a merge of the Cricket network branch | 2 | 19 / 36 / 27 | "Debug all 15 systems one at a time: fixes, tests, ledger". Real fixes. Much of it may be superseded by later main-assembly work, so check each fix against current code |
| 14 | `debug-whole-program-2026-12-01` | | 2 | 0 / 0 / 2 | Whole-program commissioning runner and evidence plan (tooling) |
| 15 | `audit/option-c-engine-readiness-2026-11-27` | | 4 | 6 / 4 / 4 | Bubble Stack and engine hardening. Her memory notes say Bubble Stack is "on hold for now": ask before installing |
| 16 | `backup/camera-cadet-2026-12-04` | | 6 | 0 / 0 / 5 | A backup of Camera Cadet source and patches, not a feature. A record, not a feature: archive it in Phase B; don't install it into the build |


## Order and pacing

- Phase A, then Phase B row by row in table order, then Phase C chunk by chunk, then Phase D.
- One step per session: do it, record it, stop.
- If you notice yourself losing track (re-reading the same files, unsure what's done), stop. Write the Cursor and a plain note of where you are, and end the session.
- Never do the whole thing as one big merge or one big move.

## Owner decisions (collect here; don't block on them)

- ~~The program branches versus "3 branches" (Phase D).~~ Answered 2026-12-10, see below.
- The working definition of "build" (Phase C, item 1).
- Bubble Stack (row 15), and the walking girl experiments (row 8): build, or archive?
- Workflow files: archived, not installed (rule 5). Tell her.
- From the peekaboo work: the "my dog / my mom" heavy-grief false flag (main-assembly `companion_support/conversation_pacing.py`, `GriefWeightDetector.HEAVY_SIGNALS`).
- (Added 2026-12-10, a question, not a blocker.) The 2.5D Studio stops a recording when 8 chunks wait to be saved ("Local saving cannot keep up"). In this sandbox that happens about 14 s into a take with two guests, because saving inside the busy studio page is very slow here. Has she seen that message on her laptop? If yes, it is a real problem, not only the test machine.

## Her answer on the program branches (2026-12-10, Pacific time; her words, unchanged)

Asked in the main chat whether the six program branches (`2i`, `alex`, `pubpartner`, `blackbox`, `iteration-wallet`, `code-collector`) fold into the three or keep their own. Her messages, in order, copied exactly:

- 8:34 PM: "Thank you for reminding me. Yes, because those are not just program features, they are featured programs designed to operate and possibly even sell separately as well as all together in a bundle. Those do get their own folder."
- 8:34 PM: "Although the build in main assembly, the main build, is the whole group of them integrated together. And then each one in the individual folders is standalone. Although, of course, instantly compatible."
- 8:35 PM: "Right, but not an identical fit, because while working inside of Pubcast, they have to be slaves. They need to be able to work independently. Without ever meeting Pubcast, but drop in seamlessly if they do."
- 8:36 PM: "Actually, I take that back. Tell me if I'm wrong. They do need to be identical. They just need to be able to stand alone. They don't have to be different. I mean, is there a reason that it would be better if they are different? That if we have an unseparatable, completely dependent version built into Pubcast, and then of course standalone versions that are slightly different. I mean, no more or less features, but perhaps designed differently for better function."
- 8:37 PM (after Claude suggested identical code that checks at startup whether PubCast is there): "Right, and of course the sign-in have to match."

What that means for every AI (Claude's reading of the words above; if the code forces a choice her words don't settle, ask her):

1. December keeps `main-assembly`, `parts-assembly` and `archive`, plus the six program branches. The six are not leftovers; they are not archived and not folded in.
2. `main-assembly` is the whole bundle, all programs integrated together.
3. Each program branch holds that program standalone: it runs without PubCast, from its own branch.
4. The code is identical in both places. One program, not two versions. At startup it checks whether PubCast is there: if not, it runs everything itself; if yes, it defers to PubCast and drops in.
5. The sign-in matches: the same account works standalone and inside PubCast.
6. A program branch keeps the same file at the same path as `main-assembly` (copied by path, never `git merge`d; each branch's BRANCH.md says so). A change to a program is made in `main-assembly` and copied to its branch, or the other way round, so the two never drift.

Recorded 2026-12-10 by Claude (Opus 5.5), thread "Make 2i run on its own and drop into PubCast". 2i is the first program done this way; its record goes in the Progress log.

## Names to remove (only after her yes)

Already fully inside main-assembly (COUNTED 2026-12-09): `backup/main-before-assembly-2026-12-03`, `camera-cadet-audit-2026-12-04`, `camera-cadet-integration-2026-12-04`, `claude/affect-v2-2026-11-30`, `claude/ai-choice-2026-12-02`, `claude/ai-menu-2026-11-30`, `claude/alex-live-test-2026-12-02`, `claude/alex-reads-the-room-2026-12-02`, `claude/cricket-desk-fixes-2026-12-07`, `claude/cricket-network-2026-12-04`, `claude/design-is-the-spec-2026-12-02`, `claude/dog-program-2026-12-01`, `claude/eq-hughes-research-2026-12-02`, `claude/eq-on-2026-12-01`, `claude/eq-small-model-test-2026-11-29`, `claude/eq-step0-provable-turns-2026-12-02`, `claude/gemma-default-2026-12-08`, `claude/husky-library-2026-11-30`, `claude/integration-2026-12-09`, `claude/integration-run-handoff-2026-12-09`, `claude/lock-in-2026-11-30`, `claude/manual-cricket-desk-2026-12-07`, `claude/nudge-connector-bridge-2026-12-08`, `claude/parts-finish-2026-11-30`, `claude/parts-integration-2026-11-29`, `claude/parts-tuneup-2026-11-29`, `claude/pause-button-2026-12-05`, `claude/peekaboo-eq-principle-2026-12-09`, `claude/peq-observer-2026-12-01`, `claude/peq-pubpartner-page-2026-12-02`, `claude/peq-symptoms-2026-12-01`, `claude/pubpartner-integration-2026-11-29`, `claude/pubpartner-memory-abc-2026-11-30`, `claude/pubworld-speaking-nametags-2026-12-09`, `claude/reconstruction-resolution-2026-12-06`, `claude/rerig-tool-to-main-assembly-2026-11-30`, `claude/two-player-world-2026-11-30`, `claude/user-manual-2026-12-08`, `claude/vdi-chat-and-memory-decision-2026-12-01`, `claude/walker-voice-2026-12-09`, `claude/walking-girl-animations-2026-12-01`, `cricket-network-2026-12-03`, `rust-program-authority-2026-12-05`.

Integrated in this run (work in main-assembly, original on archive `branches/<name>/`): `participant-audio-generation-fix` (2026-12-10).

## Cursor

Next step: Phase B, row 2: `claude/studio-debug-2026-12-06` (read its handoff `handoffs/STUDIO_DEBUG_2026-12-06.md` on that branch first). Phase A and Phase B row 1 are done. Nothing else in Phases B to D has been started.

Row 2 touches recording ("Sound files and mic stop together with the take; stage redraw eased while saving"). The two recording tests above already fail on clean main-assembly in this sandbox because saving falls behind. Run them on clean and merged, and compare where they fail and the save timing (archive `branches/participant-audio-generation-fix/evidence/pw_console_log.py` logs it with `PW_CAPTURE_WATCH=1`). If row 2 changes that timing, say so.

Separate from Phases B to D (added 2026-12-11): 2i is the first of the six program branches made standalone, per her answer above. main-assembly `2ca7404` and `2i` `fbee39c`. The other five program branches are not started. Don't redo 2i; see the Progress log entry of 2026-12-11.

Before you start, know this (RAN 2026-12-09, 22:00 to 22:30): another AI is committing to `main-assembly` and `parts-assembly` tonight under the author name `whatsupjosie` (main-assembly `914ee969`, parts-assembly `5487600`, `b547d07`, `3acc2d31`). Fetch both branches fresh right before you merge or push, and expect a push to be refused if it moved; fetch again and redo on top, never force. `archive` is about 65 MB of history; to add files to it, `git fetch --depth 1 origin archive` is enough.

## Progress log

- 2026-12-09, Claude (Opus 5.5): wrote this ledger on parts-assembly and the run prompt (`handoffs/INTEGRATION_RUN_PROMPT_2026-12-09.md`, next to it). An earlier draft of both was in main-assembly at `d51c86a1` and `ba6565b2`; this replaces it, and main-assembly keeps only a pointer. Already installed tonight, before this run: the peekaboo principle and Alex's December 1 and 2 EQ branches (main-assembly `6f55e028`; its record is `handoffs/installed/PEEKABOO_AND_ALEX_EQ_INSTALLED_2026-12-09.md` in main-assembly, which goes to archive in Phase C).
- 2026-12-09 22:30, Claude (Opus 5.5), session https://claude.ai/code/session_013UWB22nvWkZD1tA3TZUG46: **Phase A done.** Made `archive` in December and pushed it (new branch, no force). Tip `125ca309b1fcc1f977fcffc26dd773730df50925`.
  - What it holds: `whatsupjosie/parts-live-archive` `main` at `3dc6f87a5d7f8396d85b936f6d65b91d5ad30485` with all 19 of its commits and IDs (root `ae6add26`, "Archive Liar's Dice"), plus one commit of mine adding `ABOUT_THIS_BRANCH.md` (where it came from; her three-branch words). That repo's `README.md` stays as it was; nothing else was added.
  - Why not the literal step 1 (`--orphan`, latest files only): 20 handoffs in main-assembly quote parts-live-archive commit IDs. Bringing the history keeps those IDs findable inside December, and nothing of that repo is left only outside December. It still shares no history with main-assembly or parts-assembly (RAN: no merge base; GitHub had no record of `ae6add26` in December before the push).
  - Checked (RAN): parts-live-archive's other five branches each have zero commits not in its `main`, so `main` is the whole repo. The tree at `3dc6f87a` in `archive` is the same tree object as the source (`3ac49c13`). All 5,159 entries match by mode, blob ID and path; the tip adds only `ABOUT_THIS_BRANCH.md` (5,160 files). Read back from GitHub: tip `125ca309`, tree `1a0f3541`, both equal to local. No Git LFS in that repo. Its `.github/workflows` files are only inside vendored Rust crates (`renderer-crates-vendored/files/rust_crate/vendor/*/`), not at the root, so GitHub can't run them.
  - Left unchanged: the `whatsupjosie/parts-live-archive` repo (she gave permission to change it tonight; this step didn't need to), `main`, `main-assembly` (`914ee969`), and every other branch. No tests run: this step changed no code.
  - Found, not part of this run (READ, not fixed): in parts-assembly `3acc2d31` (the other AI, 22:16, "Sweep: account Word recovery and stage Base/Horizon policy"), `REPOSITORY_SWEEP.md` is no longer readable text. It went from 718 lines of UTF-8 (215,219 bytes at `b547d074`) to 150,060 bytes of binary with 55 null bytes. Most of it is the real text shifted by half a byte behind 46 junk bytes; it breaks again about halfway, and about 200 lines of the old file don't come back. The last good copy is at `b547d074`. Owner decision: whether Claude restores it, or the AI that wrote it does. **Closed 2026-12-10: the other AI (ChatGPT) restored it itself in `6a3e1b5b` (22:18, "Restore complete repository sweep checkpoint"). It is readable UTF-8 again, 722 lines. Whether its content matches the old 718 lines plus intended additions was not checked.**
- 2026-12-10 00:30, Claude (Opus 5.5), session https://claude.ai/code/session_013UWB22nvWkZD1tA3TZUG46: **Phase B row 1 done: `participant-audio-generation-fix` is integrated.** (Josie said "Continue" in the same session after Phase A, so this ran in the same session.)
  - What: a late `ended` event from a retired participant microphone no longer closes its replacement (`static/participant_audio.js`, `join()`), plus `tests/test_participant_audio_generation.cjs`.
  - main-assembly: merge `27c0d7ca` (no conflicts, onto `914ee969`), manual entry `502cc662` ("Sending your microphone to a production (participant audio)", the first entry for that page). Pushed by fast-forward `914ee969..502cc662`, read back from GitHub.
  - archive: `branches/participant-audio-generation-fix/` at `55d8b42b`, containing the two commits as format-patch files (RAN: they rebuild the branch's tree `ca6fe4ff` on `4c211415`), README, `INSTALLED.md` (the full tested/untested record) and `evidence/`. Pushed by fast-forward `125ca309..55d8b42b`, read back.
  - Tests (RAN, both copies, with the no-sandbox launcher above): the new test passes merged and fails on clean. Node: 8/8 merged, 7/7 clean. Participant-audio Python files: 24 passed and 2 failed on merged; the same 2 fail at the same line on clean, for the measured save-backlog reason (Setup section). One mute test hung once in the long clean run; alone, 3/3 passed on each copy; cause not established.
  - Real path (RAN): real host with sign-in, real director and participant pages, the page's own buttons. On clean, the old mic's late `ended` cut the participant off and the director lost them; on merged, both stayed connected, and ending the current mic still disconnected. The `ended` event was sent by hand and the mics were test tones. Not tested: Windows, phones, a real unplug.
  - Also: the `REPOSITORY_SWEEP.md` question from Phase A is closed (the other AI restored it). The other AI pushed parts-assembly `892392ff`, `968f0e7c`, `5abe7020` meanwhile; they don't touch this ledger.
- 2026-12-11 05:20 UTC (Dec 10, Pacific), Claude, thread "Make 2i run on its own and drop into PubCast": **2i program branch made standalone (her answer above: identical code, startup switch, matching sign-in).** Not a Phase B row; Phase B row 2 is still next.
  - main-assembly `2ca7404` (fast-forward from `502cc66`): `2i/open_2i.py` checks for PubCast on port 8000 and opens 2i inside it if it runs; otherwise it starts new `2i/standalone_host.py`, which serves the same editor with PubCast's own `modules/auth.py`, `auth_routes.py`, `userdb.py` and `writers_room.py` on PubCast's data folder (`reach_userdata`, run_reach.py's default), and holds that folder with `modules/data_folder_lock.py`. Without fastapi/uvicorn or with `--offline`, it opens the old offline editor at `/standalone`. Also: `2i/requirements-2i.txt`, `tests/test_2i_standalone_host.py` (10 tests), `reach_userdata/` added to `.gitignore`, the "2i Hand" font now served on its own and offline (it was a 404), USER_MANUAL.md entry "Opening 2i on its own".
  - 2i branch `fbee39c` (fast-forward from `02c4974`, no merge): every path in its new `BRANCH_FILES.txt` (272) is byte-for-byte main-assembly `2ca7404`. `BRANCH.md` rewritten (her quote kept): how 2i starts, the PowerShell copy command, tests that need main-assembly or the pubpartner branch. Files only the 2i branch has are kept.
  - RAN: real launcher plus real `run_reach.py` on one data folder, by HTTP (not a browser): account made in 2i alone signs in to PubCast (its token too); a manuscript saved alone is in PubCast; PubCast's second revision is back in 2i alone; launcher defers to the real PubCast; the lock refuses both ways with a message naming the holder. Launcher tests: main-assembly 25 passed, 1 skipped; 2i branch alone 25 passed, 2 skipped. The 31 other 2i test files on main-assembly gave identical results before and after (50 passed, 24 failed, 53 errors, 154 skipped on both; the failures are almost all "no Chromium").
  - NOT RAN: any real browser. This container has no Chromium (`/opt/pw-browsers` is empty, unlike the Setup section above) and its network rules refuse `cdn.playwright.dev` and `playwright.download.prss.microsoft.com` (HTTP 403), so `playwright install chromium` fails. Not run: Windows, PowerShell 5, `Open 2i.cmd`.
  - Owner decisions: the Windows desktop app (`tools/desktop-2i`, only on the 2i branch) still opens the offline editor with no sign-in; `2i/START_HERE.md` still describes only the offline launcher (left as written).
  - 2026-12-11 05:35 UTC, same thread, RAN in a real browser (the session's own cloud Chromium, not Playwright), 2i branch `fbee39c` served as static files through raw.githack.com, so with no 2i or PubCast server behind it: `2i/writers-room-v22.html` and `2i/preview-standalone.html` load and draw (lined page, menus, toolbars); typing works (word count 9 after one sentence); spell check underlines a misspelling ("jumpd"); Typewriter view switches the page to the typewriter layout; leaving the page with unsaved text raises the browser's "leave page?" warning. Expected on a static host and seen: "2i could not establish its account: Reach returned 404", Save disabled, "Saving…" never finishes, the typewriter keys frame is a 404 (it is a server route). Sign-in, saving to the account and the PubCast switch need the server, so they were checked by HTTP only (above). Not seen: console messages (withheld by the browser tool).

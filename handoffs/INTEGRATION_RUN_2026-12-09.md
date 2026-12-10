# Integration run: get every finished piece into main-assembly (started 2026-12-09)

This is the living ledger for one continuous run. Whoever works on it reads this whole file first. After each piece, they update the **Cursor** and append to the **Progress log**. Written for a cold reader by Claude (Opus 5.5), session https://claude.ai/code/session_013UWB24RoKpBUHrxB475eKF.

Labels: RAN = run and seen. READ = opened and read. COUNTED = measured by a git command, not read. GUESS = reasoning, not checked.

## Why this run exists (the owner's words, unchanged)

- "Yes you can modify December and if it's ready integrate it for God's sakes don't just park it there".
- "why is there so much stuff that is done that you say is ready to be committed which is why you apparently put it there in the first place but none of it's wired on integrated and working"
- "Integrate them. You thought they were ready before, right? If that's true, integrate all of them. Not in one turn. Pace yourself. I don't want you to get confused or lost, or fall down a rabbit hole or lose context. In fact, better idea. Write yourself a handoff and a prompt to integrate them in a continuous run."
- "You're supposed to be integrating it all into one fucking program, not just making another pile."
- From 2026-12-02 (docs/OWNER_DESIGN_IS_THE_SPEC.md): her original words are the spec. "Done" means verified through the real path she uses: the real page, the real host, the real model, the prompt it actually receives.

**The truth about "ready":** nobody has checked these branches for readiness. Claude said "about 30 branches" on 2026-12-09 after only counting them. Do not assume any branch is ready. Each piece gets checked, then either integrated or given a written reason.

## Rules for this run (all standing rules from the owner and the repo)

1. Never push to `main`. Never force-push anything. Never delete anything: no branches, no files, nothing on her machine.
2. **No new branches.** The owner, 2026-12-09, on seeing a task branch: "Why are you making this another separate branch? That's the exact opposite fucking point I'm trying to make!" So:
   - Work directly on `main-assembly` in your local clone, and push only `main-assembly`.
   - Push by fast-forward only: plain `git push origin main-assembly`, never `-f`.
   - Push only when the piece has passed. Work that hasn't passed stays local, uncommitted or in local commits, and is never pushed. To drop it: `git reset --hard origin/main-assembly`, local only.
   - To bring a piece in, merge its existing remote branch locally (`git merge origin/<branch>`). Don't create or push any branch, task or otherwise.
   - If main-assembly moved on GitHub while you worked, `git pull --no-rebase origin main-assembly`, retest, then push.
3. Commit as Claude (`Claude <noreply@anthropic.com>`), never as Josie. End every commit message with the session's `Co-Authored-By` and `Claude-Session` lines.
4. For each installed piece:
   - an installed handoff in `handoffs/installed/<PIECE>_INSTALLED_<date>.md`
   - a USER_MANUAL.md entry, signed and dated, if a person uses it (CLAUDE.md, "User manual")
   - a line in this file's Progress log.
5. **No GitHub Actions.** Don't use CI to test, and don't add new files under `.github/workflows/`. These branches add workflow files: renderer-continuous, renderer-stage, rust-receiver-authority, studio-multicam-recording, studio-mocap-wiring, debug-all-systems and filament-foundry-art. Leave those files out of the integration and list them under **Owner decisions**. main-assembly already holds three workflows (2i-beta-acceptance, 2i-chromium-smoke, camera-cadet-integration-gate). Leave them alone and list them too; removing them is a deletion, which is her call.
6. Keep the Alex vessel blob `96fa66a728d07d5ff43b0d3d7fc17a466765cec1` (`data/pubpartner/vessels/alex.pubpartner`). After any whole-suite run, check `git status`. Restore the vessel and any rewritten `handoffs/*` screenshots with `git checkout -- <path>` before committing.
7. Alex's personal memories of Josie never go into Alex Core, System Alex or anything public. Systems refer to "the user" (her rule). Check this on every EQ or Alex piece.
8. Don't rewrite Josie's words, layouts or design choices. If her design and a branch disagree, her design wins. Ask her rather than choosing.
9. `parts-assembly` is never `git merge`d into main-assembly. Parts are copied by path (`git checkout origin/parts-assembly -- <path>`). Its own PARTS.md says this.
10. PowerShell 5 syntax for any Windows command you give her.

## Setup that worked here (RAN 2026-12-09, Linux sandbox)

- `pip install --break-system-packages -r requirements.txt -r requirements-dev.txt`
- Browser tests here: the repo's Playwright expects Chromium build 1194, and this sandbox has 1243. Shim (RAN; it made `tests/test_pubpartner_connections.py` go from 4 failed to 30 passed):
  - `mkdir -p /tmp/pwb/chromium_headless_shell-1194/chrome-linux`
  - `ln -s /opt/pw-browsers/chromium_headless_shell-1243/chrome-headless-shell-linux64/chrome-headless-shell /tmp/pwb/chromium_headless_shell-1194/chrome-linux/headless_shell`
  - Then run pytest with `PLAYWRIGHT_BROWSERS_PATH=/tmp/pwb`. Some tests read `PLAYWRIGHT_CHROMIUM_EXECUTABLE` instead; `/usr/bin/google-chrome` exists. From an earlier session (not re-run here): WebGL in Chrome needs `--use-angle=swiftshader --enable-unsafe-swiftshader`.
- One known environment failure: `tests/test_pubpartner_menus_browser.py::test_workspace_import_restores_appearance_and_rejects_partial_layout` logs "Chromium sandboxing failed!". It fails the same way on main-assembly `91779538`.
- Also present: cargo 1.97, node 22, ffmpeg 6.1.
- Long pytest runs: write output to a file and wait for it. The sandbox's tool call times out at 2 minutes. Whole-suite runs take several minutes per chunk.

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
| 1 | `participant-audio-generation-fix` | | 2 | 0 / 1 / 1 | Guard participant mic disconnect by connection generation, plus a regression test |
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
| 16 | `backup/camera-cadet-2026-12-04` | | 6 | 0 / 0 / 5 | A backup of Camera Cadet source and patches, not a feature. Probably belongs in Parts-Live-Archive or stays as a record. Ask; don't install it into the build |

### Not part of this run (why)

- **Program branches:** `2i`, `alex`, `blackbox`, `code-collector`, `iteration-wallet`, `pubpartner`. These share no history with main-assembly on purpose. WORKFLOW.md: "Their own folders are for them, so they are separate individuals ready to go". `claude/eq-prep-2026-11-27` is built on `alex`.
- **Parts side:**
  - `parts-assembly` and the branches built on it: `claude/parts-*` (including `claude/parts-studio-desk-framing-2026-12-09`), `claude/pubpartner-*`, and `camera-operator-hardening-2026-12-03`.
  - Parts are copied by path (rule 9). PARTS.md on parts-assembly lists what's still there and why: Airlock, Camera Engine v2 and the VDI engine, each waiting on her or held as "dangerous" or "unusual" by her own rule.
  - A separate pass can re-check PARTS.md items against current main-assembly once rows 1 to 16 are done.

## Order and pacing

- Go in table order: small and independent first, the big renderer line in the middle, avatars after it, records last.
- One piece at a time.
- After each piece, commit the ledger update to main-assembly with that piece (same push), then stop and start the next piece fresh.
- If you notice yourself losing track (re-reading the same files, unsure what's done), stop. Write the cursor and a plain note of where you are, and end the run. The next run resumes from the cursor.
- Never run the whole table as one big merge.

## Owner decisions (collect here; don't block on them)

- The three existing workflow files in `.github/workflows/`, and the new ones the branches carry (rule 5).
- Bubble Stack (row 15), the Camera Cadet backup (row 16), and the walking girl experiments (row 8).
- From the peekaboo work: the "my dog / my mom" heavy-grief false flag (`companion_support/conversation_pacing.py`, `GriefWeightDetector.HEAVY_SIGNALS`).

## Cursor

Next piece: row 1, `participant-audio-generation-fix`. Nothing in this table has been started yet.

## Progress log

- 2026-12-09, Claude (Opus 5.5): rule 2 changed to "no new branches" at the owner's word. Two branches from tonight are fully contained in main-assembly and hold nothing extra: `claude/peekaboo-eq-principle-2026-12-09` and `claude/integration-run-handoff-2026-12-09`. Deleting them waits on her say-so (rule 1).
- 2026-12-09, Claude (Opus 5.5): wrote this ledger and the run prompt (`handoffs/INTEGRATION_RUN_PROMPT_2026-12-09.md`). Already installed tonight, before this run: the peekaboo principle and Alex's December 1 and 2 EQ branches (`handoffs/installed/PEEKABOO_AND_ALEX_EQ_INSTALLED_2026-12-09.md`, main-assembly `6f55e028`).

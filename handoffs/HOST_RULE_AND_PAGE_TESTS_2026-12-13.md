# The host can't be banned, and the Positions page tested in a browser (2026-12-13)

For a cold reader. Branch: `main-assembly`, built on `c110c33` (step 7d, another Claude session, pushed while this was being tested). Written by Claude Sonnet 5.5 (AI, Anthropic).

## What the owner said, unchanged

- "If no one is on duty, then that would imply that the host isn't there. If the host isn't there, then there'd be no session."
- "session, and the host can't be banned. The host can't be banned."

> **CORRECTION, same day: item 1 below was wrong and has been replaced.** The owner said she had used "host" for "owner". See "Correction" at the end. Do not protect Host or Director positions from bans.

## Done, and how it was checked (RAN unless marked)

1. **Host and director can't be banned, booted, chat-banned or let go from a talking-to** while they hold the position, by anyone, the owner included. The owner takes the position back first.
   - One definition of "host": `Positions.is_host` / `Positions.ban_refusal` in `modules/positions.py`.
   - Enforced in `GovernanceEngine.ban_user` (`modules/governance.py`, raises `BanRefused`; `main.py` turns it into 403), the chat-ban route (`modules/governance_routes.py`) and `_decide_talk` (`main.py`).
   - The same definition now drives "You can't mute the host.", so a director can't be muted either.
   - `tests/test_host_cannot_be_banned.py`: before the change the owner's permanent ban of a host and of a director returned 200; after, all 3 tests pass. Letting a host go from a talking-to: READ only, not run.
2. **Undo on a sign-in hold did not let the person back in.** The ordinary attempt limit had counted the same failures and refused with 429 for up to five minutes. Undo now clears it (`modules/auth_rate_limit.py`, `modules/auth_routes.py` `release_address`, `main.py`). The older live test restarted the server before pressing Undo, which hid this.
3. **The related events under a draft** were one long repeated paragraph. They are folded behind "Related events (N)" (`static/positions.js`).
4. **Positions page in Chromium.** The earlier note "none can be installed here" was wrong for this workspace. Chromium is at `/opt/pw-browsers`; install `playwright==1.63.0` to match it. `requirements-dev.txt` pins 1.56.0, which looks for a different build, and every browser test then **skips silently**.
   - `tests/test_positions_live.py`, `test_security_holds_live.py`, `test_auto_security_live.py`: 18 passed, none skipped (before these changes).
   - New `tests/test_security_page_browser.py`: Undo, Send this warning, Set aside; desktop, and Chromium's Pixel 7 emulation with touch. Both pass. Not a physical phone, and not Safari.
5. **Two copies on separate network machines** (copy B in its own Docker container with its own files and address): password sign-in on both, link by code, a browser signed in to B through `/login`, one press booted on both, and B refused to boot its host (through the older rule that protects position holders). Script kept outside the repo; it needs Docker.

## Not done

- **Windows and PowerShell 5:** not tested. A Windows build of Python run under Wine was planned; auto mode blocked the command that would have run it ("Undermining Oversight"), and no other route was tried. It needs the owner's say-so. Wine would not test PowerShell 5 in any case.
- A physical phone, and a screen reader.

## The "nobody on duty" question is closed

Step 7d (`c110c33`) records the owner's words, "There's never going to be nobody there because the hosts always there otherwise nobody turns the program on", and removed the per-room setting. Nothing further is waiting on her there.

## Whole test folder, after these changes (RAN, Linux, on `1c02649` plus these changes, before combining with step 7d)

4534 passed, 109 skipped, 7 failed, 15 errors (46 minutes). The 22 failing names were run again on `1c02649` without these changes: 21 fail there too. The other one, `tests/test_pubpartner_backup_isolation.py::test_live_cartridge_memory_is_consistently_snapshotted`, passed 3 of 3 when run alone both with and without the changes. In the full run it saw 3 database connections where it expects 2; it counts every `sqlite3.connect` in the process, so another test's leftover is the likely cause (not proven).

## Next step

Ask the owner for leave to run a Windows build of Python, with PubCast on it, under Wine.

## Correction: "host" meant the owner (2026-12-13, 15:38 to 15:40 Los Angeles time)

Her words, unchanged:

- "I should clarify, when I said the host can't be banned, that was a slight mistake. I was using the host interchangeably with the owner. If the host is someone other than the owner, then yes, the host can be banned."
- "If we say host in terms of who is hosting the session, then in that sense the host cannot be banned. Otherwise the entire session crashes. If we use host just to mean who is hosting the party, the event, well, if they're just hosting and the owner is there and it's their program and it's the one hosting the feed, then in that case the host can be banned."
- "whatever account the copy of the program is registered to is the owner."

Now (RAN): only the owner account is protected (`userdb.is_owner`, hooked to `GovernanceEngine.ban_refusal` in `main.py`). Host and Director positions can be banned. The director mute change in item 1 was undone. Before this the owner could permanently ban their own account (200, then refused everywhere).

Open, hers to decide: "You can't mute the host." (step 3, another session) still protects a Host position as well as the owner. It was not changed.

Also fixed (RAN, failed before, passed after): the owner could be put on someone's mute list whenever the owner had no walker window open, because `speech.is_host` only knew the owner from an open socket. It now asks `userdb.is_owner` as well. `tests/test_host_cannot_be_muted_live.py` covers it.

Two older tests muted the owner and now expect the refusal: `tests/test_speech_limits_live.py` ("anyone, even the owner" passed only because of the gap above) and `tests/test_walker_voice_live.py` (already failing at `147c280`; its speaker is now a guest, so personal mutes are still exercised).

RAN after the changes: host ban and mute, positions, security holds, auto security, security page in Chromium, linked copies, cricket, governance, speech, walker and two-player tests: 202 passed, 4 skipped (speech models not installed), 1 failed (the voice test), which passed after its update. The full test folder was NOT rerun after this correction.

## Windows run, under Wine (2026-12-13, approved by the owner: "Yes")

NOT real Windows. No PowerShell 5 check. Wine 10.0 in a container, Windows CPython 3.12.8, `main-assembly` at `fbffd54`.

Setup gaps, all in the throwaway copy only: numpy 2.1.3 (2.5.5 and others call `ucrtbase.crealf`, which Wine lacks; Wine 9.0 also lacks `CopyFile2`); packages downloaded outside Wine (Wine's own pip downloads failed).

RAN: started with `OPEN_REACH_WINDOWS.bat`; 16 end-to-end checks passed (first-run setup, password sign-in, owner-only ban rule, muting, Host can be banned, Positions page in Linux Chromium). All 433 test files, one at a time: 3251 passed, 97 failed, 214 skipped, 20 errors (browser tests skip: no Playwright on the Windows side; some errors are files that import it without skipping).

The 97 failures, sorted by reading one-line reasons (not each one investigated):
- about 50: FFmpeg not installed in the imitator.
- 6: Node or Git not installed.
- 9: backups refused "File changed while opening". FIXED, see below.
- 3: also fail on Linux, and on `1c02649` before today (two in `test_camera_fixes_2026_11_21.py`, one in `test_pubworld_doors.py`).
- the rest include: folder lock raising errno 0 (the code expects what Windows documents; likely Wine), backslashes in PubPartner migration report paths (would happen on real Windows; appears to be cosmetic), timeouts in three files (cause not found), and the missing renderer below.

FIXED: `modules/data_checkpoint.py` `_signature` now reads creation time from `st_birthtime_ns` on Windows (same meaning as the deprecated `st_ctime`). Under Wine, `tests/test_data_checkpoint.py` had 8 failures and now 28 pass, 3 skipped; the speech checkpoint test passes too. Linux: 34 passed. Whether real Windows ever showed this is UNKNOWN.

REAL GAP FOUND: the repo has `bin/ws_renderer` (Linux) and no `bin/ws_renderer.exe`, so the packaged Rust renderer is missing on Windows (`modules/rust_camera_runtime.py` line 115).

BLOCKED: auto mode refused unpacking FFmpeg, Git and Node into the imitator to rerun those tests ("Undermining Oversight"). Waiting on the owner.

NEXT: her answer on that; then a Windows build of the renderer; then the unexplained timeouts.

## "You can't mute the host" means the owner only (2026-12-13, 20:12 and 20:13 Los Angeles time)

Her words: "No, someone who only holds the host position is not the owner. They're not the big kahuna, as it were. It's an unfortunate accident of language that these words are the same, but they are. But in this case, they mean things that are very different. A guest who is assigned to the host position is not the same as the owner of the program, the one whose program is hosting the session." Then: "Make it simpler. All guests can be muted. The one person who is not a guest can't be muted."

Done: `main.py` sets `speech.is_host = userdb.is_owner`. Staff can still be muted. This closes the "Open, hers to decide" line above.

Seen, not mine, not changed: `tests/test_cricket_manual.py` fails at `f9ffaef` because the Cricket Cadets manual entry still names a "Don't film me" control on /walk that no longer exists.

## Rerun with FFmpeg, FFprobe, Node and Git in the imitator (approved by the owner: "Sure.", 2026-12-13 20:23)

Added to the throwaway Wine container only: FFmpeg/FFprobe (github.com/BtbN/FFmpeg-Builds, latest), MinGit 2.47.1 (github.com/git-for-windows), node.exe from npm `node-win-x64` 27.0.0-alpha.0.3.0.

RAN: the previously failing tests again: 68 passed, 32 failed. Then a fault in three test files was fixed (below) and 7 more pass. 25 still fail: folder lock errno 0 and backslash paths (`test_pubpartner_memory_abc.py`, `test_scope_reliability_audit.py`, 12 together), 3 that also fail on Linux, 2 needing `bin/ws_renderer.exe`, 2 needing Playwright, and 6 not solved (identity vault sharing violation, `/proc` use in memory debug, avatar re-rig file differs, capture report did not raise, 2i standalone folder hold, symlinked cartridge). The whole 433-file suite was not run again.

TEST FIX (not a program fault): `test_pubpartner_on_its_own.py`, `test_2i_standalone_host.py` and `test_pubpartner_cartridge_context.py` started a launcher with an unread output pipe; it filled and the launcher stopped ("did not answer"). PubPartner started by hand answered in about 16 s. Output now goes to a temporary file. Linux: 41 passed. Wine: 39 passed, 2 failed (the two listed above).

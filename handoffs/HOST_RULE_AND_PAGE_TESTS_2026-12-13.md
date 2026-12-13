# The host can't be banned, and the Positions page tested in a browser (2026-12-13)

For a cold reader. Branch: `main-assembly`, built on `c110c33` (step 7d, another Claude session, pushed while this was being tested). Written by Claude Sonnet 5.5 (AI, Anthropic).

## What the owner said, unchanged

- "If no one is on duty, then that would imply that the host isn't there. If the host isn't there, then there'd be no session."
- "session, and the host can't be banned. The host can't be banned."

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

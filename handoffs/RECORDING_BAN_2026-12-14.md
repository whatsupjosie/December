# Handoff: guests can't record unless the host lets everyone — integrated

Claude Opus 5.5 (AI, Anthropic), December 14, 2026, on `main-assembly`.

**Integrated into main-assembly in this commit.** Built straight into the running program; nothing was staged in
parts-assembly, so there is no original to move to the archive.

## What she asked for

Josie, December 13, 2026, 6:34 PM: "That's probably right. Guests should not be able to record unless the host lifts
that ban. Because the recording is for somebody's project, for somebody's work or aspirational hobby or whatever. So
unless they say everybody and anybody can record and tape whatever the hell they want, yeah, guests should be blocked
from recording."

Her filming rule the same evening, which this keeps: "The only place that cannot be filmed is the dressing room."
And: "even in the dressing room, we will keep the content of a conversation if it's run through Pubcast. We just
won't record." (Nothing here touches what is kept from conversations; only recording buttons.)

## Every way a guest could record, and what each does now

| Way to record | Before | Now |
|---|---|---|
| Studio recorder: `/api/recording/*`, `/api/studio/actions/recording.*`, `/api/recording/import` | moderator and above | unchanged (staff only) |
| Camera registration `/api/cameras/register` | moderator and above | unchanged |
| 2.5D studio upload `/api/studio25d/recordings` (new take) | moderator and above | unchanged |
| Slate takes | director or owner | unchanged |
| Stage page **REC** (`static/stage.html`, tab recording to a download) | anyone with the page | asks first; guests refused; stops if the ban comes back |
| 3D stage **REC** (`static/stage_3d.html`, canvas recording to a download) | anyone | same |
| Panoramic stage **REC** (`static/stage_panoramic.html`) | anyone (only showed "use OBS") | guests refused before that message |
| 2.5D studio **Record program** (`static/production25d_app.js`, local take and journal) | anyone | asks first; guests refused; stops if the ban comes back |
| Phone camera **Record** (`static/camera_connect.js`) | anyone (upload already staff only) | asks first; guests refused; stops if the ban comes back |

Looked at and left alone because they don't record: walking-page microphone (speech to text), speech client,
PubPartner voice calibration, the Foresight still capture of a tray, camera-move pose tools, choreography frames, the
mini console switcher, 2i's spoken preview. The mocap recording callback is never bound in `main.py`.

PubCast can't stop a screen recorder on someone's own computer, or a phone pointed at a screen. That limit is in the
manual entry and in the header of `static/record_permission.js`.

## Who counts as a guest (decided here, for her to correct)

- May record: the owner; moderator and admin accounts; a shoot's director and a gathering or event's host (new
  `record` authority in their presets, in the rooms their session covers); anyone the owner gives `record` by name.
- Guests: everyone else, **friend, crew and security accounts included**.
- Switch: per open session, flipped by whoever holds the new `open_recording` authority (director and host presets)
  or the owner. Starts off, ends with the session, kept across a restart (`positions.db`). For rooms no open session
  covers, the owner's own switch. Moderator and security-manager positions don't get it unless the owner adds it.
- Dressing room (`is_dressing_room`: dressing_room, dressing, avatar_foundry, dressing_*): nobody records, owner included.

## Files

- `modules/positions.py`: authorities `record` and `open_recording`; presets; `house` table and `anyone_records`
  column (old databases gain them on start); `recording_session`, `house_records`, `may_switch_recording`,
  `set_anyone_records` (audited RECORDING_OPENED / RECORDING_CLOSED), `recording_switches`, `may_record`.
- `modules/positions_routes.py`: `GET /api/positions/recording?room=`, `POST /api/positions/recording`
  `{session_id, anyone}`; `/me` gains `recording_switches`; owner's `GET /api/positions` gains `house_records`.
- `static/record_permission.js` (new): the pages' question, and a five-second watch that stops a recording on a clear
  no but not when PubCast is briefly unreachable.
- Pages: `static/stage.html`, `static/stage_3d.html`, `static/stage_panoramic.html`, `static/production25d.html` and
  `production25d_app.js`, `static/camera_connect.html` and `camera_connect.js`.
- Switch: `static/cricket_line.js` (Who may record, for the host or director), `static/positions.js` (owner page).
- Tests: `tests/test_recording_ban.py`, `tests/test_recording_ban_live.py`, `tests/test_record_permission_node.js`;
  `tests/test_capture_browser_contracts_node.js` now loads the real permission check, answered yes.
- `TESTS_A_PERSON_RUNS.md`: the browser checks for a person to run.
- `USER_MANUAL.md`: new entry "Who may record, and the host's switch to let everyone record".

## Tested before putting it in, and after

Before (untouched `main-assembly` at `6025760`, in a separate worktree):
- `tests/test_recording_ban_live.py`: **fails**, `/api/positions/recording` is 404 (no ban exists).
- `tests/test_recording_ban.py`: **fails**, the ban isn't in `modules/positions.py`.
- `tests/test_record_permission_node.js`: **fails**, `static/record_permission.js` doesn't exist.
- `tests/test_capture_browser_contracts_node.js`: passes.

After (this commit):
- `tests/test_recording_ban.py`: 7 passed.
- `tests/test_recording_ban_live.py`: passed, on a real `uvicorn main:app` with `PUBCAST_ENFORCE_AUTH=1`, real
  accounts, stopped and started again in the middle.
- `tests/test_record_permission_node.js` and `tests/test_capture_browser_contracts_node.js`: pass.
- Older tests touching positions, the Cricket and these pages: see the results line below.

Older tests (55 files that touch positions, the Cricket, the manual or these pages, browser tests left out), run on
the old code and on this commit: **403 passed, 27 skipped, 1 failed, 15 errors on both, the same ones.** The failure is
`tests/test_cricket_manual.py` (the Cricket Cadets entry names a "Don't film me" control the walking page doesn't
have; another task is removing that control). The 15 errors are `tests/test_reconstruction_e2e.py` (its reconstruction
job ends "failed" in this workspace). Neither touches recording permission.

## Not tested

- A real browser page: Chromium could not be installed here (the download hosts are blocked in this workspace), so
  the buttons were run with stand-ins for the browser, not pressed in a page.
- Windows or PowerShell 5; a phone; a screen reader.

These checks are on `TESTS_A_PERSON_RUNS.md` under "Guests can't record unless the host lets everyone".

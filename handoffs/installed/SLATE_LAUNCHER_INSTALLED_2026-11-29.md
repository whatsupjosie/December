# Installed: Production-slate launcher, crew only and off sign-in and profile pages (2026-11-29)

**Status: installed in main-assembly (commit 5988457 on `claude/parts-integration-2026-11-29`) and proven in a real browser. Copied to Parts-Live-Archive as `slate-launcher/`.**

## What it is

The studio slate adds a floating "Production slate" button to studio pages. Two behaviours, both her picks of Nov 26:

1. The button is shown to crew and to the people the open slate names, not to every signed-in account. Her words: "Both fixes, and performers too" and, on whether the roll call is enough for performers, "Roll call is enough". Sign-in has no performer role, so performers get the button when the director lists them on the roll call.
2. The overlay is not added at all to the sign-in page and the member profile/onboarding page.

## Where it came from

The parts-assembly folder `patches/slate-button-crew-only/`, which holds patches written against pre-dec `claude/studio-assembly-2026-11-23` at 2541c09.

- `fix-1-crew-only-launcher.diff` applied to main-assembly exactly as exported.
- `fix-2-exempt-sign-in-and-profile-pages.diff` and the combined diff did not apply: main-assembly had already extended `SLATE_EXEMPT_PATHS` for the Airlock-line guest pages. Fix-2 was rebased by hand: `/static/login.html` and `/static/human_profile.html` were added to the existing list, and nothing was removed. Its test was carried over as it was.

## What it changed in main-assembly

- `modules/studio_slate.py`: new `floor_crew(slate, identity)`; GET and POST `/api/studio/slate` also return `floor_crew`; two paths added to `SLATE_EXEMPT_PATHS`.
- `static/studio_slate.js`: one line, `launcher.hidden=!snapshot.floor_crew;`. Checked first that the slate snapshot is only ever set from that API response and that the live socket only says "changed" and triggers a refetch, so no code path can lose the key.
- `tests/test_studio_slate.py`: two tests carried over (`test_slate_launcher_is_for_crew_and_the_slate_s_own_people`, `test_sign_in_and_profile_pages_are_served_without_the_floor_overlay`).
- `tests/test_studio_slate_launcher_browser.py`: new, 12 tests in real Chromium against the real host with owner, crew, mod, viewer, guest and friend tokens.

## What was measured before installing

The overlap the original finding described (the launcher sitting on "Skip optional details" on a phone) no longer happens on main-assembly: at 390 px the launcher is at y 784 to 830 and the button at y 726 to 770. So this installs the two behaviours she chose; it does not fix that overlap, because it is already gone. The eight profile and onboarding browser checks the original notes said fail on the studio line (`test_human_profile_onboarding_browser.py`, `test_human_profiles_browser.py`) pass on main-assembly before and after.

## How it was proven (Nov 29, Linux cloud computer, Python 3.13, Playwright 1.56.0, real Chromium)

- Patched: `tests/test_studio_slate.py` and `tests/test_studio_slate_launcher_browser.py`, 22 passed.
- The same two files on untouched main-assembly (c961398): 9 failed, 13 passed. Failing there: a viewer, a guest and a friend each see the button; `/static/human_profile.html` (with and without `?onboarding=1`) gets the overlay; `/static/login.html` gets the overlay script; and the two carried-over unit tests. So the tests detect the change.
- One check does not discriminate: `/login` already had no overlay on main-assembly, so that case is a guard and not a proof.
- The profile and onboarding browser tests still pass (8).
- Full-suite comparison before and after: see "Whole test suite" at the end of this file.

## Not tested

- Windows and PowerShell 5.
- A real director's "show on every screen" roll call with several people on several devices.
- One thing worth knowing: a director's "show on every screen" roll call will not appear on the sign-in and profile pages. That is the stated cost of the exemption.

## Noticed, not changed

On the test host (sign-in not enforced, as in the other browser tests here), a signed-out visit to `/login` or `/static/login.html` keeps navigating between `/login?next=%2Fforesight` and `/foresight`. It was seen in the request trace while building the test and was not investigated, so it is not known whether it also happens when sign-in is enforced. A browser check of the signed-out sign-in page therefore races, and the sign-in test in this install asks the host for the page over HTTP instead.

## Where it plugs in

`SlateOverlayMiddleware` in `main.py` (already mounted) and `/api/studio/slate`.

## Whole test suite

All three installs of 2026-11-29 (Director Dock, slate launcher, studio long-take harness) and the PubPartner calibration test fix are one branch, `claude/parts-integration-2026-11-29`, so they were measured together. Machine: Linux, Python 3.13, 2 CPUs, Playwright 1.56.0 with real Chromium. Command: `python -m pytest -q --timeout=240` over the whole `tests/` folder.

- **Before** (untouched main-assembly c961398): 3553 passed, 5 failed, 14 errors, 11 skipped, 16 subtests passed, 53 minutes. This run shared the machine with my other test runs, so its timing-sensitive results are less reliable.
- **After** (this branch at 4e15ee9, with these handoffs not yet committed): 3570 passed, 6 failed, 14 errors, 11 skipped, 16 subtests passed, 52 minutes, nothing else running.

What changed between them, by test name (compared from the two junit files):
- 18 new tests, all passing: 4 in `tests/test_director_dock_browser.py`, 2 added to `tests/test_studio_slate.py`, 12 in `tests/test_studio_slate_launcher_browser.py`.
- `tests/test_pubpartner_menus_browser.py::test_calibration_answer_and_explicit_approval` failed before and passes after (the test race fixed in 4e15ee9; see `PUBPARTNER_INSTALLED_2026-11-29.md`).
- Two failures appear only in the after run, both timeouts waiting on a page: `tests/test_2i_format_matrix.py::test_images_display_rotate_and_keep_the_original[gif]` (10 s wait) and `tests/test_clacker_recording_browser.py::test_recorded_clacker_is_separate_silent_in_program_and_aligned_to_video` (15 s wait). Run again on their own afterwards, on an idle machine: the 2i GIF test passes on both the branch and untouched main-assembly; the clacker test fails on both (untouched main-assembly too), although it passed in the before run. So this branch did not cause the clacker failure, and its result depends on timing. The 2i GIF failure was seen once and passed on rerun; I did not find its cause, and I have no evidence it comes from this branch, but I did not prove that it does not.

Failing both before and after, so not from this branch:
- 14 errors, all `tests/primp_chromium/test_mirror.py`, at setup: "fixture 'page' not found". That folder needs the pytest-playwright plugin, which is not installed in the test environment, so those 14 tests never ran.
- `tests/test_admitted_guest_recording_browser.py::test_independently_admitted_guests_mix_record_reconnect_and_export` and `tests/test_participant_audio_browser.py::test_two_peers_mix_controls_separate_durable_stems_and_original_server_export`: fail on untouched main-assembly alone too (assertion about source tracks). Not looked into.
- `tests/test_studio_pete_speech.py::test_pete_speaks_and_returns_to_neutral`: fails on untouched main-assembly alone too. This machine has no `flite`, `espeak` or `espeak-ng`, so this is probably the machine, not the code; not confirmed.
- `tests/test_capture_engine_safety.py::test_a_paused_stretch_is_not_in_a_live_cameras_file`: failed in both whole-suite runs and passes on its own (a duration check that missed under load; not looked into).

For this part: its 14 tests (2 + 12) are among the 18 new ones; 9 of them fail on untouched main-assembly (see above). The 8 older tests in `tests/test_studio_slate.py` and the 5 in `tests/test_recorded_slate_sync.py` are in the 3570 and none is in the failure lists.


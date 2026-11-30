# Installed again: On-set mini console, and the mini console in Pub World (2026-11-29)

**Status: installed in main-assembly (commits c241792 and 956666f on `claude/parts-tuneup-2026-11-29`) and proven in real Chromium. Copied to Parts-Live-Archive as `mini-console/` (that folder name was used on Nov 25 and removed when the first install was withdrawn; it is new again). This replaces the Nov 25 install, which was withdrawn (see `MINI_CONSOLE_INSTALLED_2026-11-25.md`).**

Her words: "the mini console goes in pub world. So the director can operate from inside there if they need to." Her go (Nov 29): "Please fix everything and use your best judgment and integrate whatever is left after."

## Why it was withdrawn on Nov 25, and what is different now

It was withdrawn because it had no tests of its own and had never been used in a real browser, and because it was not yet in Pub World. Now it has 14 real-browser tests and it is in Pub World.

## What went in

1. **The console page (c241792):** `static/mini_console.html`, `static/mini_console.js` and `static/control_room_assets/mini_console_reference.png`. Source: pre-dec `codex/restore-mini-console` 59675d6, as merged in c805cca9, carried over with a three-way merge. The merge's one conflict was the rail link in `static/director_switcher.html`. The link was already there, so main-assembly's side was kept and that file is unchanged. Before this, the switcher's "On-set Mini Console" link led to a missing page (404).
2. **In Pub World (956666f):**
   - `static/world_walk_miniconsole.js` (new): a "Mini console" button in the walker's top bar, shown only to a moderator or the owner. The switcher routes the console calls ask for that rank, so a button for anyone else would only lead to a refusal. Pressing it opens the console page in a panel over the walker.
   - `static/world_walk.html`: loads that script. While the panel is open the walker takes no walking clicks or keys, so steering the joystick does not also walk the avatar. This is the same pattern the Liar's Dice booth uses.
   - `static/mini_console.html`: its links open in the whole window. Inside the panel its "Return to studio" link is hidden, because the person is already standing in the studio, and Esc inside the page asks the walker to close the panel.
   - The panel closes with its Close button or Esc. Closing unloads the page, so its polling stops and a held joystick is let go.

Mine, not hers: where the panel sits (bottom right, over the walker) and how it looks. She said where it goes, not how it looks there.

## How it was proven (Nov 29, Linux cloud computer, Python 3.13, Playwright 1.56 with real Chromium, real host)

- `tests/test_mini_console_browser.py`, 5 tests:
  - the page and its assets are served and the rail link points at it;
  - the camera list is the switcher's own source list and the page says it is connected;
  - Preview then Cut puts the chosen camera on Program;
  - the arrow keys move a virtual camera and the up button lifts it, read back from the switcher's pose route;
  - an NDI source leaves the joystick switched off.
  - On untouched main-assembly: 1 failed, 4 errors.
- `tests/test_mini_console_in_pub_world_browser.py`, 9 tests:
  - who sees the button (moderator and owner yes; crew, friend and viewer no);
  - opening it lists the switcher's cameras inside the panel;
  - walking clicks are held while it is open and come back once it is closed;
  - Close and Esc work from the walker and from inside the page;
  - the page is unloaded on close, and focus returns to the button.
  - Without the Pub World change: 5 failed, 4 errors.
- Both files together: 14 passed.

## Not tested

Windows, a phone, a screen reader, and a real director using it during a show.

## Whole test suite

One whole-suite run covers every install on this branch: see "Whole test suite" in `handoffs/PARTS_TUNEUP_2026-11-29.md`.

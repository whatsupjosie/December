# Cricket network, step 5: mixer mutes and solos in the security log (2026-12-13)

For a cold reader. Branch: `main-assembly`. Task: "Build the Cricket network into PubCast". Written by Claude Opus 5.5. Step 4 (the investigation that reads these lines) is `handoffs/CRICKET_NETWORK_STEP4_2026-12-13.md`.

## What the user asked for (her words, unchanged)

2026-12-04 (handoffs/CRICKET_PLAN_2026-12-04.md): "someone also screwing with their mics ... this originated from a command that came from this IP address who is hosting this individual, well, now it's linked to an account number." The plan recorded: "Dead end today: the mixer mute is not recorded, so there is no command to trace." Item 6 of its list: "Mute record and trace (the production mixer)."

## What now works, and where

| What | File |
|---|---|
| POST `/api/participant-audio/rooms/{room}/mixer` with the desk's own key (`X-Audio-Key`) and `{peer, muted}` or `{peer, solo}`. Only the desk's operator, only a microphone on that desk, one change at a time. Writes `MIXER_MUTE`, `MIXER_UNMUTE`, `MIXER_SOLO` or `MIXER_SOLO_CLEAR`: actor = who pressed, subject = whose microphone (from the server's record), details "production mixer", plus the connection address (step 3). The room code and key are never logged. | `modules/participant_audio.py` (`LOG`, `MIXER_ACTIONS`, `MixerPress`, `mixer_press`), `main.py` (`participant_audio_module.LOG = governance._audit`) |
| The mixer's MUTE and SOLO buttons send each press; the sound never waits for it. A failed log write is said in the desk's status line. | `static/production25d_audio_panel.js`, `static/participant_audio.js` (`logPress`) |
| The security log page names them in words, and names the investigation lines from step 4. | `static/positions.js` (`ACTIONS`) |
| Manual entry "Mixer mutes and solos in the security log"; the step 4 entry's troubleshooting line now says these are in the log. | `USER_MANUAL.md` |

## How it was proved

- After: `tests/test_mixer_mute_log_live.py` on the real host with real audio sockets. The steps are in the manual entry's Checked line, including the step 4 trace finding mixer mutes for three people who reported them.
- Before: the same test on the code without this step failed (404 on the press route; the panel had no logging).
- The existing participant-audio and speech-limit tests were run again alongside.
- Not proved: pressing the buttons in a browser (none can be installed here); Windows.

## Choices Claude made that the user may change

- Level and EQ moves are not logged, only mute and solo.
- A solo is logged against the person soloed. A solo silences everyone else, but the log does not list them one by one.
- Only participants' microphones (people) are logged; the mixer's other inputs are not people.

## Next

Step 6: Cricket Cadets. Read the Camera Cadet design first.

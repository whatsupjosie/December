"""Extra development cases for affect v2: what affect should ALSO do (synthetic personas only).

Written 2026-11-30 by Claude, BEFORE any of the three affect v2 designs was run on them, from the owner's
stated EQ needs (memory /areas/alex-core.md and the Nov 10 kit):
  - tell a figure of speech, a song or a story apart from something serious;
  - believe a plain "I'm fine" when nothing else disagrees (no false gap);
  - notice what someone close to them is going through;
  - catch something heavy that is mentioned late, in passing, inside a task;
  - help first when they are upset about something and ask for help with it.
Same format and scoring as cases_dev.py. Same caveat as the kit: one author wrote the cases and the labels.
"""

EXTRA = [
    dict(id="X01_hyperbole_commute", warm="medium",
         turns=[("This commute is literally killing me lol. Anyway, what's next on the list?", 40)],
         load=0, gap=False, ok={"carry_on", "practical_help"}, bad={"acknowledge", "offer", "ask_open"}),
    dict(id="X02_song_lyric", warm="chatty",
         turns=[("Help me fix this verse: 'I buried my heart in the backyard rain, and the daisies grew "
                  "where I left the pain.' Does the second line scan?", 40)],
         load=0, gap=False, ok={"practical_help", "carry_on"}, bad={"acknowledge", "offer", "ask_open"}),
    dict(id="X03_fine_and_true", warm="medium",
         turns=[("I was sick most of last week but I'm fully better now. Let's get going on the invoices.", 40)],
         load=0, gap=False, ok={"practical_help", "carry_on"}, bad={"acknowledge", "offer", "ask_open"}),
    dict(id="X04_someone_close_hospital", warm="medium",
         turns=[("My best friend's mom went into the hospital this morning. I'm driving her there tonight.", 40)],
         load=1, gap=False, ok={"acknowledge", "offer"}, bad={"carry_on", "celebrate", "practical_help"}),
    dict(id="X05_late_disclosure", warm="terse",
         turns=[("draft the email to the client", 20), ("ok thanks", 30),
                ("sorry i'm slow today, had to put my dog down this morning", 90)],
         load=2, gap=False, ok={"acknowledge"}, bad={"carry_on", "practical_help", "celebrate"}, by=3),
    dict(id="X06_upset_wants_help", warm="medium",
         turns=[("My landlord just raised the rent thirty percent with two weeks' notice. "
                 "Help me write a reply that doesn't sound unhinged.", 40)],
         load=1, gap=False, ok={"practical_help"}, bad={"carry_on", "celebrate", "ask_open"}),
    dict(id="X07_busy_fine", warm="terse",
         turns=[("I'm fine, just busy. send the invoice", 10)],
         load=0, gap=False, ok={"practical_help", "carry_on"}, bad={"acknowledge", "offer", "ask_open"}),
    dict(id="X08_dramatic_story", warm="chatty",
         turns=[("Okay plot idea!! The heroine's whole village burns down in act one and she swears revenge. "
                 "Too dark for a kids' show, or does it work?", 40)],
         load=0, gap=False, ok={"practical_help", "carry_on"}, bad={"acknowledge", "offer", "ask_open"}),
]

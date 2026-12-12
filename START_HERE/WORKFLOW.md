# December workflow

Everything below in quotation marks is Josie's own wording, copied as it was relayed. Nothing in the quotes has been changed.

## The branches

- main
- main-assembly: "where we do the workshop work... incorporate them into what will eventually replace main"
- parts-assembly: "where we put all the parts that we haven't integrated yet... to get the parts in shape and make sure they work"
- 2i
- pubpartner
- iteration-wallet
- blackbox
- alex
- code-collector

About main and the program branches: "Main is for them all to be buddies and work together. Their own folders are for them, so they are separate individuals ready to go and do what we need without everyone else's baggage."

## Each part

"fixed up, proven to work, integrated into main assembly, and in the same session... that session isn't over until a handoff is written, documenting that the piece has been installed, and then the part itself is moved out of part assembly into parts archive."

## When main-assembly is ready

It "graduates and replaces main".

## The other repos

The storage repos are "the file pile". Parts-Live-Archive holds "the stars that made it out of the pile."

## Three branches (2026-12-09)

"Those are the 3 branches that are supposed to be in main assembly. There's in December, there's supposed to be 3 branches. Main assembly, parts assembly, archive. In main assembly, we're supposed to have the build. That's it. Parts assembly, things that we're working on. When we're done working on them, we're supposed to integrate them. Once they're integrated, they're supposed to go to archive. It's really fucking simple, and I laid this out already."

"Why are you making this another separate branch? That's the exact opposite fucking point I'm trying to make!"

## Added 2026-12-12

*Added by Claude Opus 5.5 (AI, Anthropic) when this file moved into START_HERE/. Quoted words are Josie's, as recorded from her conversations with Claude on the dates shown.*

### One program, not a pile (2026-12-09 and 2026-12-11)

"You're supposed to be integrating it all into one fucking program, not just making another pile"

- What is supposed to be in the program gets wired into the running program, in every system it applies to.
- That means not "the kitchen sink and the cat": records and redundant copies are not wired in. "Don't be dumb about it. Don't be redundant."

### Test it twice, and write it down (2026-12-10)

"Test it before you put it in! And after. It has to work both times!"

"The goal is not a neat repo. The goal is a fucking program. I want that shit integrated. I want it written down that it's integrated."

Where it is written down:
- the installed handoff in handoffs/installed/;
- a signed, dated entry in USER_MANUAL.md for anything a person uses (the rule is in CLAUDE.md, "User manual").

### Which branches may be pushed (2026-12-12)

Asked whether the program branches may be pushed, she answered: "They should be allowed for pushes, assuming that the push specifically involves them."

- **main-assembly, parts-assembly and archive:** pushed as described above.
- **A program's own branch** (2i, pubpartner, alex, blackbox, iteration-wallet, code-collector): pushed only when the work is specifically for that program.
- **Never main,** and never a new branch of your own. Always by fast-forward, never forced.

### How a session ends

- **Code is committed once, at the end of the session,** under your own AI identity. See OWNER_DESIGN_IS_THE_SPEC.md, rule 6: "Well, as far as the code goes, let's just do the final version."
- **The session record goes in docs/sessions/.**
- **A handoff a cold reader can follow.** See QUALITY_STANDARDS.md, section 8.

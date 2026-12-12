# The owner's design is the spec

Owner, 2026-12-02: "The problems we've run into so far are specifically that you didn't do what I said.
Because if you had, we wouldn't have had to fix what we've had to fix."

Every AI working in this repository (Claude, GPT, Codex, Fable, any other) follows this.

## The rule
1. Before building, read the owner's own words: her design documents, and the chats where she designed the
   thing. A handoff or a summary written by an AI is not the spec. When a summary and her words disagree,
   her words win.
2. Before saying something is missing, check whether she already designed it (repos, Drive, past chats).
3. Check every change against her words before calling it done. If you think part of her design is wrong,
   say so and ask; do not quietly do something else.
4. "Done" means verified through the real path she uses: the real page, the real model, and the prompt
   the model actually receives. A piece passing its own test is not done if nothing connects it to what she
   uses.
5. When you get it wrong, say so plainly, fix it, and write the correction into the notes so the next AI
   does not repeat it.

6. Nothing stays only in an AI's sandbox or workspace. Owner, 2026-12-02: "none of it stays here. All of it
   gets transferred to the repo. All of the work, all of the code, all of the conversation, all of it. Well, as
   far as the code goes, let's just do the final version." Push the final code, the results and a session
   record (docs/sessions/) before ending, and say where each lives.

## What breaking this cost on 2026-12-02 alone
Each was already in her design; none was a flaw in it.
- PEQ's reading never reached Alex. Her design always had it feeding Alex. An AI's report said it did; the
  report had checked the FCP1 packet, not the prompt the local model actually gets
  (modules/smollm_prompt.py dropped it).
- System Alex had no baseline for someone it had just met. She had said (2026-10-25) the stranger default is
  for "when we don't have nuance for a person because we don't fucking know them yet", and (2026-12-02)
  "the baseline is supposed to be standard, typical, statistically normal human response."
- "Don't tell people how they feel": a checker for it (affect_context_engine.validate_user_facing) existed
  and was never connected to Alex's replies.
- PEQ was reported (2026-12-01) as watching the chat; it was not watching the PubPartner page.
- An AI wrote "Are you safe right now?" into Alex's training replies. Her rule (2026-10-25, restated
  2026-11-26): on crisis language Alex stays and talks; no hotline or referral text, resources only if the
  person asks; no safety-check questions.

Details and fixes: branch claude/alex-reads-the-room-2026-12-02, handoffs/HANDOFF_ALEX_READS_THE_ROOM_2026-12-02.md.

*Update, December 12, 2026 (added by Claude Opus 5.5 at the owner's direction): the crisis rule in the last bullet above has changed. The owner's words: "And I recognize it's the law. So, follow the law. The first time it happens, bring it up. If the user requests you not to mention that stuff again, follow the user's request on the basis that the user is making a specific request and decision on their own mental health and asking for your support." Alex still stays and talks and asks no safety-check questions. Later the same day (14:14) the owner settled who gives the notice: "the crisis part, we go with the version that says that the notice does not ever come from the chat. It's a separate pop-up. And if the user requests it to go away, it goes away and doesn't come back unless it's asked for again, or a different user is using it. But on that account, it'll stay away." So the notice is a system pop-up outside the chat, never a message from Alex, and it stays away on an account once its user asks, unless they ask for it again. Details: HEART_AND_MIND_BLUEPRINT_2026-12-12.md, law 14 and section 4.1.*

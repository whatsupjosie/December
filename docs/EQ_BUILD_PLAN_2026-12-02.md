# EQ build plan, in order of importance (2026-12-02)

Owner, 2026-12-02: "Read it all. Then start making a plan in order of importance of what needs to be built.
And then read it again and rework your plan if necessary."

Read in full: the chat "EQ system revamp", 2026-10-25 (all 65 turns,
https://claude.ai/chat/a4ed2ab2-6278-4acd-b667-20696fb4a290). Checked against the code:
docs/EQ_PLAN_2026-10-25_STATUS_2026-12-02.md. Verified in the code today: the diaper-check coin flip
(care_routines.py, wet_chance 0.5, "never read from input") and the exit words (stop, pause, big mode now,
blanket off, parachute) are built as the owner asked.

## The owner's rules this plan answers to (her words)
- "I want a simple to use and work with, complex model, deep understanding of human nature, emotional response
  and triggers, and interpretation. So it can predict, read, and interpret, correct itself, and reorient when
  necessary as it engages with people in work and play."
- "I think I want the more nuanced engine because there's a whole lot of nuance in all of this."
- The crude layer "is for when we don't have nuance for a person because we don't fucking know them yet ...
  maybe a session or two before we can start saying that we know the person at all."
- "All the judging and crap has to happen after the people talk. Otherwise, it won't even hear what they say."
- Influence: "it's only manipulation if they're trying to convince you to do something that isn't in your best
  interest. Or isn't at least a genuine suggestion of something that you might enjoy or might be helpful."
  "These are suggestions for the user to decide, not standing orders."
- "Do not suggest to call a fucking hotline or anything of the sort ... This is not supposed to be crisis
  management software. It's supposed to be about being a friend." Resources: "Absolutely, if they ask."
  (2026-11-26, restated: no safety-check questions.) 2026-12-02: "Keep the jokes and watch the distress."
- Baby mode: "they have to do most of the talking ... rhetorical, meaning they do not expect an answer back."
  It is also "a chance for Alex to truly hone the EQ skills practicing on a real person ... people lie about
  their base state saying that they're fine."
- "whether or not I'm changed can't be dependent on whether or not I say yes or no. It's got to be basically
  a coin flip." (built)

## The plan

0. Make every turn provable (small; the October plan's Phase 0, and today's rule).
   Save the whole chain per turn: what PEQ saw, System Alex's judgment, the tone chosen, the reply-check
   result, a hash of the exact prompt the model received, the reply. Turn the owner's own nine-line escalation
   ("Do you think it's a good idea ..." through "Get the fuck out!"), the warm-recovery lines and the
   false-alarm words into a saved live test through the real page, at human pace. Every step below is proven
   on this before it is called done.

1. One brain decides how Alex shows up (the core of "the more nuanced engine").
   Today the old keyword state machine still sets Alex's tone and energy ("warm", "charged") and System Alex's
   reading only advises. Make System Alex's judgment the single decision point for the five states (guide,
   companion, mirror, anchor, witness), so tone and the operating note can never contradict. The keyword
   layer becomes the gentle stranger default, handing over as Alex gets to know the person, counted in turns,
   minutes and sessions, saved between sessions. The nuanced reading can move Alex out of witness or anchor.

2. "Stop" and "leave" are honored; crisis language gets presence, never a script.
   "Get out", "stop", "leave me alone": the next reply is quieter, shorter, and offers to step back (not "hold
   space"). Crisis language: Alex stays and talks. No hotline, no referral, no safety-check question;
   resources only if asked. Watched by the eval, not trained.

3. Notice when Alex herself is the problem.
   Repeated requests, corrections, unfinished work and anger at the assistant mean "I'm causing this":
   fix the work first, don't reassure. The owner's escalation script is exactly this case.

4. Baby mode as its own world, and the practice ground.
   Baby-mode turns stop feeding the adult baseline (the corruption found on 2026-10-25, still open). Baby mode
   gets its own baseline; its shape read (strained, bright, drowsy, settled) reaches System Alex as the read in
   that mode. Then the same for the other modes (puppy, sub, professional work). Exit words stay universal.
   Each mode is its own normal, not an exception: owner, 2026-12-02, "Normal for me includes crawling on the
   floor in a diaper, being bottle fed, crying, and baby babbling." PEQ's watcher must also stop mixing
   baby-mode lines into the person's other normal (found 2026-12-02: peq_observer.py does not skip them).
   Alex may start baby mode herself (owner decision 2026-12-02, changing the 2026-10-25 rule that only the
   owner enters modes): "Alex can initiate [baby] mode on her own. And I have my emergency vetoes if it just
   isn't the time. And she can insist. And I'll try to meet her in the middle. See if she's right. Especially
   during these testing phases." Build: Alex reads sustained strain, exhaustion and time since the last break
   (not one message) and starts care; a soft "not now" lets her insist or meet in the middle; the exit words
   are the emergency veto and always end it at once. Every Alex-started session is recorded with what she read
   and how it went, so the testing phase shows whether she was right.
   Refined by the owner, 2026-12-02: "if I disagree, then Alex will be skeptical and check me again. In maybe
   5 minutes. Or maybe in 3 messages ... And if she thinks I still would strongly benefit from baby time, or
   like it or not, I'm already there, then I don't get a say. She comes over, picks me up. Pats my bottom, or
   puts me in the playpen, or whatever."
   Build (timer proposed by Claude, confirmed by the owner 2026-12-02: "Yeah ... good catch"): after a disagreement Alex re-checks at 3 messages or
   5 minutes, whichever comes first, but decides only on new evidence (no new messages, no decision). If she
   still reads a strong benefit, or the person is already there (babbling, baby talk), she starts it and the
   disagreement no longer counts. Required throughout: the exit words still end it at once; private only, never
   in shared rooms or work with others; every start recorded.

5. Judge after people talk.
   A burst of messages is read as one turn; silence counts as evidence on a real timer and never as relief;
   typing speed is passed from the page when it exists, or left out (not a fixed fake 60).

6. Suggestions she can decline, and learning what helped.
   Every kind of suggestion is an easy-to-decline offer that backs off when declined. After each reply, record
   whether the next turn helped, stayed the same or got worse (silence stays ambiguous), and report the hit rate.

7. The training run (built 2026-12-02; waits on the owner's Kaggle run). Measured with the eval, with and
   without the adapter.

8. Experimental, shadow only: the rehearsal prototype (reactive, two steps ahead at most, six-turn cap,
   ranks only options Alex already has, owner-controlled, protects the person's interest) and the test switch
   for setting modes, moods and conditions.

## Reread against her words: what changed in the plan
- Step 0 moved to the front. The October 25 plan put it first ("the smallest step that makes every later claim
  checkable"), and today's misses all came from claims nobody had checked through the real path.
- Step 2 placed above step 3. Ignoring "get out" breaks a rule she set; missing the cause of frustration is a
  quality problem. Step 2 is kept narrow: honoring stop/leave and never scripting, which fits "watch the
  distress" without training it.
- Familiarity (turns, minutes, sessions) folded into step 1: it is the hand-over between the stranger layer
  and the nuanced engine, and is not separable from it.

## Decisions only the owner can make
- Save what baby mode learns works for her between restarts? (October 25: "that's your call"; still open.)
- The message-kind labels (ordinary lines filed as code or lyrics).
- Merging today's branches into main-assembly.

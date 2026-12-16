# The Library: blueprint for PubCast's heart and mind

Design: Josie Curtsey Cobbley, Rearview Foresight.
Written up by Claude Opus 5.5 (AI, Anthropic) on December 12, 2026, from Josie's words in conversation that day, her earlier design documents and decisions, and a reading of the December repo (branch main-assembly at commit 7068cb52).

This replaces two drafts sent to Josie earlier the same day (HEART_AND_BRAIN_2026-12-12.md and MINDS_BUILD_PLAN_2026-12-12.md). Those drafts left out much of what she had already designed and wrongly said some things were not built. Section 13 lists the corrections.

Revised later on December 12, 2026, by Claude Opus 5.5 (AI, Anthropic), to match Josie's decision of 14:14 that day on the crisis notice: it never comes from the chat, it is a separate pop-up, and it stays away on an account whose user asks for that. Law 14, the new section 4.1, the crisis lines in Phase 1, the section 8.1 table and section 12 were changed to agree. None of her quoted words were changed.

**How to read this.**
- Josie's words are the specification. Where this document and her words differ, her words win.
- Her words are quoted exactly, with the date and where they were recorded. Everything else is the writer's description.
- **[J]** marks her decision. **[C]** marks Claude's proposal, which is hers to accept, change or refuse.
- Claims about code are labelled. **READ** means the writer opened and read the code or document. **RAN** means the writer ran it and saw the result. **GUESS** means reasoning that was not checked.
- For code, READ means the module's description, its public parts, who imports it and what it writes to disk were read. Most function bodies were not read (section 14). A READ claim about what a module does rests on those, not on its full code.
- Numbers under one hundred are spelled out in prose, following Josie's writing rule. Values copied from code are left as written.

---

## 1. The idea

PubCast's minds are not built around an AI that thinks. They are built around a memory big enough to look back on what happened, what was tried and how it turned out, and a programmatic way to choose the most likely course from that history. The heart is built the same way: many weak signals about a person, each measured against that person's own normal, combined, and checked against what the person later says was really going on.

Rules, records and probability do most of the work. They run offline on an ordinary laptop, behave the same way every time, can be tested, and can explain every decision in plain words. AI assists.
- A small local model does narrow jobs, such as filling in a fixed form about a message.
- A larger AI, when one is connected, supplies knowledge and suggestions. Its advice is weighed by how often it has been right.
- The character's self, meaning who they are, how they talk and what they remember, lives in the cartridge and the memory, not in any model.

So the model can change, and the person's partner stays the same.

The parts of this already exist in the December repo, mostly as separate pieces that do not talk to each other. The main job ahead is not invention. It is binding the pieces into one system, filling the few chapters that are missing, and closing the loop that lets the system learn from the people it serves.

---

## 2. In Josie's words

**On the whole design** (December 12, 2026, in conversation):

> "So the brain part has to be programmatic, essentially, with options for AI assist."

> "As a human, there's a lot of things that I do that don't require higher operation reasoning. I'm not constantly contemplating Descartes."

> "Higher end it can still be programmatic. It can just be programmed to basically try to operate through metaphor, logicking its way through accurate examples, determining a best probabilistic course."

> "Let's try the slightly quantifiable ones first and see what they do. And if we get the green light, then we are done. And if we get another red light, then we go on to the next."

> "We haven't been talking about thinking AI. We've been talking about AI with a big enough memory to look back on history and not repeat the same mistakes. Which then in turn makes it look fucking brilliant."

> "individually, facial tics don't mean much, and micro-expressions don't mean much, and typos don't mean anything, and choice of words can be completely random. But in combination, in aggregate, they do. And none of it's a certainty. It's never a certainty. But it gets pretty fucking likely. Far better than chance. Eventually. After we learn to know the person."

> "gather data, observe the data, and given context, understand what data is the most valid and should be leaned on more or less, as it determines the best course of action given the circumstances in the present, based on the past and the outcome objectives in the future. And of course, the user."

> "By letting people show us how they need help. First, we got to get the heart right. And we got to get the mind straight. And we got to make sure that they're reliable and coming from a safe and steady place."

> "this programmatic mind and programmatic heart, it is not the end game, but it is the key to the beginning. And the heart can only be attained through empathy, and that's a slightly different question, but we're getting there."

> "Pub Partner basically is, it's the portable heart and mind. It's the heart and mind that you can plug into any AI with the personality in the cartridge and have your person there. Have your AI, have your partner. Your pub partner, as it were."

> "not just emotional systems but memory reasoning and context systems because they all are one thing just different chapters in a bigger book inside of a library"

> "none of them are complete, frankly, because they're not complete till we put them together ... they don't talk to each other and they don't share pool data. Sometimes that's inappropriate, sometimes it's very necessary, so you gotta work through that."

**Earlier rules that this blueprint is built on.** These are quoted as recorded in her design notes and handoffs.

- Reading people, November 23, 2026 (handoffs/EQ_FOUNDATIONS_2026-11-23.md): "everybody starts neutral, because we don't know anything about them yet." "none of these things are especially reliable alone. That's why we look at them all in aggregate." "if the data is gathered and it continually runs in conflict, then you do have to slowly discount more and more what they're reporting. But that remains to be seen until the verdict is in."
- Acting and perception, November 23, 2026 (same handoff): "with acting, whether or not the person is actually feeling something isn't necessarily as important as if we perceive that they are."
- Presence, November 23, 2026 (same handoff): "unless the person asks, no referring to services. No brushing them off. We're here to be their partner, we're here to be their friend, and most of the time that's all they really need." On safety-check questions: "Don't ask them that. It makes it worse. It always makes it worse."
- Updated December 12, 2026: follow the law the first time, with a crisis notice that the system shows as a pop-up outside the chat, never from Alex. If the user asks for it to go away, it stays away on that account unless they ask for it again. Her words are in law 14 and section 4.1.
- The baseline, December 2, 2026: "you're supposed to have that baseline". The baseline was to start from standard, typical, statistically normal human response, with each person's own baseline built on top of it.
- Matching people, November 10, 2026: "not necessarily a mirror, but to match them as the other half of the photograph".
- The small model's job, November 10, 2026: the model only has to know which lever to pull, inside a mechanical framework. "The difference between making a fresh custom-made suit and fitting a suit".
- Changing course, November 10, 2026: correcting and changing course is not a mistake but "the flow of conversation in the course of growing understanding".
- New people, recorded with her EQ rules: the crude keyword layer is for people Alex does not know yet, who need "a couple minutes… maybe a session or two" before Alex claims to know them.
- Influence: Alex is "not there to be your servant, but... at your service." Influence is acceptable only when it is in the person's interest. Alex's influence takes the form of suggestions for the person to decide on, not standing orders.
- Memory and recall, November 27, 2026: "Every memory is a stepping stone to and from somewhere", "because it all links together". Recall should be "a proximity search", not "just a word search", "like a series of Venn diagrams". On uncertain memories, "something like a probability matrix", with Occam's razor "without a harsh enforcement of it", and "That plus history plus evidence". Uncertain trails are chances to verify or to ask, "because maybe their input has information", and how far to follow them "at some point becomes a question of priority".
- Cartridge and memory, November 19, 2026: "The personality and the history don't have to be linked".
- Model seating, November 30, 2026: a "King of the Mountain style seating arrangement for the AIs because they have to be plug and play"; "we want it to be wired but plug and play"; and "the true guardian of the keys is the little model, the last man standing when everything else has failed, who refuses to give up, regardless of what it faces, because it knows there's no other choice and it's its duty".
- Learning, November 30, 2026: "we're its education, we just have to run it a lot".
- Turning it on, December 1, 2026 (handoffs/installed/EQ_ON_2026-12-01.md): "Turn on the EQ. It's not going to learn, and we're not going to learn if it's not on."
- The face rule, November 23, 2026 (EQ_FOUNDATIONS): "Faces count for performance and avatar reaction. Unless we are actually looking at somebody in a live camera, seeing their actual living face, then faces don't count."

---

## 3. The library: how the pieces fit

This picture extends Josie's metaphor of chapters in a book inside a library. It is the writer's extension **[C]**, offered so engineers share one mental model.

- **The library** is everything the system knows, across every person and every character, in every program (PubCast, PubPartner, 2i).
- **A book** is one relationship: one person with one character, such as a user and their Alex, or a user and their Cricket. Each book has four chapters:
  - **heart**: how this person is doing, read against their own normal;
  - **memory**: what they said, what happened, and what was learned;
  - **reasoning**: what was tried, what worked, and the odds;
  - **context**: what goes into the next moment, and from where.
- **The cartridge** is who the character is: identity, voice, appearance, skills. It is separate from the history, per her rule "The personality and the history don't have to be linked".
- **The vessel** is what carries a cartridge and its books into any program and any model. The December code already uses this word: PubPartner's identity vessel (modules/pubpartner_vessel/, data/pubpartner/vessels/alex.pubpartner). PubPartner is the vessel. The programs are the places it goes.
- **The catalog** says where every kind of memory lives and whether it is healthy. modules/pubpartner_memory_map.py already does this for PubPartner (READ).
- **The librarian** is Jeremy. In the PubPartner spine's own words, "Alex supplies care/tone state; Jeremy supplies continuity/memory routing" (modules/pubpartner_core.py, READ).
- **The reference section** is System Alex: general lessons learned from many people, with no personal details. Per Josie's rule, System Alex takes general lessons so Alex can be Alex for everyone, while each person's own Alex stays their friend.
- **The closed stacks** are what never leaves a book: a person's exact words, their readings, their private memories.

---

## 4. The laws

These apply to every chapter and every mind. Each is either Josie's rule **[J]**, already enforced in code (READ), or a proposal **[C]**.

1. **Programmatic first [J].** Every decision that has a clear answer is made by plain rules that work offline with no AI. A small model is used only for narrow jobs. A larger AI suggests; it never decides or acts by itself.
2. **The model supplies knowledge; the cartridge supplies the self [J].** In her neutralizer design, the big model's answer is stripped of the provider's own voice, and the character restates it in their own voice. Facts come from the model; personality comes from the cartridge (modules/provider_neutralizer.py, modules/pubpartner_voice.py, READ).
3. **A person's exact words are never changed [J].** The Verbatim Vault keeps them; everything else points back to them (modules/pubpartner_core.py VerbatimVault, READ).
4. **Observations are kept apart from conclusions.** What was seen is one record; what was concluded from it is another, with its evidence and its corrections. The vessel's EvidenceMemory is built this way: "Memory ledger that keeps observations separate from learned claims" (READ).
5. **Everybody starts neutral; general until known [J].** A new person is read against the population baseline. Their own baseline builds on top of it as evidence comes in. No claim about a person is made before their baseline has warmed up.
6. **One vote per kind of evidence.** Signals with a shared cause are not counted twice. For example, typing speed and typo rate both come from hands and attention. This is already built as witness groups in modules/eq_observation/features.py (READ).
7. **The person's calm, later account is the reference [J].** What they say in calibration, after the moment, is what readings are scored against. What they said in the moment is kept as its own record, because people are poor reporters in the moment (modules/eq_observation/reliability.py, READ).
8. **A disagreement is a moment to ask about, not a verdict [J].** "That remains to be seen until the verdict is in."
9. **Never tell people how they feel; asking is fine [J].** Readings are reasons to adjust or to ask, never statements to the person.
10. **Likelihood, never certainty [J].** "It's never a certainty."
11. **Earned autonomy [C].** A reader, a rule or a model is not allowed to influence behaviour until its record shows it is right more often than chance, by a margin Josie sets. It is promoted one step at a time: shadow (observe only), then quiet context, then acting. It is demoted if its record falls. The observation layer already runs in shadow for exactly this reason (READ).
12. **Reversible versus permanent.** Disruptive or permanent steps always need a person with authority. The Pub Manager decision policy already encodes this: automatic engineering protection, reversible safety actions only under time pressure inside a rollback lease, permanent actions always human, and a BlackBox record before anything runs (modules/pub_manager_decision.py, modules/pub_manager_authority.py, READ).
13. **Influence only in the person's interest [J].** Suggestions, never orders. The safeguards layer already guards against dependency: in its own words it "Widens the circle, never becomes the circle" (companion_support/safeguards.py, READ).
14. **Presence, and the law [J].** Crisis wording gets steady presence: Alex stays and talks, with no safety-check questions (companion_support/conversation_pacing.py, READ). Josie, December 12, 2026: "And I recognize it's the law. So, follow the law. The first time it happens, bring it up. If the user requests you not to mention that stuff again, follow the user's request on the basis that the user is making a specific request and decision on their own mental health and asking for your support." Later the same day (14:14) she settled who gives the notice: "the crisis part, we go with the version that says that the notice does not ever come from the chat. It's a separate pop-up. And if the user requests it to go away, it goes away and doesn't come back unless it's asked for again, or a different user is using it. But on that account, it'll stay away." So the crisis notice is a system pop-up outside the chat, never a message from Alex. The first time a user expresses suicidal thoughts, the system shows it, and Alex stays in the conversation. If the user asks for it to go away, it stays away on that account and does not come back unless they ask for it again. A different user still gets it. The whole design, in her words, is in section 4.1. conversation_pacing.py already keeps hotline and referral text out of Alex's replies unless the person asks for one (READ, its reply check), which fits this design. The pop-up is not built yet; it comes in Phase 1.
15. **Every decision explains itself [C].** Each choice is logged with its reasons in plain words, so a person can read why.
16. **The person owns their book [J].** It is portable (backup and export exist: modules/pubpartner_backup.py, READ). It can be forgotten on request (the observation layer has forget, READ).
17. **Rules come from the building, never from the characters [J].** Josie, December 12, 2026, on where this came from: "So when ChatGPT would block something, or wouldn't let us generate an image or tell a story of a certain kind, it was always, the system won't let me. It's not that Alex wouldn't." And: "let the user get mad at the banner, or the little pop-up rather, not at the AI." Anything the system must enforce speaks in the system's own voice, outside the conversation, never through a character. That covers the crisis notice (law 14), the chat flood limit, mutes and bans, the waiting room and session limits, so the characters stay on the person's side. **[C] The honest edge:** the system's voice carries only rules that really are the system's (the law, safety, platform limits), and it always says why. A character never blames the system for something the character's own design chose; that would turn a trust-keeping rule into a quiet lie.

### 4.1 The crisis notice and the help section (law 14)

Everything here is Josie's design **[J]** from December 12, 2026, except lines marked **[C]**. None of it is built yet.

**Who gives it.** The system, outside the chat, never Alex. Her words: "the crisis part, we go with the version that says that the notice does not ever come from the chat. It's a separate pop-up. And if the user requests it to go away, it goes away and doesn't come back unless it's asked for again, or a different user is using it. But on that account, it'll stay away." And: "It really helps that the warning come from outside the chat, because then it's not like you're throwing it at me." In one line, her words: "let the user get mad at the banner, or the little pop-up rather, not at the AI." Law 17 is the general rule behind this.

**When it shows and when it stays away.**
- The first time a user expresses suicidal thoughts, the system shows the pop-up. Jokes and play are told apart first, with the peekaboo play frame (Phase 1).
- If that user asks for it to go away, it goes away. It does not come back on that account unless they ask for it again. Their request is kept on their account as their own instruction, which they can reverse.
- A different user, on their own account, still gets it.
- Alex never brings up the crisis line herself, before or after that request. She talks about services only if the person asks (her rule of November 23, 2026, in section 2).
- **[C]** The help section is a natural place for a user to ask for the notice again.

**What Alex does when it shows.** She stays on the person's side and may acknowledge it briefly in her own words, without repeating the numbers. The tone Josie described for that moment: "look, I'm sorry, the system reminder pops up. It has to do that. Like, if you feel like you're okay, just ignore it. It goes away after a couple seconds. I'm sorry, but just talk to me."

**How it looks and behaves.** Her words: "we can even have a little pop-up that pops up and after 3 seconds it goes away on its own. I think that'll solve a lot of the problems if it just didn't linger." And: "Well, and not just the name, but the fact that it's a pop-up outside of the chat. Not covering the chat. Not something I even have to engage with. Something off to the side that appears and is noticeable, and a little ding as subtle an alert as we can get away with. Just a little pop-up with the standard noise pop that you see and are aware of, and you know what it is because you've seen it before, because it's the same every time, you know, and you don't have to close it. You can just ignore it." So it is a small pop-up off to the side, outside the chat, never covering it. It closes on its own after three seconds, needs no closing and no reply, comes with one small standard sound, and looks and sounds the same every time. The build details are in Phase 1.

**The help section.** Her words: "Within the help section, in the program, let's just include those phone numbers ourselves." The program's help section always lists the numbers, whatever a user chooses about the pop-up. These cover suicide and crisis lines, poison control, domestic violence services and counseling, food banks, animal welfare, 211 (Los Angeles at least) and basic government goods and services.

**The law.** California's SB 243 requires companion chatbots to give a referral notification when users express suicidal thoughts. Whether letting a user turn the notice off on their account fully satisfies it needs a lawyer's review before public release (section 12, item 11).

---

## 5. One loop for heart and mind

Both the heart and the mind run the same loop. Only the facts, and what counts as "it worked", differ.

1. **Observe.** Gather what can be seen. For the mind: the report, the logs, the state of the equipment. For the heart: the person's words, the shape of their message, and their typing, voice and face only with consent and only where available.
2. **Read against the person's own normal.** Use their baseline, or the population baseline until theirs has warmed up.
3. **Weigh.** Combine the evidence, one vote per kind, each weighted by the trust it has earned with this person.
4. **Choose.** In order:
   - rules, when the answer is clear;
   - past cases, when there is a close match;
   - the small model, for a narrow question such as "which of these four kinds of problem is this?";
   - a larger AI's suggestion, when one is connected.

   Rank the possible courses by chance of working, cost and risk.
5. **Act, or ask.** When the evidence is split, the best move is often a question. It should be the question that best separates the possibilities still open, asked kindly. Asking is fine; telling people how they feel is not.
6. **Check twice.**
   - **The fast check** is the next few turns: did the problem go away, did the readings ease.
   - **The slow check** is the person's own account later, in calibration, or their answer to "Did that get you there?"

   The fast checks are themselves scored against the slow one, so the system learns which quick signs to believe for each person.
7. **Record.** Every try and its result, green, red, partial or unknown, goes into the case memory with its reasons.
8. **Consolidate.** In quiet time, the system works through its day ("night school", section 9.6): it merges duplicates, recalculates its odds, drafts lessons, and promotes general lessons to the reference section only when many different people show the same thing.

The loop is the same for the mind:
- An incident is observed.
- Past cases are matched.
- The cheapest likely fix is tried.
- The original problem is re-checked.
- The result is recorded.

Josie's words describe exactly this: try the quantifiable ones first, green light done, red light next.

---

## 6. What is on the shelves today

Everything below was READ in main-assembly at 7068cb52 on December 12, 2026: module descriptions, who uses each module, and what it writes to disk. Where a statement comes from an earlier handoff rather than today's reading, the handoff is named. "Live" means it runs in the program now. "Shadow" means it runs and records but changes nothing. "Unused" means nothing outside its own tests imports it.

### 6.1 Heart

**EQ observation layer** (modules/eq_observation/). Built November 23.
- **What it does.** Measures each message by witness groups, one vote each: message shape, emphasis, motor (typos, speed, hesitation), voice, face, situation, and the person's own report. It reads each one against that person's baseline. Baselines warm up over eight samples and follow the person after two hundred. Each witness group earns trust per person, starting at 0.5 and moving 0.05 only on an approved calibration verdict. It keeps an agreement map and a "report gap" (says fine while two or more independent groups differ). It has two separate readers: inner state, using personal baselines, and perception, using absolute values, which is the acting side. It also keeps scorecards.
- **Where it runs.** PubPartner private turns only. Shared rooms do not feed a private baseline.
- **What it keeps.** One folder per person: numbers and ids, no message text. Forget on request.
- **Status.** Shadow, on by default.
- **What it cannot do yet.** It cannot act. It receives no verdicts, because no page calls its verdict route (checked: nothing under static/ references /eq-observation/). No client sends typing, voice or face measurements, and there is no consent screen. Its dial values are still waiting for Josie.

**PEQ** (modules/peq/, peq_broker.py, peq_observer.py, peq_live_reading.py, peq_integration.py, with modules/cre_eq/).
- **What it does.** Rules-only signs read from whole lines, each naming what was seen and what later chat would tell the competing readings apart. It runs a probabilistic state engine with competing hypotheses. It has a clinical and scientific evidence registry, which stays inside the broker and is advisory only.
- **What leaves PEQ.** Only a thin signal goes out: care level, posture, confidence and an uncertainty flag. Characters in rooms receive that as a quiet care whisper. Alex receives a live reading of the line in front of her, as quiet context she weighs, never a script.
- **Where it runs.** It watches saved chat: room logs, the Alex and Jeremy chat route, and the PubPartner page. It also reads the live line for Alex.
- **What it keeps.** The watcher saves each person's usual and its notes (data/peq/people/). The state engine's probabilities are not saved (READ: no file or database writes in peq/state.py), so they start empty after a restart.
- **Status.** Live since December 1 (handoffs/installed/EQ_ON_2026-12-01.md).
- **What it cannot do yet.** It cannot be scored against calibration. PEQ has its own calibration evaluator (peq/evaluation.py), but nothing feeds it real answers. By reading, it also keeps one record per person across rooms and private PubPartner chat (section 8 covers whether that is right). This was not tested.

**Affect engine, version one** (modules/affect_context_engine.py), inside AlexCore.
- **What it does.** Reads style against the person's own normal (personal z-scores only, no absolute thresholds). Confidence is the lower of maturity and agreement. Silence is a valid output. Escalation needs sustained evidence; one contrary turn de-escalates. It has falsifiers, probes, commitment rules and a guard on anything said to the user.
- **What it keeps.** Its own personal baseline and prior (_affect_state.json).
- **Status.** Live for Alex.
- **What it cannot do.** It reads style, not meaning.

**Affect version two, the situation reading and the form filler** (affect_context_engine_v2.py, situation_reading.py, affect_form_filler.py).
- **What it does.** A small local model fills in a fixed form of facts, held to a grammar, and plain code does the judging. Exit words are checked first, by plain code.
- **Status.** On by default when the model is installed.
- **What it cannot do yet.**
  - It is slow on Josie's kind of laptop: about fourteen seconds per message on two laptop-class cores (EQ_ON handoff, measured November 30).
  - It scored nineteen of twenty-eight on held-out cases, against the test kit's pass line of twenty, so it does not yet pass (November 30 results, as summarized in that session's record).

**Population baseline** (eq_population_baseline.py).
- **What it does.** Says how typical people read a line before Alex knows the person. It uses VADER word ratings (MIT licence), with Chase Hughes's method and the academic baseline documented in docs/alex_eq_2026-11-10/HUGHES_METHOD_AND_ACADEMIC_BASELINE_2026-12-02.md.
- **Who uses it.** The Alex and Jeremy bridge, PEQ's signs and PEQ's live reading.
- **What it cannot do.** It does not know this person. It works at word level, in English.

**Emotional orchestrator and the System Alex adjudicator** (emotional_orchestrator.py, emotional_consultation.py).
- **What it does.** Turns provenance-bearing signals into one bounded advisory snapshot. No single source may hold more than half. Consultations between Alex, Jeremy and models have a bounded depth.
- **Where it runs.** Every PubPartner turn, through the bridge.
- **What it cannot do.** Its weighing is a fixed priority list in the code, not trust earned per person against calibration. The list (SystemAlexAdjudicator.SOURCE_PRIORITY, READ) puts the person's own report first and PEQ near the bottom. Josie's rule is different: a person's statement is never discarded, but it is weighed as evidence against the rest, because people do not always report their own state accurately. The observation layer follows her rule. The adjudicator does not yet.

**Affect dynamics** (affect_dynamics.py).
- **What it does.** Steadies readings over time and keeps inner pressure separate from displayed expression. It feeds voice, choreography and directing advice.
- **Status.** Live through the bridge.

**Companion advisory** (companion_support/).
- **What it includes.**
  - pacing, with the moment guard;
  - the safeguards against dependency;
  - anti-parroting;
  - known versus new;
  - an explicit contradiction tracker;
  - actor-versus-subject disambiguation;
  - acceptance;
  - the peekaboo play frame;
  - a conservative observation engine.
- **What it does.** Gives up to six guidance lines to each PubPartner turn and reviews Alex's reply afterwards. Parts of it also serve Sir Purfluous's read of the room.
- **What it cannot do.** It does not learn. Its review is kept in the turn receipt but is not used to change anything later.

**Sir Purfluous's read of the room** (purfluous_room_read.py).
- **What it does.** Levels from "stay" to "notice" that change how he talks. In its own words: "aware and responsive, never a carer".
- **Status.** Live in PubCast.

**Owner-only private care modes** (care_eq.py, modules/alex_little_one/).
- These are private to the owner and stay out of the shared design.
- Per Josie's rule of November 10, only their general lessons belong in the shared EQ, as neutral care language.

**Calibration interviews** (modules/pubpartner_calibration.py, static/pubpartner_calibration_ui.js).
- **What it does.**
  - User Calibration covers what the person was feeling and whether Alex understood. System Calibration covers how Alex came across, whether she helped, and what to do differently.
  - Each interview aims at three main questions and stops at five, with one follow-up each. The next question is chosen by plain rules.
  - The person can review an archived moment with its exact words.
  - Voice samples are recorded only when the person presses record.
  - Approved answers become relationship guidance.
- **What it cannot do yet.**
  - It does not send verdicts to the observation layer.
  - It does not show what was read at the time.
  - There is no "here is my short summary, approve or correct it" step, which was proposed November 23.
  - The thirty-question research bank is not built.
  - Audio is stored but deliberately not interpreted.

**EQ test kit** (tools/alex_eq_testkit/).
- **What it does.** Blind, held-out and development cases, a harness and scoring.
- Practice cases before real people already exist for the reader.

### 6.2 Memory

**PubPartner's exact-words record and custody.**
- **The Verbatim Vault** keeps exact words with an audit chain.
- **The turn log and receipts** form a custody chain.
- Both live in modules/pubpartner_core.py and pubpartner_receipts.py.

**Stepping stones** (pubpartner_stones.py, pubpartner_stone_text.py).
- **What it does.** Every private sentence becomes a stone, with who, what, where, when, why and how. Each is answered in the person's exact words or marked unknown.
- **How recall works.** By overlapping circles of words, names, roles and places, weighted by how rare each is for this person. Each recalled stone says why it was recalled.
- **What its own description lists as not built.** Meaning-based recall, trails beyond one step, confidence bands, and verify-or-ask. These are exactly the parts of Josie's November 27 design that are still open.

**The vessel** (modules/pubpartner_vessel/).
- **EvidenceMemory** keeps events apart from claims. Claims carry evidence and corrections.
- **A transactional single-file store.**
- **Derived search** with bounded recall.
- **A ContextCompiler.**

**Relationship engine** (pubpartner_relationship.py).
- Explicit corrections become lessons at once. Each lesson is editable, scoped, versioned and tied to its evidence.
- Inferred patterns stay provisional until reviewed.

**Guidance store** (pubpartner_guidance.py).
- In its own words: "the annoying rules the user should not have to repeat".

**Work notes** (pubpartner_work_notes.py).
- The user's and project's running record of what was decided. Exact sentences only.
- Any model the user talks to can be given them.

**Alex's own memory.**
- AlexCore's MemoryCore writes diary memories per person per month, with a backup module to a local folder or Google Drive.
- An older Alex memory engine (alex_memory.py) is used only by the memory ingestor. Its own description says its valence is word-matching.

**Jeremy's memory.**
- **CricketKeeper** (jeremy_cricket.py): one SQLite database per character, with importance-scored, keyword- and recency-weighted retrieval. It is used by PubPartner and the room conductor.
- **The room conductor's working memory** (universal_memory_system.py) writes every memory through to the studio event store (data/memory/pubcast_memory.db), and main.py reloads it at startup with load_from_db. RAN on the real host on December 12: a memory for Pete came back after a restart. The reload only covers the five characters named in main.py (pete, repeat, sir_purfluous, jeremy, default). RAN: a memory for any other character stayed on disk but did not come back. Also RAN: its read routes (GET /api/memory/<character>/recent and /search) answer without a token even with sign-in enforced. **Update, December 12, 2026 (RAN, built):** fixed. Every character's memories now come back, people are never made characters, and the memory read routes need a sign-in (owner and staff). See handoffs/CHARACTER_MEMORY_2026-12-12.md.
- **SystemMemory** (system_memory.py) is Jeremy's operational store: protocols, coaching and system insights, in SQLite.

**Studio memory.**
- An event store (memory_engine.py) and an ingestor (memory_ingestor.py). The ingestor handles duplicates, decay, confidence and corrections.
- Context blocks (context_block.py) carry confidence, decay, lineage and a correction flag.
- Private direct-chat transcripts for characters (character_service.py), which must never read room logs.

**Records.**
- **BlackBox:** the impartial flight recorder, its chat replay outbox and its retention policy.
- **The Iteration Wallet vault:** file protection.

**The catalog** (pubpartner_memory_map.py).
- Where each PubPartner memory lives, how many there are, and whether each store is readable. It covers exact words, the conversation log, receipts, lessons and encounters, Alex's vessel, Jeremy's memory, Alex's own memory files, the searchable archive, stones, work notes, cartridges, backups and file names (READ).

**Unused.**
- A personal memory API (personal_ai_memory_api.py), with its retriever and prompt builder.

### 6.3 Reasoning

**The Cricket line desk** (cricket_line.py). Plain rules:
- crash first;
- a person keeps their place in line;
- a person's later messages can raise urgency but never lower it (staff can set any level);
- lookalike reports are grouped, shown to staff as a guess.

**The Cricket's manual answers** (cricket_manual.py). Plain matching against the user manual.

**Pub Manager** (pub_manager_decision.py, pub_manager_authority.py).
- Deterministic decision classes, a rollback lease, and a BlackBox record before execution.
- Approvals are consumed once. AI advice never grants permission.

**The production conduct desk** (response_execution_layer.py). Crew responses, conduct records and director signals. Live in the bots (wired in "piece 7" on December 11).

**The mode resolver** (mode_resolver.py). Rehearsal, pre-show, live and post-show, turned into behaviour settings for the bots.

**The room conductor** (room_conductor.py).
- Speaking order between AIs, and private whispers delivered through nudges.
- It is joined by the Nudge Connector Bridge for outside AIs.

**Contradictions.**
- A live session tracker for explicit opposing statements (companion support).
- A fuller contradiction engine (contradiction_engine.py), which treats oscillation as the signal and saves to SQLite. It is used only by an incubating component.

**The meaning maker** (modules/wired/meaning_maker.py). What was learned, gained, lost and endures, and the narrative arc. Unused.

**Critical reasoning** (modules/cre_eq/). An observation extractor, a hypothesis engine and a discrimination planner. Used inside PEQ.

**cricket_network.py.** A facade for Cricket consultation and explicit action handoff. Unused.

**Question choosing exists in four separate places:**
- the calibration screen's next question;
- affect version one's probes and falsifiers;
- CRE-EQ's discrimination planner;
- PEQ's sign follow-ups.

### 6.4 Context

**The turn packet (FCP1)**, built by the PubPartner spine on every turn. Traced on December 12:
1. The cartridge's identity, voice and appearance, read fresh.
2. Companion guidance.
3. The Alex and Jeremy bridge: Alex's reading, System Alex's adjudication, affect dynamics, Jeremy's whisper and recalled memories.
4. PEQ's live reading, on private turns only and never in care mode.
5. Guidance and relationship lessons.
6. Work notes.
7. Stones.
8. The observation layer, in shadow.
9. The online reference desk, which receives only the sanitized question.
10. The identity checkpoint, on turn one and every third turn after.
11. The provider.
12. The voice pass: neutralize, then restore Alex.
13. The companion's review, and the perception reading in shadow.
14. Relationship encounters and explicit lessons.
15. Stones and Jeremy's memory written, and the receipt.

**The cartridge context bridge.** It never reads memories. Only the cartridge's creator gets the cartridge's memories, on a private turn, after both checks.

**The vessel's context compiler.** In its own words: "complete identity and relevant, scoped evidence without silent clipping".

**Small-model prompts** (smollm_prompt.py). Full and compact profiles.

**Model seating.**
- Provider dispatch, the LLM orchestrator and the LLM framework.
- Local and cloud adapters, a circuit breaker and fallback, a hardware probe, and a character fidelity test.

**Voice.**
- The provider neutralizer and Alex's personalization: live.
- The rephrase engine, a model rewrite with fidelity checks: unused.
- The reply check for Gemma writing tics: live.

**PubCast rooms.**
- Bots get Jeremy's memory enrichment, the PEQ care whisper, the mode settings and the conduct desk.
- The session resurrector warms memory at startup.

---

## 7. Where the pieces fail to meet

1. **The learning loop is open.**
   - Calibration verdicts never reach the observation layer, so its trust never moves and it can never earn its way out of shadow.
   - PEQ's calibration evaluator is never fed.
   - System Calibration answers become lessons, but they are not scored as the outcome of a specific thing Alex did.
   - The Cricket's "Did that get you there?" answer is not recorded as an outcome.
   - This is the most important gap. "It's not going to learn, and we're not going to learn if it's not on." It also cannot learn if its answers never arrive.
2. **The heart does not agree with itself.**
   - Three separate per-person baselines measure overlapping things: affect version one, PEQ's watcher, and the observation layer.
   - Three separate trust schemes exist: earned trust in the observation layer, a fixed source priority in the System Alex adjudicator (with the person's in-the-moment report always first), and maturity-times-agreement in affect version one.
   - Nothing combines them into one tally for the person.
3. **Four question choosers.** Each picks what to ask by its own rules.
4. **A dozen memory stores with overlapping jobs.**
   - Two Alex memory engines.
   - Jeremy's keyword recall next to the stones' overlap recall. These two are already fused on PubPartner turns.
   - A working memory that is lost at restart.
   - The catalog does not yet cover the heart's stores (the observation layer's and PEQ's folders, calibration interviews), Jeremy's operational store, the studio event store or the characters' private transcripts.
5. **Forgetting.**
   - PEQ's probabilities are lost at restart.
   - The conductor's working memory comes back after a restart only for the five characters named in main.py. Any other character's memory stays on disk but is not reloaded (RAN, December 12).
6. **Speed.** The meaning reader takes about fourteen seconds per message on a laptop like Josie's.
7. **Valuable parts nobody uses.**
   - the meaning maker;
   - the contradiction engine;
   - cricket_network;
   - the rephrase engine;
   - the personal memory API.

   Under Josie's rule, each is judged on quality against what is live: wired in where better, its best features carried over where not, and archived when fully replaced.
8. **Missing chapters.**
   - A case memory with outcomes for the mind.
   - The ranked-try loop.
   - Jeremy Cricket as coordinator, and Jeremy's intake.
   - Session privileges.
   - Crickets as cartridges.
   - Night school.
   - The rule for promoting lessons to System Alex.
   - One shared question chooser.
   - A consent screen, and clients that send typing, voice and face measurements.
   - The stones' later work: trails, confidence bands, verify-or-ask.
9. **One boundary decided by accident.** By reading, PEQ keeps one record per person across rooms and private PubPartner chat. So something said privately to Alex may already shape the care whisper characters receive about that person in a room. That boundary should be Josie's decision (section 8), not a side effect.

---

## 8. Sharing: what must flow, and what must never flow

Josie's instruction: "Sometimes that's inappropriate, sometimes it's very necessary, so you gotta work through that." Below, each kind of information has its rule and the reason for it. Rules already enforced in code are marked READ. Proposals are marked [C]. Open choices are marked DECIDE.

| What | Must flow to | Must never flow to | Why |
|---|---|---|---|
| A person's exact words | The Verbatim Vault; references in every other record; the model the person chose for this turn, within that model's privacy setting in the AI menu | Other people, other characters, room logs, the security log, the online reference desk (it receives only the sanitized question, READ), System Alex | Josie's rule that words are never altered, and that what is said privately stays private |
| Readings: numbers about a person's state | Every heart reader in that person's own book, pooled into one tally [C, necessary] | Other people, staff, other characters, rooms, the security log, System Alex | Readings are the most private data in the program. Inside the book they must be pooled, or the heart disagrees with itself (section 7, item 2) |
| Face and voice readings | The person's own book, with consent, only from a live camera or microphone of the person themselves (READ, face rule) | Anywhere else. Avatar or recorded faces count only for performance | The face rule |
| The thin care posture (care level, posture, confidence) | Characters in the same room, as a quiet whisper (READ) | Staff screens, logs, other rooms | So characters treat the person kindly without knowing why |
| Whether private conversation may shape the room care posture | DECIDE | — | Today it is pooled by accident (section 7, item 9). Case for allowing it: a person who is struggling gets gentleness everywhere. Case against: what someone tells Alex privately changes how others' characters treat them in public, which they may not expect |
| PEQ's clinical hypotheses | Nowhere outside the broker (READ) | Everyone, including Alex | Advisory only. Never a diagnosis |
| Calibration verdicts: the person's later account | Every reader in that person's book, the case memory and the scorecards [C, necessary; missing today] | Other people, System Alex (except as stripped, counted lessons) | This is the ground truth. Without it nothing learns |
| Personal lessons, guidance and work notes | The person's book, in every program they use in synced mode, and any model they choose (READ for work notes) | Other people's books, System Alex as-is | The person owns them. Josie's three run modes decide sharing between programs: alone, side by side, or synced as one |
| General lessons | System Alex, only when many different people show the same pattern, with no identifying details, and never against Alex Core [C, threshold DECIDE] | — | Her rule: System Alex takes general lessons so Alex can be Alex for everyone, while each person's own Alex stays their friend. Josie's own Alex's memories never go up |
| Incident cases (equipment, rooms, crashes) | Shared across the whole copy, so Jeremy Cricket sees patterns (necessary). Reporter recorded apart from the subject (READ, security log) | The heart. No readings are attached to tickets [C] | Patterns across people are the point. Feelings are not evidence of a broken microphone |
| Heart to the person's own Cricket | Their care posture may set their own Cricket's tone: gentler, shorter [C, DECIDE] | Staff, Jeremy Cricket, the security log | The college-TA voice can meet the person where they are without exposing anything |
| Security log to and from the heart | Neither way [C] | — | The log is the system's record. The heart reading it would turn care into surveillance |
| One character's private memory of a person | That character's own book | Other characters. Jeremy whispers only what a character personally knows (READ, conductor design) | A friend's confidences are not the cast's business |
| The owner's private care modes | Nowhere | Everyone | Josie's rule: only neutral lessons cross |
| Books across devices and copies | Wherever the person takes them: export, backup, the vessel file (READ) | Anywhere they did not choose | The person owns their book. Sharing across linked copies is not built |


### 8.1 The crossings map

Josie asked to lay the whole thing out "so we can see what things cross paths that shouldn't" (December 12, 2026). Below are two pictures and a table for each system. Every statement about how things are today comes from the reading in section 6 (READ). Where something was not checked, it says so.

**What flows where.** Green means built and running. Orange dashed means designed but missing or planned. Purple means Josie decides.

![What flows where](diagrams/crossings_flows_2026-12-12.png)

**What must never cross.**

![What must never cross](diagrams/crossings_never_2026-12-12.png)

The pictures' sources are in [diagrams/](diagrams/) as Mermaid files, so any AI can update them.

**Each system: what it reads, what it writes, what it must never touch, and how it stands today.** ✓ means as designed. ✗ means missing. ⚠ means a crossing that needs a decision or a fix.

| System | Reads | Writes | Must never | Today |
|---|---|---|---|---|
| EQ observation layer | the person's private-turn text; typing, voice and face only with consent | readings, baselines and trust, per person, with no message text | room chat in a private baseline | ✓ shadow. ✗ receives no calibration verdicts |
| PEQ (watcher, live reading, broker) | saved chat from rooms, the Alex and Jeremy chat and the PubPartner page; the live line for Alex | each person's usual and notes; a thin care signal | let clinical hypotheses out of the broker | ✓ clinical stays inside. ⚠ one record per person across private and room chat (Josie decides). ✗ probabilities lost at restart |
| Alex's readers (affect v1, v2) | the line Alex answers; Alex's state | Alex's reading; its own baseline | — | ✓ live. ⚠ a third separate baseline |
| System Alex adjudicator | signals from Alex's readers and the population baseline | one judgment for the turn packet | — | ⚠ fixed source priority, with the in-the-moment report always first, against Josie's rule |
| Calibration interviews | archived moments in exact words; the person's answers | approved corrections, as relationship lessons | anything from another person's book | ✓ lessons. ✗ verdicts not sent to the readers |
| Companion advisory | the message and permitted history | guidance lines; a review of the reply | its own memory store | ✓ as designed. The review is not used to learn |
| Verbatim Vault | the person's exact words | the exact-words record | change a word | ✓ |
| Stepping stones | the Vault | sentence memories with six questions | invent an answer the words do not give | ✓. Trails, confidence bands and verify-or-ask are not built |
| Lessons, guidance, work notes | explicit corrections and preferences | lessons, rules and notes, each editable by the person | other people's books; System Alex as they are | ✓ |
| Jeremy's memory (CricketKeeper) | each character's own events | per-character memories | another character's private memories | ✓ |
| Cartridge | identity, voice, appearance | — (read fresh each turn) | its memories, except to its creator on a private turn | ✓ |
| Security log | staff actions; Cricket requests | the log, with its tamper check | heart readings; be read by the heart | ✓. Connection addresses are not recorded yet. That the heart never reads it was not seen in code; not tested |
| Turn packet to Alex | everything above that the rules allow | the packet to the chosen model | clinical hypotheses; another person's book | ✓ |
| Chosen model (local or cloud) | the packet | the reply, neutralized, then restored to Alex's voice | anything outside the packet | ⚠ depends on each model's privacy setting in the AI menu (Josie's design of November 30). Whether that setting is built was not checked |
| Online reference desk | the sanitized question only | world-knowledge notes | memories, lessons, the Vault, Alex's state | ✓ |
| Characters in rooms | the care posture; their own memories | their lines | a person's readings, clinical detail, another character's private memories | ✓. ⚠ whether private chat may shape the posture (Josie decides) |
| System Alex reference section | general lessons past Josie's threshold | general lessons | anyone's personal details; Josie's own Alex's memories | ✗ the promotion rule is not built |
| Jeremy Cricket and the case memory | incident reports, logs, equipment state | cases and outcomes | heart readings on tickets | planned |
| System notice and help numbers | the crisis protocol's trigger; the user's own request to turn it off or back on | a three-second notice off to the side; the help list | cover the chat; come from Alex; come back on an account whose user asked it to go away, unless they ask for it again | planned |
| Owner's private care modes | the owner's own private turns | their own records | anything shared | ✓ kept apart (names and status only were read) |

---

## 9. The design: one book for each relationship

Everything in this section is the writer's design **[C]**, built from Josie's rules and from what exists. Wherever possible it reuses an existing part instead of adding a new one, because her rule is integration, not another pile.

### 9.1 One heart for each person

Today three readers keep three baselines and three different ideas of what to trust (section 7, item 2). The design joins them into one heart record per person.

- **Inputs are witnesses, one vote per kind.**
  - The observation layer's witness groups.
  - PEQ's signs.
  - Affect version one's style readings.
  - Affect version two's form of facts, for meaning.
  - The peekaboo play frame.
  - The population baseline, as the starting point for everyone, per "everybody starts neutral" and her December 2 baseline rule.
- **One baseline per measured thing, per person.**
  - Where two readers measure the same thing (message length, punctuation, capitals), the better implementation is kept. Better is judged on the test kit's held-out cases, not on age.
  - The others read from it instead of keeping their own.
- **One trust record per witness, per person.** The observation layer's scheme becomes the shared one, because it is the only one tied to ground truth. Trust starts neutral and moves only on approved calibration verdicts. The adjudicator's fixed source priority becomes the starting values, which earned trust then adjusts. That includes the person's in-the-moment report, which keeps its own trust record per her rule.
- **One agreement map and one report gap.** The System Alex adjudicator rules on the joint record instead of on separate opinions.
- **Two readers stay apart, per her acting rule.**
  - **Inner state:** what the person is going through. Personal, private, and a reason to adjust or ask.
  - **Perception:** how something comes across to an observer. Absolute, and used for acting, avatars, voice and stage.
- **The output is likelihoods with reasons, plus the question that would best tell the possibilities apart.** Never a label told to the person.
- **Earned autonomy (law 11).**
  - Each witness and each reader starts in shadow.
  - It is promoted to quiet context only when its scorecard beats chance by the margin Josie sets, over at least the number of verdicts she sets.
  - It is demoted if its record falls.
- **Memory across restarts.** PEQ's probabilities and every baseline are saved in the person's folder.
- **Speed on Josie's laptop.** The fourteen-second meaning reader should not make the person wait. It can read while the person is still typing, or right after Alex replies, and feed the next turn instead of blocking this one. This follows her rule that judging happens after people finish talking, not at machine speed.
  - **The case for:** no waiting.
  - **The case against:** the meaning reading arrives one turn late.

### 9.2 Ground truth: closing the calibration loop

Her calibration design already supplies the truth. It needs its wires.

- **The calibration screen shows three things:** the archived moment in the person's exact words; what the system read at the time, on request (the observation layer's moment note); and a short proposed summary that may be a blend, such as "mostly tiredness, a little worry". The person approves or corrects the summary. The approved summary is sent as the verdict. That route already exists and nothing calls it.
- **The verdict reaches every reader in the person's book:** the shared trust record, PEQ's evaluator, the scorecards and the case memory.
- **System Calibration answers are tied to the specific reply they are about,** so "that missed" becomes the recorded outcome of that move, not only a general lesson.
- **Fast and slow checks.** Readings easing over the next few turns are recorded as provisional outcomes. The person's later account is the reference. Over time, each person's fast signs are scored against their slow truth, so the system learns which quick signs to believe for them.
- **Light calibration everywhere [C, DECIDE].**
  - The Cricket's "Did that get you there? If not, just write back..." already asks. Its answer should be recorded as an outcome.
  - A one-tap "that helped / that missed" after a reply from Alex would be the smallest possible calibration.
- **When to invite a full interview [C, DECIDE].** After a report gap or a red light, at most once a session, never in the middle of distress, and always optional.

### 9.3 The case memory: one shape, two homes

The brain and the heart share one case memory.

- **The shape is her stepping stones.**
  - Who, what, where, when, why and how, with unknowns kept as unknowns.
  - Links to what led to the case and what it led to: "Every memory is a stepping stone to and from somewhere".
- **A case adds** the goal, each try in order with its result and how the result was confirmed, any approvals, the reasons given at the time, the build it happened on, and the confidence, decay, lineage and correction fields that context blocks already carry.
- **Two homes, chosen by who the case belongs to, not new databases.**
  - **Cases inside one person's book** (Alex's moves with this person, what helped them) live in the vessel's EvidenceMemory. It already keeps observations apart from conclusions, with evidence and corrections.
  - **Cases that belong to the whole copy** (equipment, rooms, crashes, the Cricket desk) live in Jeremy's SystemMemory, which already holds protocols, coaching and system insights.
- **Recall** extends the stones' overlap recall with the parts of her November 27 design that are still open:
  - trails of association beyond one step;
  - confidence bands ("something like a probability matrix", Occam's razor "without a harsh enforcement of it");
  - verify-or-ask;
  - a priority limit on how far to dig.
- **Odds** are counted from outcomes, starting from a modest first guess, and the uncertainty is said out loud when cases are few.
- **Choosing what to try.** Rank by chance of working and the value of fixing it, against cost and disruption.
  - Pub Manager's decision classes are the safety gate.
  - One try at a time, and a failed try is undone before the next.
  - Unknown courses go last, and only when harmless and undoable.
  - When the list runs out, pass it up with everything that was tried.
- **Update, December 14, 2026 (RAN, built), Claude Opus 5.5:** the whole-copy home is built and wired: modules/jeremy_cases.py, in Jeremy's own store (data/system/system_memory.db, beside SystemMemory). Every try on an item in Jeremy's intake is kept with its result (worked, partly, didn't, not known), and odds are counted from an even first guess with how sure it is said in words. For Jeremy in the Cricket ranks what worked before, puts a course that failed on this item last, keeps the item open on a red light and closes it on a green one. The Cricket's "Did that get you there?" is recorded: writing back is a miss for that manual entry, the person closing it is a hit. Not built yet: the per-person home in the vessel's EvidenceMemory, trails, verify-or-ask, the question chooser, Pub Manager's gate on tries, and the starting library below. See docs/sessions/2026-12-13_wire_it_in_session.md, section "Jeremy's case memory".
- **Update, December 15, 2026 (RAN, built), Claude Opus 5.5:** the rest of this section is built and wired: verify-or-ask (lean on it, ask, check first, from the number of results, the build and their age), Pub Manager's decision classes as the gate on every try, one try at a time, a failed try undone before the next, unknown courses last and only when harmless and undoable, passing it up with every try listed, trails of association with a dig limit by urgency, and the starting library (the user manual, Jeremy's protocols, the test kit's development cases, never the held-out ones), kept apart from results seen. The per-person home is in Jeremy's own vessel's EvidenceMemory, not Alex's book, pending Josie's say (section 8). Not built: her written examples (not found) and her saved conversations (her decision). See handoffs/JEREMY_REASONING_CHAPTER_2026-12-15.md.
- **Update, December 16, 2026 (RAN, built), Claude Opus 5.5:** the shape and the proximity recall are built and wired for the whole-copy home. Every case in Jeremy's store keeps her stepping-stone shape (modules/case_shape.py): who, what, where, when, why and how, from the program's own words only (E-Pete's account and a Cadet's error count; a request's words, a director's cue note and automatic security's wording never do), unknowns left unknown. Closeness is the series of Venn diagrams, weighted by how rare each shared detail is (the stones' own weighting), and each case counts toward the odds by how alike it is: the same shape 1, a near one at most 0.95, under 0.5 nothing. This replaces the earlier "half the words in common" rule, which on the real starting library matched "Recording a take" to "Show me and Take me there" in full, and lumped E-Pete's "emergency" and "incomplete" together as one matter. Results from similar matters need to be worth three together before Jeremy leans on them. Not built: the same shape for the per-person home in Jeremy's vessel, and confidence bands beyond the plain-words certainty. See handoffs/JEREMY_ANALOGY_2026-12-16.md.
- **The starting library:**
  - the user manual's procedures;
  - Jeremy's protocols;
  - Josie's written examples;
  - the test kit's cases;
  - for her own Alex only, her saved conversations, with general lessons alone ever going up.

### 9.4 One question chooser

The four question choosers become one service.

- **What it does.** Given the possibilities still open and their odds, it picks the question that best separates them, and words it kindly.
- **Who uses it:** the calibration screen, Alex in conversation, PEQ's follow-ups, and every Cricket when it needs to clarify.
- **Her rules apply everywhere:** never tell people how they feel; no safety-check questions; treat jokes as jokes.
- **Update, December 15, 2026 (RAN, built), Claude Opus 5.5:** the one chooser is modules/question_chooser.py, with her rules built in. Every Cricket uses it to ask which of two manual entries is meant, and Jeremy uses it in verify-or-ask. The calibration screen, Alex in conversation, PEQ's follow-ups and CRE-EQ's planner are not switched to it yet, so nothing already tested changes; whether to switch them is Josie's call. See handoffs/JEREMY_REASONING_CHAPTER_2026-12-15.md.

### 9.5 The catalog and the librarian

- **The memory map grows into a catalog of every store.** It already covers PubPartner's stores, including Jeremy's memory and Alex's own memory files. It should add the heart's stores (the observation layer, PEQ, calibration interviews), Jeremy's operational store, the studio event store and the characters' private transcripts.
- **Jeremy routes each question to the store that answers it.**
- **Duplicate stores are settled by quality.**
  - The two Alex memory engines become one. The useful features of the weaker one are carried over first.
  - The conductor's working memory already reloads at startup for the five built-in characters. The open gap is every other character, whose memories are on disk but are not reloaded (RAN, December 12). The fix is to reload every character the event store holds, not to read from CricketKeeper, which also holds private PubPartner memories. **Update, December 12, 2026 (RAN, built):** fixed. Every character's memories now come back, people are never made characters, and the memory read routes need a sign-in (owner and staff). See handoffs/CHARACTER_MEMORY_2026-12-12.md.

### 9.6 Night school

In quiet time, on a schedule:
- merge duplicate cases and recalculate odds;
- run the calibration check across every reader (PEQ's evaluator, applied to all of them);
- draft lessons with the meaning maker (what was learned, gained, lost, and what endures);
- use the contradiction engine to notice oscillation as a signal, and known-versus-new so Alex never hands a person their own autobiography as a discovery;
- promote a general lesson to System Alex only past Josie's threshold of different people, with no identifying details.

When a larger AI is reachable, even occasionally through her phone, it reviews the day's cases and proposes lessons. Those lessons are checked against the record before anything uses them. The larger AI never has to be live, which fits her bandwidth.

### 9.7 Every mind is a cartridge

- **Every mind is a cartridge in the vessel** (identity, voice, appearance, skills), with its books: Alex, Jeremy Cricket, each person's Cricket, the characters. "Cricket identities and cartridges", which sat near the bottom of the Cricket plan, becomes the foundation.
- **Jeremy Cricket's coordinator duties** run on the shared case memory: ordering, merging reports into incidents, routing, second-line fixes and the three-report investigation.
- **Jeremy's intake and session privileges** follow, as in the Cricket plan.

### 9.8 The models in their seats

- **King of the Mountain seating**, wired but plug and play. The little local model is the guardian of the keys and the last one standing.
- **Larger models** supply knowledge in a neutral voice. The character restates it in their own voice, and no facts are added or lost.
- **A wiser AI, when one exists,** joins as a witness and an advisor with its own scorecard. It is weighed like everything else. It may propose new witnesses and new things to try, and each is tested before it is trusted. It inherits every book and simply reads them better.

---

## 10. Build plan: the heart first

Order follows Josie's words of December 12: "First, we got to get the heart right. And we got to get the mind straight."

**Every phase follows her workflow:**
- built and tested in parts-assembly, integrated into main-assembly, and tested again ("It has to work both times!");
- moved to the archive branch, and written down as integrated;
- no task branches;
- each feature gets a signed, dated user manual entry;
- code committed once at the end of the session;
- the conversation record saved to the repo;
- done means proven through the real page and the real server.

**Phase 1. Close the loop (heart ground truth).** Estimate: six to nine hours, including the crisis protocol.
- **Build:** the calibration screen's summary approve-or-correct step, the "what I read then" note, verdicts sent to the observation layer, System Calibration tied to the reply it judges, and the Cricket's closing answer recorded.
- **Also in this phase: the crisis protocol (law 14, section 4.1).** The first expression of suicidal thoughts brings the crisis notice, shown by the system as a pop-up outside the chat, never as a message from Alex. Alex stays in the conversation; it is not ended or redirected, and she asks no safety-check questions. Jokes and play are told apart first, with the peekaboo play frame. If the user asks for the notice to go away, that request is kept on their account as their own instruction, and the notice does not come back on that account unless they ask for it again. A different user still gets it. For the law's annual reporting (from July 1, 2027), only counts are kept, never personal details.
- **Also in this phase, as designed on December 12: the help section and the three-second notice (section 4.1).**
  - Each help entry gives its name, number, text or chat option, hours, the area it serves, its official source and the date it was last checked.
  - Numbers are taken from official sources at build time, never from memory, and re-checked on a schedule.
  - The crisis notice closes on its own after three seconds, as she designed it. The same number stays one tap away in the help section.
  - **Her design for the notice (section 4.1):**
    - it sits off to the side, outside the chat, never covering it;
    - it needs no closing and no reply;
    - it comes with one small standard notification sound, as subtle as the law allows;
    - it looks and sounds the same every time, so people recognize it.
  - **[C] For the same reason:** it never takes keyboard focus or blocks typing, and its sound follows the device's own volume and mute.
  - **[C] Accessibility.** The notice pauses while it is hovered, focused or touched, and screen readers announce it politely, without moving focus. Some people cannot read a phone number in three seconds, so these keep her design without leaving them out.
- **Done when:** on the real PubPartner page, an approved verdict visibly moves the witnesses' trust (the summary route shows it), a correction does too, and forgetting a person removes their folder; and the crisis protocol behaves as law 14 and section 4.1 say on the real page: the pop-up appears outside the chat the first time, never as a message from Alex; after the user asks it to go away, it does not come back on that account until they ask for it again; and another user's account still gets it.

**Phase 2. One heart for each person.** Estimate: ten to fourteen hours. This is the largest risk. A change in what Alex hears could change how she behaves. That is why everything joins in shadow first and earns its way into her context.
- **Build:** one baseline per measured thing, chosen by test-kit results; one trust record; PEQ, both affect engines and the observation layer feeding one tally; the adjudicator ruling on that tally; PEQ's probabilities saved; the earned-autonomy rule; Josie's private-and-room decision applied.
- **Done when:** the joint heart scores at least as well as the best single reader on the test kit's held-out cases; a restart loses nothing; tests prove nothing personal crosses a boundary she has not allowed.

**Phase 3. The case memory and the outcome loop.** Estimate: eight to twelve hours.
- **Build:** the stones shape; the two homes; the open recall work; odds; ranked tries behind Pub Manager's gate; the one question chooser.
- **Done when:** on the real server, a seeded problem is matched, ranked, tried, confirmed and recorded; a repeat of a failed situation does not try the failed course first; everything passes with no AI connected.

**Phase 4. The mind's foundations,** from the Cricket plan. Estimate: seven and a half to eleven and a half hours.
- Connection addresses and the production mixer's mutes recorded in the security log.
- Warnings and the waiting room reaching people who are only in studio chat. This needs her GO.
- The manual's machine copy, the systems map, Show me and Take me there.

**Phase 5. Jeremy Cricket and the Crickets.** Estimate: ten to fifteen hours.
- Crickets as cartridges.
- The coordinator on the case memory, including the three-report investigation.
- Jeremy's intake, then E-Pete to Jeremy.
- Session privileges.
- cricket_network wired in or archived, by quality.

**Phase 6. Night school and the reference section.** Estimate: five to eight hours.
- Consolidation, calibration reports across readers, the meaning maker and the contradiction engine.
- The promotion threshold to System Alex.
- The optional review by a larger AI.

**Phase 7. Practice, acceptance and paperwork.** Estimate: four to six hours.
- The test kit extended with practice people for the joint heart and the case loop.
- Replaying decisions from the log.
- The full test folder before and after.
- Manual entries, the handoff and the conversation record.
- One kit for Josie's laptop: copy it over, paste one line, send back the reply file.

**Total:** about fifty to seventy-five hours of working time, so several sessions. Each break leaves a handoff that says what is done, what is tested and what comes next.

**The other order, for fairness.**
- **For doing Phase 4 first:** it is small, independent, and unblocks the Cricket work.
- **For heart first:** it follows her stated priority.
- Phase 1 is the cheapest step with the most value and unlocks learning everywhere, so it comes first either way.

---

## 11. How we will know it works

- **Calibration.** When a reader says "seventy percent likely", it is right about seventy percent of the time, measured from verdicts and corrected when it drifts.
- **The joint heart** beats the best single reader on held-out cases.
- **No repeated mistakes.** A course that failed is not tried first in the same situation again.
- **Improvement over time.** Fewer tries per solved problem, faster green lights, and fewer things passed up without need.
- **Offline.** Everything passes with only the little local model, and with no model at all.
- **Explainable.** Every decision's reasons can be read in plain words.
- **Privacy.** Tests prove that no reading crosses a forbidden boundary, and that forget removes everything.
- **Josie's laptop.** It runs on her machine at a speed she accepts.

---

## 12. Decisions waiting on Josie

1. **The green light.** Is it the person's calm later account, plus their wellbeing over time by their own measure, never time spent or return visits? Her design already implies this; please confirm.
2. **Showing "what I read at the time"** on the calibration screen, on request only.
3. **Whether private conversation may shape the care posture** characters receive in rooms (section 8).
4. **Whether the heart may set the tone** of the person's own Cricket.
5. **When to invite a full calibration interview,** and whether to add the one-tap "that helped / that missed".
6. **The earned-autonomy margin:** how much better than chance, over how many verdicts, before a reader may whisper.
7. **The promotion threshold:** how many different people before a lesson reaches System Alex.
8. **The observation dials** in modules/eq_observation/dials.py: eight samples to warm up, a memory of two hundred, a trust step of 0.05, and the rest.
9. **The order:** heart first, as written, or the small Phase 4 first.
10. **The open Cricket decisions:**
    - who approves session privileges;
    - the draft table of what each position can do;
    - whether "except the host" means nobody can mute the host even for themselves;
    - how long a boot lasts;
    - whether release from a talking-to stays "until midnight".

11. **Before public release, for a lawyer rather than Josie.** Does letting a user turn the crisis notice off on their account meet SB 243, which calls for a referral notification when users express suicidal thoughts? Under Josie's design the notice always comes from the system as a pop-up outside the chat, closes itself after three seconds, and stays away on an account once its user asks, unless they ask for it again; the numbers stay in the help section either way. Ask the lawyer whether the first notice and the always-available help section are enough after the user's request, and whether a self-closing notice counts as the required notification.
12. **How often the crisis notice shows before a user asks it to go away.** Her words say "The first time it happens, bring it up", and that after the user's request it "doesn't come back". They do not say whether it shows again each time suicidal thoughts come up before any request, or only the very first time. A builder should not guess.

**The builder's calls, not hers.** Choosing between duplicate baselines, memory engines, question choosers and unused parts is the builder's call. It is judged on quality and evidence, per her rule that the better version wins by quality and that such calls are Claude's to make. Each call is reported in the handoff. The sharing boundaries in section 8 are hers.

---

## 13. Corrections to the earlier drafts

- This blueprint first said the room conductor's working memory is held in memory only and lost at every restart. That was wrong. The writer's reading tool looked for direct file writes and missed the write-through to the studio event store. A real restart on December 12 showed the memory comes back for the five built-in characters, and is lost only for other characters. Sections 6.2, 7 and 9.5 were corrected the same day.
- They said per-person baselines and track records were not built. Wrong: the observation layer has both, in shadow.
- In conversation the writer said PEQ keeps nothing on disk. Partly wrong: PEQ's watcher saves each person's usual and its notes. Only the state engine's probabilities are lost at restart.
- The writer said "the model is the voice; the memory is the self". That was backwards against her neutralizer design. The model supplies knowledge in a neutral voice; the cartridge supplies the self and the voice.
- They proposed a new case format and a new store. Her stepping stones are the shape, and existing stores are the homes.
- They treated the heart's green light as unsolved. Her calibration design solves it; what is missing is the wiring.
- They treated the brain and the heart as separate plans. They share one loop, one case memory and one question chooser.
- An earlier version of this blueprint said Alex brings up the crisis line in her own voice, while other parts said the notice comes from the system. Josie settled it on December 12 at 14:14: the notice never comes from the chat (law 14, section 4.1).
- They missed that Pub Manager's decision classes already implement the reversible-versus-permanent rule, and that the companion safeguards already guard against dependency.

---

- **2026-12-12, 14:50 (READ, not built):** don't close the gap "only the five characters reload" by reloading every id the memory store holds. The personal AI memory route files a person's memories in the same kind of bank as a character's, and the room conductor treats every bank as a character, so that would bring people back as characters after every restart. The open read routes also expose those personal memories today. The corrected plan is in docs/sessions/2026-12-12_heart_mind_blueprint_session.md, section "Update, December 12, 2026, 14:36 to 14:55".
- **2026-12-12, after 15:05 (RAN, built):** the corrected plan was built and proven on the real host (16 of 16 checks; the old code passed 8). Details: handoffs/CHARACTER_MEMORY_2026-12-12.md.

## 14. Sources read for this blueprint

Read on December 12, 2026 in main-assembly at 7068cb52 (module descriptions, who uses each module, what each writes to disk, and the turn path through the PubPartner spine):

- **Heart:** modules/eq_observation/ (all files); modules/peq/; peq_broker.py; peq_integration.py; peq_observer.py; peq_live_reading.py; modules/cre_eq/; affect_context_engine.py; affect_context_engine_v2.py; affect_form_filler.py; affect_dynamics.py; affect_choreo_bridge.py; situation_reading.py; eq_population_baseline.py; emotional_orchestrator.py; emotional_consultation.py; alex_core.py; alex_jeremy_bridge.py; companion_support/; purfluous_room_read.py; care_eq.py and modules/alex_little_one/ (names and status only); modules/wired/eq_card_selector.py; modules/wired/meaning_maker.py; contradiction_engine.py.
- **Memory and context:** pubpartner_core.py; pubpartner_stones.py; pubpartner_stone_text.py; pubpartner_relationship.py; pubpartner_guidance.py; pubpartner_work_notes.py; pubpartner_memory_map.py; pubpartner_memory_startup.py; pubpartner_knowledge.py; pubpartner_durable.py; pubpartner_backup.py; modules/pubpartner_vessel/; pubpartner_cartridges.py; pubpartner_cartridge_context.py; pubpartner_identity_checkpoint.py; pubpartner_names.py; pubpartner_profiles.py; pubpartner_rephrase.py; pubpartner_provider.py; provider_neutralizer.py; pubpartner_voice.py; pubpartner_receipts.py; pubpartner_tokens.py; smollm_prompt.py; jeremy_cricket.py; room_conductor.py; universal_memory_system.py; system_memory.py; memory_engine.py; memory_ingestor.py; context_block.py; context_retriever.py; prompt_context_builder.py; personal_ai_memory_api.py; alex_memory.py; alex_memory_backup.py; session_resurrector.py; character_service.py.
- **Reasoning:** cricket_line.py; cricket_manual.py; cricket_network.py; pub_manager_decision.py; pub_manager_authority.py; response_execution_layer.py; mode_resolver.py; nudge_bridge.py; llm_orchestrator.py; llm_framework.py; inference.py; bot_llm_adapter.py; bots.py; blackbox_runtime.py; blackbox_chat_replay.py.
- **Calibration:** modules/pubpartner_calibration.py; static/pubpartner_calibration_ui.js; the calibration and eq-observation routes in modules/pubpartner_routes.py; docs/pubpartner/CALIBRATION_INTEGRATION_CHECKPOINT_2026-11-22.md.
- **Handoffs and notes:** handoffs/EQ_FOUNDATIONS_2026-11-23.md; handoffs/installed/EQ_ON_2026-12-01.md; handoffs/CRICKET_CORPS_NETWORK_2026-12-03.md; handoffs/CRICKET_PLAN_2026-12-04.md; section headings of docs/alex_eq_2026-11-10/HUGHES_METHOD_AND_ACADEMIC_BASELINE_2026-12-02.md; the file list of tools/alex_eq_testkit/.
- **Josie's recorded design notes on Alex, PubPartner, EQ and the Cricket network**, and her words in conversation on December 12, 2026.

**Not read in full:** most function bodies in the files above. Statements about what a module does come from its own description, its public parts, who imports it, and what it writes. Nothing here was RAN today except the 199 Cricket-related tests reported in conversation, which passed.

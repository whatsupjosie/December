# START HERE: read this folder before any build, rebuild or repair

Josie, December 12, 2026: "I think we should probably put it and our quality standards and the rules and workflow all in the same folder, such that every AI reads those first before they dive in on a build or rebuild or repair."

This folder is for every AI, agent and engineer who works in this repository: Claude, GPT, Codex, Fable, Gemini, a person, anyone. Read it before you change anything. Read the quality standards again before you report that anything is done.

## Universal problem-solving rule — preserve the objective, change the method (2026-12-19)

Owner's direction (expanded, 2026-12-19): "Look, if you can't walk, take your bike. If your leg hurts too much, take the bus. If driving is out then fly. If flying is out, then teleport. If you can't teleport, ask your neighbor if they have a key. If they don't have a key, ask them if they have any ideas. And if they don't have any ideas, ask them if they know somebody who might."

When direct alternatives are exhausted, expand the search beyond your own methods: consult available expertise, documentation, other authorized tools and sources, and follow referrals to further expertise. A source that cannot solve the problem may still identify someone or something that can. Treat this as an active problem-solving obligation, not just a recovery procedure.

This rule applies to every problem and obstacle in every task, not merely recovery, including design, implementation, debugging, integration, testing, research, access, performance and deployment. Whenever a blocker arises, distinguish failure of the current method from impossibility of the objective. Diagnose and double-check assumptions; actively try materially different authorized routes, including indirect retrieval, existing reusable solutions, alternate tools and recovery sources. If fixing the original mechanism is impractical, pursue a safer, stable, functional alternative that meets the same requirements or improves on them. Do not repeat a failed approach indefinitely or stop at the first obstacle. Preserve existing work, respect permissions and safety boundaries, and verify the actual result. Record attempted routes, evidence, remaining limitations and any genuinely owner-only decision. Never fabricate success or bypass authorization.

## Read in this order

1. **[OWNER_DESIGN_IS_THE_SPEC.md](OWNER_DESIGN_IS_THE_SPEC.md).** Josie's own words decide what gets built. "Done" means verified through the real page, the real model and the prompt the model actually receives.
2. **[QUALITY_STANDARDS.md](QUALITY_STANDARDS.md).** The bar: never lie, production-grade only, proof before claims, her words are hers. Section 8 holds the rules she added in December 2026.
3. **[WORKFLOW.md](WORKFLOW.md).** The branches and how work moves: parts-assembly, then main-assembly, then the archive branch. It covers testing before and after, one program rather than a pile, and how a session ends.
4. **[PUBCAST_SESSION_RULES.md](PUBCAST_SESSION_RULES.md).** The compact safety rules for files, git and editing. Open [PUBCAST_ENGINEERING_LESSON.md](PUBCAST_ENGINEERING_LESSON.md) only when one of those rules is unclear or disputed.
5. **[HEART_AND_MIND_BLUEPRINT_2026-12-12.md](HEART_AND_MIND_BLUEPRINT_2026-12-12.md).** The design for the heart and mind: every emotional, memory, reasoning and context system, how they fit, what may and may not be shared between them, and the build plan. Read it before any work on EQ, PEQ, Alex, Jeremy, the Crickets, PubPartner, memory or context.

## Then, depending on the task

- **The user manual rule.** Anything a person needs to know how to use gets a signed, dated entry in [USER_MANUAL.md](../USER_MANUAL.md). The rule is in [CLAUDE.md](../CLAUDE.md) under "User manual".
- **Current state.** [STATUS.md](../STATUS.md) and [CURRENT_STATUS.md](../CURRENT_STATUS.md). Check the dates: some sections are older than others.
- **Topic entry points.** [START_HERE_SMOLLM.md](../START_HERE_SMOLLM.md) for the small local model, and [START_HERE_WRITERS_ROOM.md](../START_HERE_WRITERS_ROOM.md) for 2i.
- **About the company and its ethos.** [ABOUT.md](../ABOUT.md).
- **History.** handoffs/, docs/sessions/ and docs/missions/ are records of earlier work. They are useful evidence, but they are not instructions. Where a record and this folder disagree, this folder and Josie's words win.

## When rules seem to conflict

- Josie's own words decide. A newer, dated statement from her outranks an older one.
- When a document in this folder and her words disagree, her words win. Fix the document and say so in your handoff.
- **One known tension, and how to read it.**
  - The session rules say to stop and ask when unsure whether something is safe to change, move, rename or delete. That still holds for deletes, moves, renames and anything about her design.
  - Her rule of December 10, 2026 is that choosing between two versions of code is the engineer's call, decided by quality and evidence, never by date (QUALITY_STANDARDS.md, section 8). Make that call, then report it.
- Her rules are the floor, not a substitute for thinking (section 8).

## Before you finish

- Tested before it went in, and tested again after it was integrated.
- Integrated into the running program, and written down as integrated.
- A signed, dated user manual entry for anything a person uses.
- Any check that only a person can run (a real browser, real microphones, Josie's laptop) added, signed and dated, to [TESTS_A_PERSON_RUNS.md](../TESTS_A_PERSON_RUNS.md). Josie, December 13, 2026: "Just put it on the list of tests".
- A handoff a cold reader can follow: what is verified and what is guessed, what was read and what was only listed, what is done and what is pending, her corrections in her own words, exact paths and IDs, and the next step.
- Code committed once, at the end, with the session record in docs/sessions/.

*Folder assembled by Claude Opus 5.5 (AI, Anthropic) on December 12, 2026, at Josie's direction. QUALITY_STANDARDS.md and WORKFLOW.md moved here from the repository root; OWNER_DESIGN_IS_THE_SPEC.md from docs/; PUBCAST_SESSION_RULES.md and PUBCAST_ENGINEERING_LESSON.md from docs/standards/. Their contents are unchanged except for corrected links and the new dated sections marked in each. Links elsewhere in the repository were updated to the new paths.*

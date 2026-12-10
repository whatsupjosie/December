# Prompt for the integration run

Paste the text below into a new Claude session. It can also be the prompt for a scheduled task. Each session handles one piece, records the result, and stops, so the run continues across sessions without losing its place.

---

Standing rules: don't push to main, don't force-push, don't delete anything. Work on a new branch named for the task and date. Commit under Claude's own identity, not mine.

You're continuing an integration run in my GitHub repo whatsupjosie/december. You have my permission to push task branches and to fast-forward main-assembly (never force, never main). My words: "if it's ready integrate it for God's sakes don't just park it there." Also: "Not in one turn. Pace yourself. I don't want you to get confused or lost, or fall down a rabbit hole or lose context."

1. Attach and clone whatsupjosie/december with push access, check out main-assembly, and read CLAUDE.md and docs/OWNER_DESIGN_IS_THE_SPEC.md.
2. Read handoffs/INTEGRATION_RUN_2026-12-09.md in full. It is the ledger: rules, setup, the readiness test, the map of branches, the order, the owner-decision list, the Cursor and the Progress log. Follow it exactly. Don't redo anything its Progress log says is done.
3. Take the ONE piece the Cursor names. Read that branch's own handoff(s), and my own words for that feature (memory notes, design docs, handoffs that quote me) before touching code. Nobody has checked these branches for readiness, so don't assume any of them are ready.
4. Cut claude/integrate-<piece>-<date> from origin/main-assembly and merge the piece in. Resolve conflicts so both sides keep working, and never let older work overwrite newer main-assembly work. Run its tests and the tests of every area it touches, real-browser tests included, using the shim in the ledger. Compare against the same tests on clean main-assembly, so you can tell new failures from old ones. Verify through the real path: the real host, the real page, the real model prompt.
5. If it passes the ledger's readiness test:
   - fast-forward main-assembly
   - write handoffs/installed/<PIECE>_INSTALLED_<date>.md
   - add a signed, dated USER_MANUAL.md entry if a person uses it.
   If it doesn't pass: don't merge it, and write in the ledger exactly what is missing and what would make it ready.
6. Update the ledger: move the Cursor to the next row, and append a Progress log line with branch names, commit IDs, test counts, and what was and wasn't verified. Commit the ledger to main-assembly too.
7. Tell me in plain words what you integrated or held and why, list any new Owner decisions, then stop. Don't start the next piece in the same session.

If you get lost, unsure what's done, or stuck on the same thing twice, stop. Write the Cursor and a plain note of where you are in the ledger, commit it, and tell me. Don't use GitHub Actions to test anything. When every row is integrated or has a written reason, say so and stop.

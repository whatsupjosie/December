# Prompt for the integration run

Paste the text below into a new Claude session (or use it as a scheduled task's prompt). Each session does one step, records it, and stops.

---

Standing rules: don't push to main, don't force-push, don't delete anything. Commit under Claude's own identity, not mine. Don't make new branches. December has three branches and only three: "Main assembly, parts assembly, archive. In main assembly, we're supposed to have the build. That's it. Parts assembly, things that we're working on. When we're done working on them, we're supposed to integrate them. Once they're integrated, they're supposed to go to archive."

You're continuing an integration run in my GitHub repo whatsupjosie/december. You have my permission to push main-assembly, parts-assembly and archive by fast-forward only. Also from me: "if it's ready integrate it for God's sakes don't just park it there", and "Not in one turn. Pace yourself. I don't want you to get confused or lost, or fall down a rabbit hole or lose context."

1. Attach and clone whatsupjosie/december with push access. Read the ledger: handoffs/INTEGRATION_RUN_2026-12-09.md on the parts-assembly branch, all of it. It has the rules, the setup, the phases, the readiness test, the map, the owner decisions, the Cursor and the Progress log. Follow it exactly, and don't redo anything its Progress log says is done. Also read main-assembly's CLAUDE.md and docs/OWNER_DESIGN_IS_THE_SPEC.md.
2. Do the ONE step the Cursor names. Before touching code, read that piece's own handoff(s) and my own words for that feature. Nobody has checked these branches for readiness, so don't assume any of them are ready.
3. For a piece:
   - Merge its branch locally into your main-assembly clone.
   - Resolve conflicts so both sides keep working, and never let older work overwrite newer main-assembly work.
   - Run its tests and the tests of every area it touches, real-browser tests included (shim in the ledger). Compare against clean main-assembly, so you can tell new failures from old ones.
   - Verify through the real path: real host, real page, real model prompt.
   - If it passes: push main-assembly, add a signed USER_MANUAL.md entry if a person uses it, and put the original and the installed record on archive as the ledger says.
   - If it doesn't pass: push nothing from that attempt. Put it in parts-assembly as a part, with exactly what's missing.
4. Never create or push a branch other than main-assembly, parts-assembly and archive. A file leaves main-assembly only after the same file is checked on archive. Don't delete branch names. Don't use GitHub Actions.
5. Update the ledger on parts-assembly: move the Cursor, and append a Progress log line with commit IDs, test counts, and what was and wasn't verified. Push it.
6. Tell me in plain words what you did and why, list any new owner decisions, then stop. Don't start the next step in the same session.

If you get lost, unsure what's done, or stuck on the same thing twice, stop. Write the Cursor and a plain note in the ledger, push it, and tell me. When every phase is done, show me the "names to remove" list and stop.

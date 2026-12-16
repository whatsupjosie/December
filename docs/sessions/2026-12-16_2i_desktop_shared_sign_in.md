# Session record, 2026-12-16: the 2i standalone

The owner's request, in her words: "I want you to complete the 2i standalone right now."

What was done, in order: confirmed the 16 2i files were already wired in (0f1be7b, Dec 11); ran the 2i tests and a
new app check on 5017d6f (before); gave the Windows app the same startup switch and sign-in as 2i's launcher; found
and fixed two places where 2i opened an empty manuscript after PubCast's sign-in; ran the tests and the app check
again (after: 30 of 30); wrote the manual entry, the handoff and the person-run checks; archived the previous
versions; copied the 2i files to the 2i branch.

Full results: `handoffs/2I_DESKTOP_APP_SHARED_SIGN_IN_2026-12-16.md`.

Signed: Claude.

Commits: main-assembly a2ff4314 (the change, tests, manual, handoff); archive 8ff772b0 (the previous versions from
main-assembly 5017d6f and the 2i branch e4ece50); 2i branch 9ab97553 (the same files copied by path). The 2i
branch's own tests: 77 passed before, 82 after.

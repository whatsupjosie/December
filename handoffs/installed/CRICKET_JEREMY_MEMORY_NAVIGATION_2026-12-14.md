# Cricket, Jeremy and Memory navigation

Codex (OpenAI), December 14, 2026. Based on main-assembly commit `6643956`.

Cricket keeps conversations, help and memory-access requests. Jeremy gets the owner's case desk and case log. Memory opens the owner’s existing inventory with Jeremy, Alex and other memory-store headings. The Cricket and Memory shortcuts open Jeremy’s existing case log. The host line directs the owner to Cases in Jeremy.

The implementation reuses `/api/cricket`, `/api/cricket/jeremy/library`, `/api/memory/access` and `/api/pubpartner/memory`. The same role checks and underlying records serve each entry point. The arrangement required no data migration. Changes are confined to the shared host-line and walking-page navigation, the host notification, the manual and the live tests.

The alternatives were a separate standalone app, a move of memory requests into the library and separate views inside the existing app. Separate views preserve the existing workflows and data ownership while making the primary destinations discoverable. Native dialogs provide Escape dismissal and return keyboard focus to the triggering control.

## Verification

Baseline on `8abcb0d`: four live library and memory-access tests passed. On the integration base `6643956`, five tests passed with Chromium 158 and the signed-in Linux server. The updated tests exercise an owner moving between Cricket, Jeremy and Memory, opening the same log twice, recording a successful case result, and a guest retaining Cricket while owner tools stay out of view. The live memory-access tests cover consent and access to the one approved memory. The browser and server run with disposable data on Linux. Windows, physical phones and screen readers were outside this check.

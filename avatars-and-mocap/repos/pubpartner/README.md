# Pre-dec Base/Horizon companion policy

Pinned source: `whatsupjosie/pre-dec`, branch `claude/integrate-strongest-parts-2026-11-24`, commit `367496c8b2fb2e69ee68526776962e7cf128a98c` (reachable from advertised tip `ec7895a3c08cde769d2d3997c8bc8fe3d042e637`).

Preserved paths:

- `pubpartner/avatar_preference.py`
- `pubpartner/companion_mode.py`
- `pubpartner/link.py`
- `../tests/test_avatar_preference.py`
- `tests/test_companion_mode.py`
- `tests/test_link.py`

The package defines Base and Horizon capability policy, an avatar fallback ladder, and a heartbeat record over the federation store. Its 25 exact source tests pass against current December. The broader current companion, docking, durability and five-round transaction batch adds 26 passes.

Current December already contains exact copies of all three runtime modules. Only `pubpartner.__init__` and tests import these policy modules; the mounted PubPartner launchers, cartridge runtime and docking paths do not construct `LinkSession`, schedule its heartbeat, use its capability result, or resolve an avatar from these preferences. `LinkSession` also explicitly leaves transport wiring to later work. Therefore the files are source, not a verified live Base/Horizon mode.

Connection: the existing `pubpartner.portable_runtime` and docking lifecycle should own the link session; the existing federation transport should carry presence; the cartridge appearance/avatar importer should supply asset references; the actual renderer/device preflight should answer whether a tier is runnable. Do not introduce another memory, cartridge or synchronization authority.

Blockers: no mounted lifecycle or heartbeat scheduler, no proven Base/Horizon presence transport, no persistence/UI for avatar preferences, no mapping from cartridge appearance to the three tiers, and no real renderer/device capability probe. The current policy also says linked Horizon memory writes and reasoning are dormant without proving the remote Base has accepted ownership of those operations.

Next step: write a mounted lifecycle test that launches one Base and one Horizon against the real existing federation transport, proves heartbeat expiry and reconnection, and proves one cartridge identity and memory authority across the transition. Then bind the cartridge's existing appearance/avatar records to the preference ladder, exercise an unavailable photoreal asset falling back to a visible still in the real PubPartner UI, and only then expose the mode as live.

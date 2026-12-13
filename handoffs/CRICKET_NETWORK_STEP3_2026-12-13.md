# Cricket network, step 3 and the user's six answers (2026-12-13)

For a cold reader. Branch: `main-assembly`. Task: "Build the Cricket network into PubCast". Written by Claude Opus 5.5. Earlier steps: `handoffs/CRICKET_NETWORK_STEP1_2026-12-13.md`, `handoffs/CRICKET_NETWORK_STEP2_2026-12-13.md`. Session record: `docs/sessions/2026-12-13_cricket_network_step1_session.md` (covers steps 1 to 3).

## What the user asked for (her words, unchanged)

The security log, 2026-12-04 (handoffs/CRICKET_PLAN_2026-12-04.md): "The user may want to, the owner and host may want to." It highlights related events, keeps reporter and subject apart, and when the culprit is unknown it goes to security, "and if not security, Jeremy Cricket".

Her answers on 2026-12-13 (15:06 UTC):

- "Africa said the same sort of thing in regards to the individual honor that they're assigned. They all have the same permissions specific to the honor that they are assigned." Then: "User" ("honor" was speech-to-text for "user").
- "Don't worry about the position table right now. The manual isn't done. Just make sure that they can look things up in the manual."
- "You can't mute the host."
- "Boot will take as long as it takes. It'll last until the host lets them go or decides it."
- "Well, nobody else can read the memories unless they have access to them, and that includes the crickets. If they want access to a specific memory, they can request it from Jeremy. And Jeremy can raise it to the person. And if the person authorizes it, then they can see it."
- The talking-to release was not answered; it still lifts at midnight.

## What now works, and where

| What | File |
|---|---|
| Every security log line keeps the connection address the request came from. Only the owner and those who may read the whole log see it. "Same connection" joins "same person" and "same time" in the related-events highlight. An empty address never matches. The address is in the chain hash only when present, so older lines still verify. | `modules/request_address.py` (`using`), `modules/governance.py` (`_audit`, `_chain`, `_ensure_chain_column`), `modules/security_log.py` (`visible`, `related`), `modules/positions_routes.py` (`/log`), `static/positions.js` |
| Help desk reports keep the address they were opened from, and the log line written later carries it. | `modules/cricket_line.py` (`address` column, `open`, `flush_log`) |
| A boot lasts until the host presses **Let back in**. A restart no longer ends it. Boots made under the old rule were closed once, on the first start of the new code (`governance_meta` key `boots_last_until_let_go`). | `modules/governance.py` (`_init_db`, `_load_active_bans`, `unban_user`, `active_bans`), labels in `modules/positions.py` and `static/world_walk.html` |
| No one can mute the host for themselves. "The host" here is whoever holds the host position, plus the owner. | `modules/speech_limits.py` (`is_host`, `personal_mute`, `hides`), `main.py` (`speech.is_host`) |
| A Cricket has its user's permissions: it acts only with the user's own sign-in, and before **Take me there** it checks the room door for that user. A shut door: "That room's door is shut to you right now. You can knock when you get there." A closed room: "That room is closed to you right now, so I won't take you in." | `modules/cricket_line.py` (`door_for`, `with_door`), `static/cricket_show_me.js` (`go`), `main.py` (`door_for=pubworld_doors.room_status`) |
| Asking to see one memory. The person asks (character, and which memory or why). Jeremy Cricket puts it in Jeremy's intake with no words from the memory or the asker. Jeremy names the memory and the person it belongs to. Only that person can allow or decline. Only the asker can then open it, and each opening is logged. Crickets read no memories. | `modules/memory_access.py`, `modules/memory_access_routes.py` (`/api/memory/access`), `modules/universal_memory_system.py` (`memory_id`, `find`), `modules/memory_routes.py` (`may_read`), `main.py`, `static/cricket_line.js` (**Memory requests** section) |
| Manual entries: "Booting and banning", "The security log", "Character memory", "Muting someone for yourself", "Show me and Take me there", "Not built yet", and the new "Asking to see one memory". Crickets find the new entry (64 entries). | `USER_MANUAL.md` |

## How it was proved

- Before: each live test below was run on the code without the change (`/home/user/dw2`, steps 1 and 2 only) and failed where it should: the boot ended at the restart, the host was muted, the memory request route did not exist.
- After, on the real host (sign-in on, temporary data folder, real accounts, restarts where it matters):
  - `tests/test_security_log_address_live.py` (2): address kept through a restart; a moderator does not see it; same connection highlighted.
  - `tests/test_boot_lasts_live.py`: still booted after a restart, turned away at the door, let back in, still let in after another restart.
  - `tests/test_host_cannot_be_muted_live.py`: refused with "You can't mute the host."
  - `tests/test_cricket_permissions_live.py`: owner "in"; uninvited guest shut out; invited guest "in"; guest refused the owner's lists; manual open to all.
  - `tests/test_memory_access_live.py`: ask, raise, allow, open; the asker sees nothing before the person allows; security log lines hold no memory words.
- Unit tests: `tests/test_security_log_address.py` (5), `tests/test_host_cannot_be_muted.py` (2), `tests/test_memory_access.py` (3).
- `tests/test_governance_admission_persistence.py` was changed because her rule changed: it now expects a boot to survive a restart and then be lifted by the host. The comment in the test quotes her words.
- The full test folder was run before any change and after; see the session record for the failure lists by name.
- Not proved: anything pressed in a browser (none can be installed here); Windows.

## Choices Claude made that the user may change

- "The host" for muting = the host position holder plus the owner. The owner counts only while signed in through the walker.
- Jeremy's part of a memory request is done by the owner for now, as with Jeremy's intake.
- The asker describes the memory in words; Jeremy picks the exact memory.

## Next

Step 4: the investigation at three reports (system error? hack? virus?) and linking a connection to an account, using the address kept here.

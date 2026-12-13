# Cricket network, step 7a: automatic system security (2026-12-13)

For a cold reader. Branch: `main-assembly`. Task: "Build the Cricket network into PubCast". Written by Claude Opus 5.5. Step 6 is `handoffs/CRICKET_NETWORK_STEP6_2026-12-13.md`. Step 7b (linked copies) has its own handoff when it is done.

## What the user asked for (her words, unchanged)

From `CRICKET_PLAN` (2026-12-04): "Well, there are two types of security. There's the automatic system security, and then there's security like a moderator or a real person who is heading security..."

Also: "that's a great question to elevate to security. And if security, and if not security, Jeremy Cricket."

The plan's item 9 reads "Automatic system security (see open decisions)", and its open decision is "How much may automatic security do on its own?" That decision is still hers. So this step builds only the part that needs no decision: it notices, writes it in the security log and tells. It acts on no one.

## What now works, and where

| What | File |
|---|---|
| The watcher. Every five seconds it reads the newest 1000 lines of the security log and looks for: a burst (one account, six or more disciplinary commands in 60 s: BAN, MUTE, FREEZE, TIMEOUT, POSSESS, MIXER_MUTE, MIXER_SOLO; muting yourself excluded); guessing at an account (five refused sign-ins for one name in 600 s, names compared without case); guessing from a connection (ten refused sign-ins from one address in 600 s). Each finding is written once as `AUTO_SECURITY_FLAG` (actor `system_security`, target the account or address, details `rule= key= count= window=`); the same rule and key inside its window are not written again. | `modules/auto_security.py` (`findings`, `words`, `AutoSecurity`) |
| Refused sign-ins are written to the security log as `SIGN_IN_FAILED` (actor `someone`, target the name tried, the connection's address from the request). Never the password. | `modules/auth_routes.py` (`ON_FAILED_SIGN_IN`, `_note_failed_sign_in`), `main.py` (startup) |
| Telling: on the host line as "Automatic security", ending "Security can read it in the security log." when someone holds `answer_security` in an open session, or "Nobody is on security duty, so it is with Jeremy." otherwise, and then it is also raised to Jeremy's intake by Jeremy Cricket (urgency important). | `main.py` (`_auto_security_tells`, `_security_on_duty`, startup and shutdown) |
| The investigation counts these lines as paperwork, not as commands that act on someone, when it traces who did something. | `modules/investigation.py` (`_PAPERWORK`) |
| The security log names both lines in words. | `static/positions.js` (`ACTIONS`) |
| Manual entry "Automatic security: what the system notices on its own". | `USER_MANUAL.md` |

## Choices I made (tell me if any is wrong)

- The thresholds (6 in a minute, 5 per account and 10 per connection in ten minutes) are mine. They are constants at the top of `modules/auto_security.py`.
- It does nothing to anyone, and locks no account, until the user decides how much it may do.
- Sign-in guessing is grouped by the name typed, without case, so "Josie" and "josie" count together.

## How it was proved

- Before: on the code without this step, `tests/test_auto_security.py` could not import the module and `tests/test_auto_security_live.py` failed (no flag was ever written; the security page had no words for it).
- After: both pass (5 tests). The live test runs the real server with sign-in required on a temporary data folder: a moderator mutes six guests and the log, the host line and Jeremy's intake each show it once; the moderator can still unmute and nothing was logged against their account but the flag; five wrong passwords give five `SIGN_IN_FAILED` lines with an address and no password, one flag and one host line message; the right password still signs in; waiting does not repeat anything.
- Not checked: the Positions page in a browser (none can be installed here), Windows, a phone, a screen reader.

## What is left

- The user's decision: how much automatic security may do on its own (for example, hold a burst account's disciplinary rights until a person looks, or slow sign-ins after guessing).
- Step 7b: linked copies. Several owners, one security person given authority in each copy, everyone warned, one press boots on every linked copy.

---

# Step 7b: linked copies (2026-12-13)

## What the user asked for (her words, unchanged)

2026-12-04: "multiple owners are hosting multiple sessions, and one person is given authority in all of them and hopping between them, managing the situation because it's all collectively for the same cause."

Also: "if one owner is hosting 3 different sessions, then they need to give that same person security authority in each session".

CRICKET_PLAN item 8: "Across linked copies: several owners, one security person, everyone warned, one press to boot."

Before this step there was no copy-to-copy link anywhere in the code; the only earlier idea was the Nov 2 proposal of a PubCast ID and key.

## What now works, and where

| What | File |
|---|---|
| Links between copies. The owner makes a one-time link code (this copy's address, a link id and a 32-byte secret). The other owner pastes it; their copy calls back, signed, and the link exists on both only if the first copy says yes. Either owner ends it; the other copy is told and both forget the secret. Every call between copies is signed (HMAC-SHA256 over method, path, time, nonce and body), refused if more than five minutes old or early, and never accepted twice. At most 20 links. Kept in `DATA_DIR/linked_copies.db` (runtime data; the secrets are in it, so never public). | `modules/linked_copies.py` |
| Routes under `/api/linked-copies`: list (owner sees all; someone who may boot sees only the names of linked copies), offer, join, end (owner only), boot (owner, a moderator account, or a position with `boot`), and the signed `/remote/hello`, `/remote/end`, `/remote/boot` for the other copy. | `modules/linked_copies_routes.py` |
| The press. The boot happens here first under this copy's own rules (owner and staff protected, both system warnings received first for anyone acting through a position), then each linked copy is asked. A linked copy boots only if the presser holds a position with `boot` there under the same account name, given by that copy's owner; an owner's or moderator account's name never carries power across a link; the copy's owner, moderators and other position holders can't be booted from outside. Each copy says it on its own host line; each copy's host lets them back in there. | `main.py` (`_may_boot_here`, `_boot_here`, `_boot_from_link`, `_linked_send`, `_tell_host_line`, startup wiring) |
| The Positions page's **Linked copies** section: make a code, use a code, end a link, and **Boot here and on every linked copy** with what each copy did. The security log names every new line in words. | `static/positions.html`, `static/positions.js` |
| The investigation counts the link lines as paperwork. | `modules/investigation.py` (`_PAPERWORK`) |
| Manual entry "Linked copies: one security person, one press to boot on every copy". | `USER_MANUAL.md` |

Security log lines: `LINK_OFFERED`, `LINK_MADE`, `LINK_ENDED`, `LINK_CALL_REFUSED`, `LINKED_BOOT` (on the copy pressed: `copies= booted=`), `LINKED_BOOT_REFUSED` (on the copy that said no, with why), and the ordinary `BAN` line on every copy that booted, with the presser as actor and the reason ending "(from linked copy NAME)".

## Choices I made (tell me if any is wrong)

- "Everyone warned": I read it as every copy's hosts being told on their own host line, and the person getting both system warnings on the copy where the press is made, as for any boot. The other copies don't ask for their own warnings first, because the person may not be on those copies yet.
- The same person is recognised across copies by account name. A boot only lands where that copy's owner gave that name a position that can boot, so a stranger with the same name on another copy gets nothing.
- Only a boot crosses a link. Not mutes, bans for a day or for good, or the waiting room.
- A link code carries its own address. Linking copies on different networks needs an address each can reach.

## How it was proved

- Before: on the code without this step, `tests/test_linked_copies_live.py` failed (404 on `/api/linked-copies`; the page had no Linked copies section); `tests/test_linked_copies.py` couldn't import the module.
- After: both pass (4 tests). The unit test checks the code, the address rules, a signed call getting through once, and a repeat, an old call, a changed body and a wrong nonce being refused, and ending. The live test runs two real servers side by side; its steps are in the manual entry's Checked line.
- Run again alongside steps 1 to 7a: automatic security, boots lasting, governance admission, investigation, Jeremy's queue, positions, security log address, Cricket line, host route authority, route authorization parity, security authority, websocket cookie sign-in, Cadets: 159 passed, 7 skipped.
- Not checked: two different computers or the internet, a browser, Windows, a phone, a screen reader.

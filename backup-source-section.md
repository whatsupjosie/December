## Full merged source snapshot

Pinned ref: `30f89c473ee594e6a2f4806d5bd8535c32e59935`. Each section contains the exact retrieved text. Check recovered file bytes against the listed Git blob SHA with `git hash-object <path>`. Preserve the indicated final newline.

| File | Git blob SHA | Characters |
|---|---|---:|
| `.github/workflows/camera-cadet-integration-gate.yml` | `7bc8f335694dbd4348c881b8189ca0617b42a7e5` | 1146 |
| `USER_MANUAL.md` | `ac28a40fce55588c20284d478b5a6e172d0922f7` | 38274 |
| `handoffs/CAMERA_CADET_INTEGRATION_2026-12-04.md` | `6704af7c21f0f90ea21256d60fd0d5e321fed7d7` | 2597 |
| `main.py` | `c7ae1bda422d5f1a1ea6ee398dc0ab8097d88f77` | 250947 |
| `modules/autonomous_camera_operator.py` | `9dcbc13fee429cfa883de2fee5db1640b467d474` | 7100 |
| `modules/camera_cadet_runtime.py` | `5404473fdff26c5574bf2ebea7c133c747c8e65f` | 8359 |
| `modules/camera_engine.py` | `07d19dd4cf2e3da742a9e33c61e8a8fa67cbf440` | 57654 |
| `modules/cameras.py` | `36c7d04bad0cc5ef3ff33943f48348dc4be25777` | 15013 |
| `modules/drone_planning.py` | `6961c69db26d31783af31b04d2d004ca1aaff20a` | 11880 |
| `tests/test_autonomous_camera_operator_hardening.py` | `cdfa2ae9c1e1025b1032adae2fac49143ddb0575` | 13127 |
| `tests/test_camera_cadet_canonical_manager.py` | `fa209c84697c0b1d6c6c65a9d9386a481926b97f` | 3879 |
| `tests/test_camera_cadet_runtime.py` | `589db349f26e9ce76026f6c711df22bed00a7929` | 3503 |
| `tests/test_drone_planning.py` | `d9da414e20aaf4e28f774a801b3c2094aec3d711` | 4431 |

### `.github/workflows/camera-cadet-integration-gate.yml`

Blob: `7bc8f335694dbd4348c881b8189ca0617b42a7e5` · terminal newline: yes

```yaml
name: Camera Cadet integration gate
on:
  push:
    branches: [camera-cadet-integration-2026-12-04, main-assembly]
permissions:
  contents: read
jobs:
  parallel-camera:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      - name: Compile application and camera sources
        run: python -m compileall -q main.py modules runtime tests/test_camera_cadet_runtime.py tests/test_camera_cadet_canonical_manager.py tests/test_autonomous_camera_operator_hardening.py tests/test_drone_planning.py
      - name: Install focused runtime dependencies
        run: python -m pip install fastapi pydantic PyJWT
      - name: Recovered engine, geometry and canonical authority
        run: |
          python -m unittest discover -s tests -p 'test_autonomous_camera_operator_hardening.py' -v
          python -m unittest discover -s tests -p 'test_drone_planning.py' -v
          python -m unittest discover -s tests -p 'test_camera_cadet_canonical_manager.py' -v
          python -m unittest discover -s tests -p 'test_camera_cadet_runtime.py' -v
```

### `USER_MANUAL.md`

Blob: `ac28a40fce55588c20284d478b5a6e172d0922f7` · terminal newline: yes

```markdown
## Your Cricket (your private line)

**How to reach it**

Sign in, then press **Cricket**. It is in the top bar of the walking studio (address ending /walk) and floats near the bottom right on the host line (/host-line).

**How to use it**

- The top of the panel says who is in charge right now, or that you are the owner, and any position you hold.
- **Close** or the Escape key shuts it. Typing in it does not move your avatar.
- The button shows news: answers for you, people waiting for you, boots, and people at the door.
- Your Cricket carries messages between you and people. It does not use AI and does not run equipment.

**If something goes wrong**

- **No Cricket button:** check that you are signed in and on /walk or /host-line, then reload. Check that PubCast is still running.
- **“Your Cricket can’t reach the studio”:** PubCast stopped or the connection dropped. Start it again or reload.

**Checked:** Pressed in a simulated browser by automated tests (Linux). Not tried on Windows, a real phone or a screen reader.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## Sending a private request

**How to reach it**

Open your Cricket. Choose one of the six buttons, type, and press **Send privately**.

**How to use it**

- **Help me** goes to the owner and anyone allowed to answer help requests.
- **Ask for Jeremy:** Jeremy cannot receive messages yet. It goes to whoever answers for the host, and to the owner.
- **Ask for the host** goes to the director of a shoot or the host of a gathering, and to the owner. With neither, to the owner.
- **Ask the owner** is read by the owner only. Use it to disagree with a decision.
- **Password help** goes to the owner and anyone the owner chose for passwords. Never type a password into it; the words are kept.
- **Flag security** goes to the owner and to security.
- The line under the button says where it went.
- If your message names someone who helps run things (the owner, a moderator or someone with a position), only the owner reads it, even if you name other people too. If it names one other person, that person cannot read it. Names are matched by account name, shown name or first name, not by nicknames.
- The owner can read every request, including one about the owner.

**If something goes wrong**

- **“Say what is going on first.”:** the box is empty.
- **“Your Cricket starts once you’re inside.”:** you are still at the door. Use Knock or Ask to speak with the host.
- **“You can’t send from here.”:** you have been booted or banned.
- **“One moment, then send that again.”:** wait three seconds or more between new requests. Security flags do not have this wait.
- **“You already have several open.”:** the limit is ten open requests. Security flags are counted apart: twenty open, or twenty new in ten minutes. Close one, or add to one.
- **“Not sent: …”:** your words stay in the box. Press Send privately again; it is not sent twice.
- The box stops at 1,000 characters. Send the rest as a second message.
- **It says it went to the owner although there is a director:** the director has not had PubCast open in about ninety seconds, or the session covers other rooms.

**Checked:** Flag security was sent by pressing the buttons in a simulated browser. Help me, Ask for the host, Ask the owner and Password help were tested without pressing buttons. Ask for Jeremy has no test of its own. Not tried on Windows, a real phone or a screen reader.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## Your conversations: reading answers

**How to reach it**

Open your Cricket and look under **Your conversations**.

**How to use it**

- Each shows Waiting, Answered or Closed.
- To add something, type under it and press **Send**.
- Press **Close** when you are done. Nothing is deleted. Requests are still there after PubCast restarts.

**If something goes wrong**

- **No answer showing:** the Cricket checks every few seconds while open and about every fifteen seconds while closed. Open it or reload.
- **“That one is closed. Send a new one.”:** start a new request.
- **“This conversation is full.”:** close it and start a new one.

**Checked:** Pressed in a simulated browser by automated tests (Linux). Not tried on Windows, a real phone or a screen reader. Closing a conversation from this list was not pressed in a test.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## The desk: answering people

**How to reach it**

If you may answer requests, your Cricket has a **Desk** above your own conversations.

**How to use it**

- The desk is in the order to take things: mission-critical first. A simple request that has waited twenty seconds takes turns with important ones, going first. Newer simple requests follow.
- Type under a request and press **Answer**. Only that person sees it. **Close it** finishes it.
- Change how urgent it is with the list: Mission-critical, Important, Simple request. PubCast makes a first guess: words about a crash are mission-critical and security flags are important.
- **Who or what it concerns** and **Record** correct who it is about. PubCast fills it in when exactly one person is named.
- When several people seem to report the same problem, tick the box to send all of them the same answer, each privately. The match is a guess, so read them first.

- A conversation marked **Talking-to** has no **Close it**. It ends with the decision under **Talking-tos**.

**If something goes wrong**

- **No Desk:** you have no position that answers requests, or the session was closed.
- **A request is missing:** it is about you or about someone who helps run things, your session covers other rooms, or your position does not include that kind.
- **“More than one person goes by that.”:** type the account name.
- **“Write something first.”:** the answer box is empty.

**Checked:** Answering was pressed in a simulated browser. The urgency list, Record, Close it and the group tick box were tested without pressing them.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: talking-to conversations appear here. Code: branch claude/cricket-network-2026-12-04, commit bcaae483. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## The help notice on the host line

**How to reach it**

Open the host line (/host-line).

**How to use it**

- When someone sends a new **Help me** request that names nobody, Jeremy Cricket posts a short line saying whose Cricket asked. The words of the request are not shown there.
- Open your Cricket to read and answer it.

**If something goes wrong**

- **No line appeared:** requests that name a person, and every other kind of request, post nothing there on purpose. Check your Desk.

**Checked:** Tested by automated tests that call the program directly; the button itself was not pressed in a test.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## The Positions and security log page

**How to reach it**

Open your Cricket and press **Positions and security log**, or go to the address ending /positions. **Back to the studio** returns you.

**How to use it**

- The owner sees sessions, saved assignments, what each position can do, and the security log.
- Anyone else sees only the log section.
- The link appears in the Cricket for the owner and for people allowed to read the log.

**If something goes wrong**

- **No link:** you are not the owner and your position does not include reading the log.
- **The page shows an error line:** sign in on the walking page, then reload this page.
- **“Not done: …”:** the rest of the line says why.

**Checked:** Pressed in a simulated browser by automated tests (Linux). Not tried on Windows, a real phone or a screen reader.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## Sessions: opening and closing

**How to reach it**

On /positions, under **Sessions** (owner only).

**How to use it**

- Under **Open a session**, give a name, choose Shoot, Gathering or Other event, tick rooms if it covers only some (none ticked means everywhere), and press **Open session**.
- A shoot has a director. A gathering or other event has a host.
- **Close session** ends the positions given for it.
- Limiting a session to rooms limits which requests its people see. It does not limit boot, ban or mute, which apply to the whole copy of PubCast.

**If something goes wrong**

- **“A session with that name is already open.”:** use another name or close the old one.
- **“Close a session before opening another.”:** twenty sessions can be open at once.

**Checked:** Opening was pressed in a simulated browser. Close session and room limits were tested without pressing buttons.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## Giving and taking back positions

**How to reach it**

On /positions, inside the card for an open session (owner only).

**How to use it**

- Choose the person and the position, then press **Give position**.
- **Also give them…** adds single abilities to that position, for that session. This is how the owner lets someone ban for good. The person’s line then reads **also:** and what was added.
- A position covers one session. For three sessions, give it three times or save it.
- **Take back** stops it at once.
- The owner keeps every ability, whatever is handed out.

**If something goes wrong**

- **The person is not listed:** they need an account here, or to have visited once. Reload after they have.
- **“They already hold that position in this session.”:** nothing to do.
- **No Take back button:** the line says *saved*. Remove it under Saved assignments.

**Checked:** Give position was pressed in a simulated browser. Take back and Also give them were tested without pressing them.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: the lists now show what extra was given. Code: branch claude/cricket-network-2026-12-04, commit 722c6d1b. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## Saved assignments

**How to reach it**

On /positions, under **Saved assignments** (owner only).

**How to use it**

- Choose the person and position, tick the sessions it covers or **All my sessions**, and press **Save**. You can also type a session name you have not opened yet.
- It is then given by itself in those sessions. A saved director applies only to shoots; a saved host only to gatherings and other events.
- **Also give them…** adds single abilities, such as banning for good, wherever this saved assignment applies. The ticks clear after each save, so they are not carried to the next person.
- Saving the same person and position again replaces the earlier choice, including what was added.
- **Remove** stops it at once.

**If something goes wrong**

- **“Tick the sessions this covers, or choose all of your sessions.”:** nothing was ticked or typed.
- **It is not being given:** the session name must match, and the kind of session must suit the position.
- **The single ticks are greyed out:** All my sessions is on, and already includes them.

**Checked:** Save, All my sessions and Also give them were pressed in a simulated browser. Remove was tested without pressing it.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: added Also give them to saved assignments. Code: branch claude/cricket-network-2026-12-04, commit 722c6d1b. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## What each position can do

**How to reach it**

On /positions, under **What each position can do** (owner only). This list is a first draft for the owner to correct.

**How to use it**

- **Director:** boot, let back in, mute, open a production, answer help requests, answer requests for whoever is in charge.
- **Host:** the same as the director, except opening a production.
- **Security manager:** boot, let back in, mute, answer security flags, read the log.
- **Moderator:** boot, mute, answer help requests.
- An account already set up as a moderator counts as a moderator here and keeps the older moderator controls on the host panel.
- **All four** can also send someone to the waiting room and bring them back, and ban for a day once the warnings allow it.
- **Holding a talking-to** is for the owner, a host or a director, and anyone one of them appoints. A moderator or security manager can send someone, but holds the talk only if appointed.
- **Ban someone for good** belongs to no position. Only the owner has it, until the owner gives it to someone with **Also give them…**. A moderator or admin account does not get it automatically.
- Password requests belong to no position. The owner can add them with **Also give them…**.

**If something goes wrong**

- **Someone cannot do something:** check their position above, that the session is still open, or add the single ability.

**Checked:** Tested by automated tests that call the program directly; the button itself was not pressed in a test.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: banning for good was taken out of every preset. Code: branch claude/cricket-network-2026-12-04, commit 722c6d1b. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: added the waiting room and the day ban to all four positions. Code: branch claude/cricket-network-2026-12-04, commit f107245d. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: added who holds a talking-to. Code: branch claude/cricket-network-2026-12-04, commit bcaae483. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## Opening a production with a position

**How to reach it**

Someone holding a director position (or given **Open a production slate**) sees an **Open production slate** button on PubCast pages.

**How to use it**

- Pressing it opens a new production straight away, if none is running, and makes you its director.
- If one is already running, the button reads **Production slate** and shows it.

**If something goes wrong**

- **No button:** the position was not given or was taken back.
- **“Director privileges required to open a production”:** your position does not include it.
- **“The current director must end the active production first”:** wait for them to end it.

**Checked:** Tested by automated tests that call the program directly; the button itself was not pressed in a test.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## Muting someone’s chat

**How to reach it**

Open your Cricket, then **People here**. You see it if you may mute, boot or ban.

**How to use it**

- Turn on the **Chat muted** switch. Their studio chat messages are refused until you turn it off.
- A muted person can still use their private Cricket.

**If something goes wrong**

- **The muted person sees “You are muted in chat, so this was not sent.”:** that is expected.
- **The person is not listed:** only people with the walking studio open are shown.
- **They can chat again after a restart:** mutes are not kept when PubCast restarts. Mute again.
- **Someone else unmuted them:** any position that allows muting can also unmute, even a mute the owner set. This is not yet protected the way boots are.

**Checked:** The switch was pressed in a simulated browser, and a separate test confirmed muted chat is refused.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## Booting and banning

**How to reach it**

Open your Cricket, then **People here**.

**How to use it**

- Type a reason if you like. It is kept in the security log, and the person removed sees it. The rest of the room is not told it.
- **Boot** puts them out until PubCast restarts. **Ban** puts them out for good, until someone lets them back in.
- **Only the owner can ban for good**, unless the owner has given that to someone. Everyone else is not shown **Ban**. The host panel’s **Ban for good** button follows the same rule.
- Each needs a second press within four seconds.
- Both remove the person from this whole copy of PubCast, not from one session.
- On the walking studio the person sees “Removed from the server.”

**If something goes wrong**

- **No Boot or Ban button:** your position does not include it. No position includes Ban; ask the owner.
- **“Only the owner can ban someone for good, unless the owner has given you that.”:** you tried a ban with no end, or longer than 24 hours.
- **A ban for a day:** see **Banning for a day** below. Boot needs no warnings, and can last longer than a day if PubCast stays running.
- **Where the host panel is:** the owner and moderator accounts also have the host panel on the walking page.
- **“Only the owner can do that to this person.”:** they are the owner, or you act through a position and they are a moderator or hold a position.
- **“mod role or a position that allows this is required”:** your position was taken back or never included it.

**Checked:** Boot was pressed in a simulated browser. Ban was tested without pressing its button. Who is refused a lasting ban was tested by automated tests. The host panel’s Ban for good was checked as shown or hidden in a simulated browser, not pressed.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: banning for good is the owner’s unless the owner gives it to someone. Code: branch claude/cricket-network-2026-12-04, commit 722c6d1b. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: pointed to the new day ban. Code: branch claude/cricket-network-2026-12-04, commit f107245d. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## Boot notices and undoing a boot

**How to reach it**

Open your Cricket. Notices are at the top. The owner, directors, hosts and security managers receive them.

**How to use it**

- Each says who was put out, by whom, why and when. Sending someone to the waiting room makes a notice too, with **Undo: bring them back**.
- **Undo: let them back in** reverses it, if you are allowed to let people back in.
- **Got it** clears the notice. It does not let them back in.

- A notice that someone was put in the waiting room for a talking-to has no Undo. It ends with the decision under **Talking-tos**.
- Someone let go from a talking-to shows as let go for the rest of the day.

**If something goes wrong**

- **No Undo button:** your position cannot let people back in. Ask the owner.
- **“The owner made that decision. Only the owner can undo it.”:** ask the owner.

**Checked:** Pressed in a simulated browser by automated tests (Linux). Not tried on Windows, a real phone or a screen reader.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: notices now include the waiting room. Code: branch claude/cricket-network-2026-12-04, commit f107245d. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: talking-to notices have no Undo. Code: branch claude/cricket-network-2026-12-04, commit bcaae483. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## Letting someone back in later

**How to reach it**

Open your Cricket, then **Out right now**. You see it if you may let people back in.

**How to use it**

- Press **Let back in**. The person then reloads their page.

**If something goes wrong**

- **They still see the removed screen:** they need to reload.
- **“The owner’s decision. Only the owner can undo it.”:** ask the owner.
- **They are not listed:** a boot ends by itself when PubCast restarts.

**Checked:** Pressed in a simulated browser by automated tests (Linux). Not tried on Windows, a real phone or a screen reader.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## Letting people in from the waiting room

**How to reach it**

This is the line to get in. Sending someone already inside to the waiting room is a different thing: see **The waiting room for someone already inside**.

People ask to come in on the waiting room page (address ending /airlock). The owner and moderator accounts open their Cricket, then **Waiting to be let in**.

**How to use it**

- Press **Let in** or **Turn away**. The Cricket button reads “at the door” while someone waits.

**If something goes wrong**

- **No such section:** your account is not the owner or a moderator, or nobody is waiting. Positions do not include this.
- **Someone knocking on a studio door is not listed:** knocks are separate and keep their own answer buttons.

**Checked:** Let in was pressed in a simulated browser, with the request made directly rather than through the waiting room page. Turn away was not pressed.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: told apart from the new waiting-room controls. Code: branch claude/cricket-network-2026-12-04, commit f107245d. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## Who is protected

**How to reach it**

This applies everywhere; there is no button.

**How to use it**

- Only the owner can act against the owner.
- Someone acting only through a position cannot boot, ban or mute a moderator or another position holder.
- Only the owner can undo the owner’s own boot or ban. When the owner undoes someone else’s, the log records it.
- The same two rules cover the waiting room: staff cannot send the owner, and cannot undo or replace the owner’s own send.
- Someone who has been booted cannot use a position they hold.

**If something goes wrong**

- **A refusal mentions the owner:** use **Ask the owner** in your Cricket.

**Checked:** Tested by automated tests that call the program directly; the button itself was not pressed in a test.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: added the waiting room. Code: branch claude/cricket-network-2026-12-04, commit f107245d. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## The security log

**How to reach it**

On /positions, under **Security log**, press **Show the log**.

**How to use it**

- It records requests and questions sent through a Cricket, boots, bans, mutes, positions and sessions, with who did it and, separately, who or what it concerns. The words of a request are not copied into it.
- **Related** on an entry shows what belongs with it: linked, the same person, within fifteen minutes, or the same type. **Show all** goes back.
- The owner sees everything. Someone allowed to read it sees everything except reports about themselves. Others see only their own entries.
- Looking at the log is itself recorded.

**If something goes wrong**

- **“The log is not available: …”:** sign in and reload.
- **“WARNING: the log was altered at entry …”:** something changed the log outside PubCast. Stop PubCast, keep a copy of its data folder unchanged, and find out who could reach that computer.
- Opening a log made by an older copy of PubCast has not been tested.

**Checked:** Show the log and Related were pressed in a simulated browser.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## Not built yet

**How to reach it**

These have no button because they do not exist yet.

**How to use it**

- Crickets answering “how do I” questions from this manual.
- Delivering a message to Jeremy.
- Resetting a forgotten password.
- Including studio door knocks, the line to get in, freezing or taking control in a position.
- Muting someone only for yourself, a room-wide mute, and a ban from chat.
- Silencing chat or microphones for someone in the waiting room.
- Talking by voice, or walking into the waiting room, during a talking-to. It is typed only.
- A timed ban of another length, such as six hours, as a button.
- Warning or booting across several separate copies of PubCast at once.
- Automatic security that acts by itself.

**If something goes wrong**

- If you need one of these, **Ask the owner** in your Cricket.

**Checked:** Not applicable.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: the waiting room is now part of positions; listed what is still missing. Code: branch claude/cricket-network-2026-12-04, commit f107245d. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: listed what the talking-to does not do yet. Code: branch claude/cricket-network-2026-12-04, commit bcaae483. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## The waiting room for someone already inside

**How to reach it**

Open your Cricket, then **People here**. The owner and moderator accounts also have it on the host panel of the walking page, under **Control**.

**How to use it**

- Choose **Why**:
  - **Time-out:** for a set time (**How long**). Type the **Warning** they will see.
  - **Talking-to:** no timer. They wait until someone has talked with them. See **Holding a talking-to**.
  - **Tune-up:** for an avatar problem. No timer. They sort it out and bring themselves back. See **Tune-up**.
- Press **Send to waiting room**.
- A time-out with a typed warning counts as a warning. A time-out with nothing typed does not, and neither does a tune-up. A talking-to counts only if it ends in a last warning.
- For a warned time-out of five minutes or more, their screen adds: “This is a warning. If it happens again today, after this cool-down, you can be banned for a day.”
- **Bring back** (press twice in the Cricket) or **End waiting room** on the host panel ends a time-out or a tune-up early. Neither ends a talking-to.
- Directors, hosts, security managers, moderators and the owner can send. The owner and whoever is in charge are told.

**If something goes wrong**

- **The person is not under People here:** they are not on the walking page, and cannot be sent from the Cricket.
- **“Only the owner can do that to this person.” or “The owner made that decision.”:** ask the owner.
- **“You can’t use the waiting room from here.”:** your position was taken back.
- **“They are waiting for a talking-to. Let them in or let them go first.”:** that talk has to be decided before anything else.
- **They can still be heard:** the waiting room does not silence chat or microphones yet. Use **Chat muted** for chat.
- **PubCast was restarted:** time-outs and tune-ups end, and a time-out cut short that way does not count as sat out. A talking-to is still waiting.

**Checked:** Send and Bring back in the Cricket were pressed in a simulated browser, and the host panel’s Send to waiting room by older automated tests (Linux). Not tried on Windows or a real phone.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit f107245d. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: tune-up and talking-to now work differently from a time-out. Code: branch claude/cricket-network-2026-12-04, commit bcaae483. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## If you are sent to the waiting room

**How to reach it**

It appears by itself on the walking page, covering the studio.

**How to use it**

- **Time-out:** read what it says. It shows how long is left. You return when the time is up, or sooner if someone brings you back.
- **Talking-to:** there is no timer. Press **Write back (your Cricket)**; your talking-to is under **Your conversations**. Someone will talk with you, then let you in or let you go. Let go means you are banned for the rest of the day, not permanently.
- **Let in with a last warning:** you see “This is your last warning. If this continues, you're going to be permanently banned.” Press **I understand**. It stays in your conversations.
- **Tune-up:** see **Tune-up: sorting out your avatar**.

**If something goes wrong**

- **No Write back button:** your Cricket did not load. Reload the page; the waiting room comes back.
- **Nobody answers:** a talking-to stays until someone decides it. You can also use **Ask the owner** in your Cricket.

**Checked:** Write back was pressed in a simulated browser and a message sent from it reached the host. Reloading during a stay was tested by older automated tests.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit f107245d. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: added the talking-to and the last warning. Code: branch claude/cricket-network-2026-12-04, commit bcaae483. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## Banning for a day

**How to reach it**

Open your Cricket, then **People here**, then the person. The owner and moderator accounts also have **Ban for a day** on the host panel.

**How to use it**

- It opens only after all three, on the same day: a warning, a cool-down in the waiting room that they sat out (five minutes or more, not cut short), and then another warning.
- The line under the person says where they stand, such as **Warnings today: 1. Cool-down sat out.**
- Press **Ban for a day**, then press again. It ends by itself after 24 hours.
- The owner, and anyone given **Ban someone for good**, need no warnings first.
- “The same day” means the calendar day on the computer running PubCast.

**If something goes wrong**

- **The button is greyed out, or “Not yet. A day ban needs a warning…”:** one of the three is missing.
- **A warning did not count:** nothing was typed, it was a tune-up, their walking page never received it, or it was a talking-to that did not end in a last warning.
- **Let them back sooner:** use **Let back in** under **Out right now**, if your position allows it, or ask the owner.

**Checked:** The Cricket button was pressed in a simulated browser, and the rule tested by automated tests. The five-minute cool-down was simulated, not waited out. The host panel’s Ban for a day was not pressed.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit f107245d. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: a talking-to counts only when it ends in a last warning. Code: branch claude/cricket-network-2026-12-04, commit bcaae483. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## Tune-up: sorting out your avatar

**How to reach it**

Someone on staff sends you, for example when something on your avatar is causing a technical problem. A **Tune-up** box appears at the top of the walking page.

**How to use it**

- The picture stays, with the avatar controls beside it: **Walk as**, **Your dog**, **3D avatar** and your saved avatars.
- You can walk around in that picture to try your avatar. Doors and the room list are off.
- Nobody can see you, and you don't see them.
- Press **I'm sorted: take me back** when you are ready. There is no timer.
- **Write to staff (your Cricket)** opens your Cricket.
- A tune-up is never a warning.

**If something goes wrong**

- **“Not reached. Try again.”:** check your connection and press again.
- **The box is gone after PubCast restarted:** the tune-up ended with it.
- **Import a new avatar** opens in a new tab.

**Checked:** Sending, loading the test mannequin, walking, the blocked door, not being seen, reloading and coming back were done in a simulated browser by automated tests (Linux). The import page was not opened during a tune-up. Not tried on Windows or a real phone.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit bcaae483. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## Holding a talking-to

**How to reach it**

Open your Cricket. **Talking-tos** is near the top, for the owner, a host or a director, and anyone one of them appoints.

**How to use it**

- Talk with them in the **Desk**, under the conversation marked **Talking-to**. Either side can write first.
- To hand it to someone else, choose them and press **Appoint them to talk**. The list shows who is on the walking page now.
- Then choose, pressing twice:
  - **Let in: it was a glitch.** Nothing counts against them.
  - **Let in: last warning.** They see “This is your last warning. If this continues, you're going to be permanently banned.” It counts as a warning for today.
  - **Let go for the day.** They are banned until midnight on the computer running PubCast, not permanently.
- Afterwards their card shows **Had a last warning on** and the date. Banning someone for good is still the owner’s decision, unless the owner has given it to you. PubCast never does it by itself.
- If the owner sent them, only the owner, or someone the owner appoints, can hold the talk.

**If something goes wrong**

- **No Talking-tos:** you are not the owner, a host or a director, and have not been appointed.
- **“They can't act on that person. The owner can.”:** the person you appointed may not act on them, for example when they are staff.
- **Let go late at night:** the ban ends at midnight, so it can be very short.
- **It is still there after a restart:** that is intended.

**Checked:** Writing, appointing and **Let in: last warning** were pressed in a simulated browser. The other two choices, the owner-sent case and the restart were tested by automated tests, without pressing their buttons. Crossing midnight was not tested. Not tried on Windows or a real phone.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit bcaae483. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*
```

### `handoffs/CAMERA_CADET_INTEGRATION_2026-12-04.md`

Blob: `6704af7c21f0f90ea21256d60fd0d5e321fed7d7` · terminal newline: yes

```markdown
# Camera Cadet integration — 2026-12-04

User requirement: Camera Engine v2 is a parallel supplemental operator, not a replacement for CameraManager, existing AutonomousDirector, Program/Preview, capture or recording. Human and automated operators may coexist.

Source: camera-operator-hardening-2026-12-03. Recovered camera engine, adapter, virtual drone planner and original tests selectively ported into a branch based on main-assembly 43c348f5955c9af31c534305b0dc7921ee73216a. No second CameraEngine is instantiated by Reach. The runtime has explicit startup/shutdown including lifespan re-entry, uses existing CameraManager pose writes, and revokes assignment on manual commands even when the value is unchanged. Existing switcher and recording paths remain authoritative. Native Rust yaw/pitch are converted at the operator boundary based on native_frame.rs source; rendered framing remains unverified.

## Mounted first gate
- Disabled by default; set PUBCAST_ENABLE_CAMERA_CADET_REHEARSAL=1 only for explicit virtual rehearsal after build verification. Existing Rust renderer must be connected separately.
- Owner-only GET /api/camera-cadet/status, POST /api/camera-cadet/assign/{source_id} (scene_id, mark_id, optional framing, pan_style, visible_zoom), POST /api/camera-cadet/release/{source_id}.
- Assign an existing public native Rust camera and an authored blocking mark in the loaded metre-calibrated stage. No automated Program cuts, capture start or stop, participant tracking, or aerial/ground movement. Camera assignment does not grant recording consent. No inferred exposure; the runtime treats all output as potentially visible. Scene replacement, private source, manual pose command or disconnected renderer releases ownership. Bounded tick rate with existing bridge backlog check.
- Ground/aerial geometry planner is ported but not wired to movement. Real performer observation, calibrated scene/render mapping, permissions, shared spatial policy, projected composition, operator UI, footage and Windows/offline acceptance remain required.

## Verification state
Branch gate attempts 47490434208 and 47490887736 report failure with no executable steps shown; first job log retrieval returned BlobNotFound. Local GitHub checkout fails DNS. These are not passing tests or evidence of a specific code failure. New canonical and runtime tests and a compileall workflow are committed. Do not label the whole system fully installed or enable production use before actual compile, focused tests, rendered frames and 30-minute manual/parallel acceptance. No Rust binary was changed.
```

### `main.py`

Blob: `c7ae1bda422d5f1a1ea6ee398dc0ab8097d88f77` · terminal newline: yes

```python
"""
main.py — PubCast AI v5.5 — Production Entry Point
==============================================================================
Boots all systems in dependency order, wires every integration hook,
and starts the FastAPI server.

Boot Sequence (12 steps + sub-steps):
  1.   Hub (message router + history)
  2.   RoomManager
  2b.  PerformanceManager (profile policy — optional)
  2c.  ChoreographyController (animation tick — optional)
  2d.  LightingEngine (preset management — optional)
  3.   InferenceManager (Ollama Studio + GGUF Architect dual-mind)
  4.   CricketKeeper (per-character SQLite memory — optional)
  5.   BotManager (AI co-hosts: Pete, Sir Purfluous, Jeremy Cricket)
  6.   Cameras + RecordingService
  7.   GovernanceEngine (bans, mute, consent, waiting room)
  8.   BYOK Manager (user-supplied API keys — optional)
  9.   ThinkingContext (Jeremy conductor — optional)
  10.  EtherealAvatarManager (57-joint neon avatars — optional)
  11.  EVO Protocol (Switchblade + VDI + E-Pete Sacred Chain — optional)
  12.  Vault (OS-level file protection — optional)
  12b. Doctor (environment verifier — optional)

Run:
  python main.py
  uvicorn main:app --host 0.0.0.0 --port 8000

Rear View Foresight LLC — Feic Mo Chro— — 2026
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Request, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware

# — Core modules (always present) —
from modules.appconfig import settings
from modules.hub import Hub
from modules.bots import BotManager
from modules.rooms import RoomManager
from modules.inference import InferenceManager
from modules.models import BotConfig, BotProvider, ProductionState
from modules.cameras import CameraManager, create_default_cameras
from modules.recording import RecordingService, create_recording_service
from modules.blackbox_runtime import BlackBoxRuntimeWitness, create_blackbox_witness
from modules.blackbox_routes import create_blackbox_router
from modules.production_routes import create_production_router
from modules.studio_slate import SlateOverlayMiddleware, create_slate_router
from modules.program_audio import ProgramAudioState, apply_audio_event
from modules.studio25d_media_routes import create_studio25d_media_router
from modules.governance import GovernanceEngine
from modules.governance_routes import create_governance_router
from modules.host_control import create_host_control_router
from modules.production_notes import create_production_notes_router
from modules.pubworld_private import PubWorldPrivate
from modules.avatar_studio_bridge import AvatarStudioBridge, create_avatar_studio_router
from modules.pubworld_hotspots import create_hotspot_router
from modules.avatar import load_avatar, save_avatar, list_presets as list_avatar_presets
from modules.character_cast import list_cast_characters, get_cast_character
from modules.feature_flags import alex_little_one_enabled
from modules.persistence import read_json, write_json, sanitize_filename, storage_key, unique_child_path

# — NEW: v5.5 Integration modules —
from modules import timeline_routes
from modules import structured_log_routes
from modules import recording_pipeline_routes
from modules import audio_devices as audio_devices_module
from modules import mic_routes as mic_routes_module
from modules import governance_waiting_room
try:
    from modules import bubble_routes as bubble_routes_module
    from modules.bubble_jeremy_adapter import BubbleJeremyAdapter
    _HAS_BUBBLE_STACK = True
except ImportError:
    bubble_routes_module = None
    BubbleJeremyAdapter = None
    _HAS_BUBBLE_STACK = False
from modules import hotspot_system
from modules.structured_log import init_production_log, emit, get_production_log
from modules.recording_pipeline import ServerRecordingSession
from modules.save_metadata import attach_save_metadata
from modules import dressing_room_security as dr_security
from modules import session_runtime
from modules import credits_export
from modules import memory_engine
from modules import memory_routes, character_routes, story_routes, pete_enhanced_routes, personal_ai_memory_api
from modules import character_profiles, pubcast_story_bible
from modules.alex_core import AlexCore
from modules.alex_jeremy_bridge import AlexJeremyBridge
from modules.pub_manager_authority import PubManagerAuthorityStore, create_pub_manager_authority_router, create_pub_manager_control_router
from modules.session_resurrector import SessionResurrector
from modules.memory_ingestor import MemoryIngestor
from modules.universal_memory_system import UniversalMemorySystem
from modules.system_memory import SystemMemory
from modules import alex_routes, auth_routes, userdb, auth as auth_module
from modules.route_security import auth_enforced, current_identity, bound_actor, require_role
from modules.timeline_routes import register_timeline_handler
from modules.timeline import EventType

# — Optional modules — every import guarded; server boots regardless —
_HAS_CRICKET          = False
_HAS_THINKING_CONTEXT = False
_HAS_ETHEREAL         = False
_HAS_EVO              = False
_HAS_VAULT            = False
_HAS_BYOK             = False
_HAS_PERFORMANCE      = False
_HAS_CHOREO           = False
_HAS_LIGHTING         = False
_HAS_DOCTOR           = False

try:
    from modules.jeremy_cricket import CricketKeeper
    _HAS_CRICKET = True
except ImportError:
    CricketKeeper = None

try:
    from thinking_context import mount as tc_mount, CharacterProfile
    _HAS_THINKING_CONTEXT = True
except ImportError:
    tc_mount         = None
    CharacterProfile = None

try:
    from modules.ethereal_avatars import (
        EtherealAvatarManager, create_ethereal_router,
        handle_ethereal_ws_message, ETHEREAL_TYPES,
    )
    _HAS_ETHEREAL = True
except ImportError:
    EtherealAvatarManager      = None
    handle_ethereal_ws_message = None
    ETHEREAL_TYPES             = set()

try:
    from modules.evo import _EVO_CORE_AVAILABLE, EVOOrchestrator
    _HAS_EVO = _EVO_CORE_AVAILABLE
except ImportError:
    _HAS_EVO        = False
    EVOOrchestrator = None

try:
    from modules.byok_manager import BYOKManager
    from modules.byok_routes import mount_byok_routes as create_byok_router
    _HAS_BYOK = True
except ImportError:
    BYOKManager = None

try:
    from modules.pubcast_vault import PubCastVault, create_vault_router
    _HAS_VAULT = True
except ImportError:
    PubCastVault = None

try:
    from modules.performance_manager import PerformanceManager, init_performance_manager
    _HAS_PERFORMANCE = True
except ImportError:
    PerformanceManager = None

try:
    from modules.choreography_controller import ChoreoController as ChoreographyController
    _HAS_CHOREO = True
except ImportError:
    ChoreographyController = None

try:
    from modules.lighting_engine import LightingEngine, LightingHubPatch, list_presets as list_lighting_presets
    _HAS_LIGHTING = True
except ImportError:
    LightingEngine         = None
    LightingHubPatch       = None
    list_lighting_presets  = None

try:
    from modules.doctor import run_doctor as _run_doctor_fn, run_launch_gate as _run_launch_gate_fn
    _HAS_DOCTOR = True
except ImportError:
    _run_doctor_fn = None
    _run_launch_gate_fn = None

# — New subsystem imports (all guarded) —
_HAS_PUBWORLD_ROUTER   = False
_HAS_PUBWORLD_SCENES   = False
_HAS_PUBWORLD_BLOCKS   = False
_HAS_SURFACES          = False
_HAS_PROJECTS          = False
_HAS_AVATAR_ASSETS     = False
_HAS_SCULPTOR          = False
_HAS_STUDIO_CONTROL    = False
_HAS_MOCAP             = False
_HAS_UNITY_BRIDGE      = False
_HAS_VOXEL             = False
_HAS_BRIDGE            = False
_HAS_ORCHESTRATOR      = False
_HAS_VISUAL_PATCH_BRIDGE = False

try:
    from modules.pubworld_router import router as _pubworld_router, push_production_state_to_pubworld, configure_pubworld_state_provider
    _HAS_PUBWORLD_ROUTER = True
except ImportError:
    _pubworld_router = None
    push_production_state_to_pubworld = None
    configure_pubworld_state_provider = None

try:
    from modules.pubworld import list_scenes, create_scene, get_scene
    _HAS_PUBWORLD_SCENES = True
except ImportError:
    list_scenes = create_scene = get_scene = None

try:
    from modules.pubworld_blocks import (
        Block,
        Prop,
        Prototype,
        Tracker,
        create_prop,
        generate_from_prompt as pubworld_generate_from_prompt,
        list_builder_presets,
        list_prototypes,
        list_props,
        recognize_prop,
        save_builder_preset,
        save_prototype,
    )
    _HAS_PUBWORLD_BLOCKS = True
except ImportError:
    Block = Prop = Prototype = Tracker = None
    create_prop = pubworld_generate_from_prompt = None
    list_builder_presets = list_props = save_builder_preset = None
    list_prototypes = save_prototype = recognize_prop = None

try:
    from modules.irm import IRMController
    _HAS_IRM = True
except ImportError:
    IRMController = None
    _HAS_IRM = False

try:
    from modules.avatar_performer import AvatarPerformerManager
    _HAS_AVATAR_PERFORMER = True
except ImportError:
    AvatarPerformerManager = None
    _HAS_AVATAR_PERFORMER = False

try:
    from modules.credentials import CredentialStore
    _HAS_CRED_STORE = True
except ImportError:
    CredentialStore = None
    _HAS_CRED_STORE = False

try:
    from modules.surfaces import Surface, SurfaceManager
    _HAS_SURFACES = True
except ImportError:
    SurfaceManager = None

try:
    from modules.projects import list_autosaves, save_autosave_snapshot
    _HAS_PROJECTS = True
except ImportError:
    list_autosaves = save_autosave_snapshot = None

try:
    from modules.avatar_assets import AvatarManifest, AssetPack
    _HAS_AVATAR_ASSETS = True
except ImportError:
    pass

try:
    from modules.sculptor import Sculptor
    _HAS_SCULPTOR = True
except ImportError:
    Sculptor = None

try:
    from modules.studio_control import StudioControl, StudioState
    from modules.studio_websocket import StudioWebSocketHandler
    _HAS_STUDIO_CONTROL = True
except ImportError:
    StudioControl = None
    StudioWebSocketHandler = None

try:
    from modules.mocap_integration import MocapStreamManager as MocapIntegration
    _HAS_MOCAP = True
except ImportError:
    MocapIntegration = None

try:
    from modules.unity_bridge import UnityBridge
    _HAS_UNITY_BRIDGE = True
except ImportError:
    UnityBridge = None

try:
    from modules.voxel_asset_manager import VoxelAssetManager
    from modules.voxel_llm_adapter import generate_with_cloud as voxel_generate
    from modules.voxel_studio_integration import VoxelStudioIntegration
    from modules.voxel_set_contract import save_voxel_set
    _HAS_VOXEL = True
except ImportError:
    VoxelAssetManager = None
    voxel_generate = None
    VoxelStudioIntegration = None
    save_voxel_set = None

from modules.visual_patch_proposals import VisualProposalRequest, propose_visual_patch

try:
    from modules.visual_patch_approval_bridge import VisualPatchApprovalError, submit_approved_visual_patch
    _HAS_VISUAL_PATCH_BRIDGE = True
except ImportError:
    VisualPatchApprovalError = ValueError
    submit_approved_visual_patch = None

try:
    from modules.pub_manager_recovery import approval_required_actions, build_snapshot, issue_report, safe_actions, suggest_recovery, validate_action
    _HAS_PUB_MANAGER_RECOVERY = True
except ImportError:
    approval_required_actions = build_snapshot = issue_report = safe_actions = suggest_recovery = validate_action = None
    _HAS_PUB_MANAGER_RECOVERY = False

try:
    from modules.bridge_bulletproof import VoxelBridge
    _HAS_BRIDGE = True
except ImportError:
    try:
        from modules.bridge import VoxelBridge
        _HAS_BRIDGE = True
    except ImportError:
        VoxelBridge = None

try:
    from modules.pete_enhanced import PeteEnhanced
    _HAS_PETE_ENHANCED = True
except ImportError:
    PeteEnhanced = None
    _HAS_PETE_ENHANCED = False

try:
    from modules.twin_engine_service import mount_twin_engine, install_twin_engine_routes
    _HAS_TWIN_ENGINE = True
except ImportError:
    mount_twin_engine = install_twin_engine_routes = None
    _HAS_TWIN_ENGINE = False

try:
    from modules.camera_boxer import CameraBoxer, install_camera_boxer_routes
    _HAS_CAMERA_BOXER = True
except ImportError:
    CameraBoxer = install_camera_boxer_routes = None
    _HAS_CAMERA_BOXER = False

try:
    from modules.stt_engine import STTEngine
    _HAS_STT = True
except ImportError:
    STTEngine = None
    _HAS_STT = False

try:
    from modules.tts_engine import TTSEngine
    _HAS_TTS_ENGINE = True
except ImportError:
    TTSEngine = None
    _HAS_TTS_ENGINE = False

try:
    from modules.chat_rooms import (
        create_chat_router, install_chat_websocket,
        VALID_ROLES as CHAT_VALID_ROLES,
    )
    _HAS_CHAT_ROOMS = True
except ImportError:
    create_chat_router = install_chat_websocket = None
    CHAT_VALID_ROLES = set()
    _HAS_CHAT_ROOMS = False

try:
    from modules.animation_authority import AnimationAuthority
    _HAS_ANIM_AUTHORITY = True
except ImportError:
    AnimationAuthority = None
    _HAS_ANIM_AUTHORITY = False

try:
    from modules.cameras_advanced import AdvancedCameraManager
    _HAS_CAMERAS_ADVANCED = True
except ImportError:
    AdvancedCameraManager = None
    _HAS_CAMERAS_ADVANCED = False

try:
    from modules.room_conductor import create_room_conductor, RoomConductorConfig
    _HAS_ROOM_CONDUCTOR = True
except ImportError:
    create_room_conductor = RoomConductorConfig = None
    _HAS_ROOM_CONDUCTOR = False

try:
    from modules.key_recovery import VaultKeyBackup as KeyRecovery
    _HAS_KEY_RECOVERY = True
except ImportError:
    KeyRecovery = None
    _HAS_KEY_RECOVERY = False

try:
    from modules.orchestrator import ConversationOrchestrator
    _HAS_ORCHESTRATOR = True
except ImportError:
    ConversationOrchestrator = None

# — modules.wired — EQ + wired orchestration (guarded) —
_HAS_WIRED = False
_HAS_EQ    = False

try:
    from modules.wired.wired_orchestrator import WiredOrchestrator
    _HAS_WIRED = True
except ImportError:
    WiredOrchestrator = None

try:
    from modules.wired.eq_integration_layer import EQOrchestrator, EQOrchestratorBridge
    _HAS_EQ = True
except ImportError:
    EQOrchestrator = None
    EQOrchestratorBridge = None

try:
    from modules.wired.pubcast_adapter import PubCastAdapter
    _HAS_ADAPTER = True
except ImportError:
    PubCastAdapter = None
    _HAS_ADAPTER = False

# — Logging —
logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
logger = logging.getLogger("pubcast")

# — Paths —
DATA_DIR   = Path(settings.data_dir)
STATIC_DIR = Path(settings.static_dir)
ASSETS_DIR = Path(settings.assets_dir)

for _d in [
    DATA_DIR, DATA_DIR / "logs", DATA_DIR / "users", DATA_DIR / "bots",
    DATA_DIR / "global", DATA_DIR / "jeremy", DATA_DIR / "ethereal",
    DATA_DIR / "vault", DATA_DIR / "governance", DATA_DIR / "recordings",
    DATA_DIR / "exports", DATA_DIR / "imports", DATA_DIR / "byok",
    DATA_DIR / "evo", DATA_DIR / "pubworld" / "scenes",
    DATA_DIR / "projects", DATA_DIR / "sculptures",
    DATA_DIR / "timelines", DATA_DIR / "hotspots", DATA_DIR / "environments",
    STATIC_DIR, ASSETS_DIR,
]:
    _d.mkdir(parents=True, exist_ok=True)

# The doctor's launch gate requires these (data/secure is git-ignored, so a clean
# checkout lacks it); create them here so the app never fails its own gate.
from modules.doctor import ensure_runtime_dirs as _ensure_runtime_dirs
_ensure_runtime_dirs(DATA_DIR)

# — Global refs —
hub:               Optional[Hub]               = None
bot_manager:       Optional[BotManager]        = None
room_manager:      Optional[RoomManager]       = None
inference:         Optional[InferenceManager]  = None
cameras:           Optional[CameraManager]     = None
recording:         Optional[RecordingService]  = None
blackbox_witness:  Optional[BlackBoxRuntimeWitness] = None
governance:        Optional[GovernanceEngine]  = None
cricket_keeper:    Any = None
system_memory:     Any = None
irm_controller:    Any = None
performer_manager: Any = None
cred_store:        Any = None
ethereal_mgr:      Any = None
avatar_studio:     Any = None
evo_orchestrator:  Any = None
vault:             Any = None
byok_mgr:          Any = None
performance_manager: Any = None
choreo_controller: Any = None
stt_engine:        Any = None
tts_engine:        Any = None
lighting_engine:   Any = None
lighting_hub_patch: Any = None
# — New subsystem globals —
surface_manager:        Any = None
studio_control:         Any = None
studio_ws_handler:      Any = None
voxel_asset_manager:    Any = None
voxel_studio:           Any = None
voxel_bridge:           Any = None
pete_enhanced:          Any = None
unity_bridge:           Any = None
mocap:                  Any = None
conv_orchestrator:      Any = None
# — NEW: v5.5 Integration globals —
production_log:         Any = None
timeline_player:        Any = None
waiting_room_manager:   Any = None
hotspot_manager:        Any = None
pipeline_sessions:      Dict[str, Any] = {}
universal_memory_system: Any = None
memory_ingestor:         Any = None
alex_core_instance:     Any = None
alex_bridge:            Any = None
pub_manager_authority:  Any = None
program_audio_state:     Any = None
bubble_jeremy_adapter: Any = None


async def _execute_pub_manager_engineering_action(row: Dict[str, Any]) -> Dict[str, Any]:
    """Execute the small, explicit set of deterministic engineering actions.

    This resolver reads live globals at execution time, so Pub Manager can be
    constructed early while the target subsystems finish booting later.  No
    arbitrary command, file deletion, shell execution, publishing, or spending
    action is exposed here.
    """
    action = str(row.get("action") or "")
    if action == "emergency_save":
        if studio_control is not None and hasattr(studio_control, "emergency_save"):
            result = studio_control.emergency_save()
            if asyncio.iscoroutine(result):
                result = await result
            return {"executor": "studio_control", "result": result}
        # Honest fallback: preserve a bounded runtime snapshot rather than
        # claiming the full studio save ran when StudioControl is unavailable.
        snapshot_path = DATA_DIR / "emergency_saves" / f"pub_manager_{int(time.time() * 1000)}.json"
        snapshot_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "ts": time.time(),
            "kind": "pub_manager_runtime_snapshot",
            "reason": row.get("reason", ""),
            "request_id": row.get("request_id"),
            "systems": {
                "hub": hub is not None,
                "inference": inference.status() if inference is not None else None,
                "recording": recording is not None,
                "studio_control": studio_control is not None,
                "performance_profile": performance_manager.active_profile if performance_manager is not None else None,
            },
        }
        write_json(snapshot_path, payload)
        return {"executor": "fallback_runtime_snapshot", "path": str(snapshot_path)}

    if action == "reduce_performance":
        if performance_manager is None:
            raise RuntimeError("PerformanceManager is unavailable")
        return {"executor": "performance_manager", **performance_manager.set_profile("low")}

    if action == "stop_recording":
        if recording is None:
            raise RuntimeError("RecordingService is unavailable")
        sessions = recording.list_sessions() if hasattr(recording, "list_sessions") else []
        active = []
        for item in sessions or []:
            state = item.get("state") if isinstance(item, dict) else getattr(item, "state", None)
            state_value = getattr(state, "value", state)
            if str(state_value).lower() in {"active", "recording", "countdown"}:
                active.append(item)
        stopped = []
        for item in active:
            session_id = item.get("session_id") if isinstance(item, dict) else getattr(item, "session_id", None)
            if session_id:
                recording.stop_session(session_id)
                stopped.append(session_id)
        return {"executor": "recording_service", "stopped_sessions": stopped}

    raise RuntimeError(f"No engineering executor is registered for {action!r}")


class _StudioPeteShim:
    """Minimal non-speaking Pete stand-in so StudioControl can boot cleanly."""

    is_non_speaking_shim = True

    async def speak(self, *args, **kwargs):
        return None

    async def emergency_flush_buffers(self, *args, **kwargs):
        return None


def _ensure_default_voxel_asset_library(data_dir: Path) -> Path:
    """Create a minimal voxel asset library file if none exists yet."""
    library_path = data_dir / "voxel_asset_library.json"
    if library_path.exists():
        return library_path
    default_library = {
        "furniture": {"standard": [], "fancy": []},
        "home_structure": {"standard": [], "fancy": []},
        "rooms": {"standard": [], "fancy": []},
        "outdoor": {"standard": [], "fancy": []},
        "vehicles": {"standard": [], "fancy": []},
        "props": {"standard": [], "fancy": []},
    }
    library_path.write_text(json.dumps(default_library, indent=2), encoding="utf-8")
    logger.info("[INIT] Created default voxel asset library at %s", library_path)
    return library_path


# — CORS —
def _resolve_cors_origins() -> tuple[list[str], bool]:
    raw = os.getenv("PUBCAST_ALLOWED_ORIGINS", "*")
    origins = [o.strip() for o in raw.split(",") if o.strip()]
    credentials = True
    if "*" in origins:
        if len(origins) > 1:
            origins = [o for o in origins if o != "*"]
            logger.warning("CORS: wildcard mixed with specific — wildcard dropped: %s", origins)
        else:
            credentials = False
            logger.warning("CORS: '*' origin with credentials is not allowed by browsers - allow_credentials forced False. Set PUBCAST_ALLOWED_ORIGINS to specific origin.")
    return origins, credentials


async def _json_dict(request: Request, *, allow_empty: bool = False) -> Dict[str, Any]:
    """Parse a request body and require a JSON object.

    A lot of older routes assumed a dict-shaped body and would explode with a 500
    or odd AttributeError when handed malformed JSON, a list, or a bare string.
    This keeps those boring failures boring.
    """
    try:
        raw = await request.body()
    except Exception as exc:
        if allow_empty:
            return {}
        raise HTTPException(status_code=400, detail="Invalid request body") from exc
    if not raw:
        return {}
    try:
        body = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="Malformed JSON body") from exc
    if body is None and allow_empty:
        return {}
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="JSON object body required")
    return body


def _bounded_text(value: Any, *, default: str = '', max_len: int = 120) -> str:
    text = str(default if value is None else value).strip()
    return text[:max_len]


def _bounded_string_list(value: Any, *, field_name: str, max_items: int = 8, max_len: int = 64) -> List[str]:
    if value is None:
        return []
    if isinstance(value, str):
        raw_items = [value]
    elif isinstance(value, (list, tuple, set)):
        raw_items = list(value)
    else:
        raise HTTPException(status_code=400, detail=f"{field_name} must be a string or list of strings")
    out: List[str] = []
    seen: set[str] = set()
    for item in raw_items:
        normalized = _bounded_text(item, max_len=max_len)
        if not normalized or normalized in seen:
            continue
        out.append(normalized)
        seen.add(normalized)
        if len(out) >= max_items:
            break
    return out


def _object_or_empty(value: Any, *, field_name: str) -> Dict[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise HTTPException(status_code=400, detail=f"{field_name} must be an object")
    return value


def _string_list_field(value: Any, field_name: str, *, max_items: int = 32, max_len: int = 120) -> List[str]:
    if value is None:
        return []
    if not isinstance(value, (list, tuple, set)):
        raise HTTPException(status_code=400, detail=f"{field_name} must be a list of strings")
    out: List[str] = []
    for item in list(value)[:max_items]:
        out.append(_bounded_text(item, max_len=max_len))
    return out


def _caller_or_body_identity(
    *,
    request: Request,
    identity: Dict[str, Any],
    explicit_value: Any = None,
    field_name: str = "actor",
    allow_privileged_override: bool = True,
    fallback: str = "anon",
) -> str:
    """Bind identities only when auth or explicit caller headers make it meaningful.

    Legacy local flows often omit X-Client-Id entirely; in that relaxed case, let explicit
    body values pass through so older pages/tests keep working. Once auth is enforced or the
    caller explicitly sends X-Client-Id, use the shared security helper to prevent spoofing.
    """
    header_value = request.headers.get("X-Client-Id")
    if auth_enforced() or header_value:
        return bound_actor(
            request=request,
            identity=identity,
            explicit_value=explicit_value if explicit_value not in (None, "") else header_value,
            field_name=field_name,
            allow_privileged_override=allow_privileged_override,
        )
    explicit = str(explicit_value or "").strip()
    return explicit or fallback


# — Body-size guard —
class BodySizeLimitMiddleware(BaseHTTPMiddleware):
    MAX_BODY = 1_048_576  # 1 MB default for every route
    # Routes that legitimately carry documents or media. Their own handlers enforce
    # tighter, type-aware ceilings (Foresight: 32 MB of file bytes = ~43 MB of base64
    # JSON); the global cap used to reject any save above ~780 KB before they ran.
    LARGE_BODY_LIMITS = (
        ("/api/profile/photo", 2 * 1024 * 1024),
        ("/api/foresight/workspace/file", 44 * 1024 * 1024),
        ("/api/foresight/files/", 44 * 1024 * 1024),
        ("/api/writers-room/documents/", 3 * 1024 * 1024),  # 2i documents may be up to 2 MB of JSON
        ("/api/media/intake", 256 * 1024 * 1024),
        ("/api/stt/transcribe", 8 * 1024 * 1024 + 64 * 1024),  # bounded audio plus multipart overhead
        # Production notes: up to 25 MB of attachments (modules/production_notes.py FILES_TOTAL_MAX) plus multipart overhead.
        # The route itself enforces the per-file and per-note ceilings while reading.
        ("/api/notes", 26 * 1024 * 1024),
        ("/api/studio/slate/takes/", 128 * 1024 * 1024),
        ("/api/avatars/imports", 210 * 1024 * 1024),  # avatar GLBs; the route caps the file at 200 MB
        ("/api/avatars/likeness/", 64 * 1024 * 1024),  # a picture (25 MB cap) or a recorded-motion GLB (50 MB cap); the routes enforce their own caps
        # Replay uploads: the route refuses files over 5 MB (and requests over 5 MB + 256 KB) itself; the 1 MB default
        # rejected every replay between 1 and 5 MB before it got there.
        ("/api/upload", 5 * 1024 * 1024 + 256 * 1024),
    )

    @classmethod
    def limit_for(cls, path: str) -> int:
        if path == "/api/recording/import":
            # The route streams the bundle to disk and enforces PUBCAST_RECORDING_IMPORT_MAX_BYTES itself; the guard
            # follows the same setting plus multipart overhead. At the 1 MB default no real recording could be imported.
            try:
                return int(os.environ.get("PUBCAST_RECORDING_IMPORT_MAX_BYTES", str(64 * 1024 ** 3))) + 1024 * 1024
            except ValueError:
                return 64 * 1024 ** 3 + 1024 * 1024
        for prefix, limit in cls.LARGE_BODY_LIMITS:
            if path == prefix or (prefix.endswith("/") and path.startswith(prefix)):
                return limit
        return cls.MAX_BODY

    async def dispatch(self, request: Request, call_next):
        max_body = self.limit_for(request.url.path)
        too_large = {"detail": f"Request body too large (max {max_body // (1024 * 1024)}MB)"}
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                if int(content_length) > max_body:
                    return JSONResponse(too_large, status_code=413)
            except ValueError:
                pass
        body_size = 0
        original_receive = request._receive  # noqa: SLF001

        async def limited_receive():
            nonlocal body_size
            message = await original_receive()
            if message.get("type") == "http.request":
                body_size += len(message.get("body", b""))
                if body_size > max_body:
                    return {"type": "http.request", "body": b"", "more_body": False}
            return message

        request._receive = limited_receive  # noqa: SLF001
        response = await call_next(request)
        if body_size > max_body:
            return JSONResponse(too_large, status_code=413)
        return response


# — ThinkingContext adapter —
class PubCastContextAdapter:
    def __init__(self, h: Hub, bm: BotManager) -> None:
        self._hub = h
        self._bm  = bm
    async def get_recent_history(self, room: str, limit: int = 12) -> list:
        return await self._hub.get_recent_history(room, limit)
    async def nudge(self, room_id: str, hint: str) -> bool:
        return await self._bm.nudge(room_id, hint)


# —
# Lifespan — 12-step boot
# —

async def _finish_recordings_at_shutdown(application: FastAPI) -> None:
    """Let every take still recording finish its files before the server goes (codex/main-debug 62ad072).

    Without this, FFmpeg is cut off with the process and an MP4 it was writing has no index."""
    router = getattr(application.state, "production_router", None)
    finish = getattr(router, "shutdown_captures", None)
    if callable(finish):
        await finish()
    # A reconstruction in progress stops cleanly; its half-made file is removed, never added to a take.
    service = getattr(application.state, "reconstruction_service", None)
    if service is not None:
        await service.shutdown()


@asynccontextmanager
async def lifespan(application: FastAPI):
    global hub, bot_manager, room_manager, inference, cameras, recording, blackbox_witness
    global governance, cricket_keeper, system_memory, ethereal_mgr, avatar_studio, vault, evo_orchestrator
    global byok_mgr, performance_manager, choreo_controller, lighting_engine, lighting_hub_patch
    global surface_manager, studio_control, studio_ws_handler
    global voxel_asset_manager, voxel_studio, voxel_bridge, pete_enhanced, unity_bridge, mocap, conv_orchestrator
    global production_log, timeline_player, waiting_room_manager, hotspot_manager, pipeline_sessions
    global alex_core_instance, alex_bridge, pub_manager_authority, program_audio_state, universal_memory_system, memory_ingestor, bubble_jeremy_adapter
    global irm_controller, performer_manager, cred_store
    global stt_engine, tts_engine

    # This app singleton's lifespan can be entered more than once within a
    # single process: every `with TestClient(app) as c:` against the same
    # `application` object re-triggers ASGI lifespan startup regardless of
    # which fixture or test file constructed that TestClient. Before this
    # guard existed, every re-entry replayed the entire 12-step boot below —
    # re-registering every router (confirmed cause of
    # test_02_routing.py::test_no_duplicate_http_routes failing only under
    # full-suite order), rebuilding every global singleton from scratch and
    # discarding whatever the previous entry had already set up, and
    # re-running step 9's tc_mount(), which is itself non-idempotent and
    # wraps a new lifespan around the previously-installed one on every call
    # (confirmed cause of an unbounded RecursionError once enough boots
    # accumulate in one process — reproduced directly outside pytest: 20
    # repeated TestClient opens against the same app object with this guard
    # absent grow the wrapping depth by exactly one layer per open with no
    # bound). application.state persists on the app singleton across separate
    # lifespan executions, so it is the correct place to record "already
    # booted" and make every entry after the first a no-op.
    if getattr(application.state, "_pubcast_booted", False):
        # Nested TestClients may enter this singleton from another event loop
        # while its owning lifespan is still active. They borrow the live app;
        # they must not re-arm or close the owner's tasks and database handles.
        if getattr(application.state, '_pubcast_lifespan_users', 0):
            application.state._pubcast_lifespan_users += 1
            try:
                yield
            finally:
                application.state._pubcast_lifespan_users -= 1
            return
        from modules import data_folder_lock
        rearmed_folder_lock = data_folder_lock.acquire(DATA_DIR, program="PubCast (main.py)")
        application.state.data_folder_lock = rearmed_folder_lock
        # The app-object boot guard intentionally prevents re-registering routers
        # and re-wrapping ThinkingContext on repeated TestClient/lifespan entries.
        # e-PETE is different: its clean shutdown terminates the owned renderer
        # subprocess and disconnects the shared bridge. Re-arm only that runtime
        # component here so the persistent app singleton does not expose stale
        # "connected" diagnostics on a later lifespan entry.
        # SystemMemory owns a SQLite connection and is closed at lifespan exit.
        # Re-open that connection without replaying full boot; RoomConductor keeps
        # the same SystemMemory object reference across app-singleton re-entry.
        if blackbox_witness is not None:
            blackbox_witness.reopen()
            await blackbox_witness.start_chat_replay()
        rearmed_system_memory = getattr(application.state, "system_memory", None)
        if rearmed_system_memory is not None and getattr(rearmed_system_memory, "_conn", None) is None:
            try:
                await rearmed_system_memory.init()
            except Exception:
                logger.warning("Re-entrant SystemMemory re-arm failed", exc_info=True)

        rearmed_pete = getattr(application.state, "pete_enhanced", None)
        if rearmed_pete is not None and hasattr(rearmed_pete, "initialize_twin_engine_system"):
            try:
                await rearmed_pete.initialize_twin_engine_system()
                pete_enhanced_routes.set_pete_enhanced_instance(rearmed_pete)
            except Exception:
                logger.warning("Re-entrant e-PETE runtime re-arm failed", exc_info=True)

        rearmed_twin = getattr(application.state, "twin_engine", None)
        if rearmed_twin is not None and hasattr(rearmed_twin, "startup"):
            try:
                await rearmed_twin.startup()
            except Exception:
                logger.warning("Re-entrant TwinEngineService re-arm failed", exc_info=True)

        rearmed_conductor = getattr(application.state, 'room_conductor', None)
        if rearmed_conductor is not None and bot_manager is not None:
            for room in sorted({room for cfg in bot_manager.list_configs() for room in cfg.rooms}):
                await rearmed_conductor.watch_room(room)

        # Re-entry reuses the already-constructed subsystem owners. Emit explicit
        # reused-and-ready evidence so startup diagnostics do not go silent.
        if surface_manager is not None:
            logger.info("[14] Surface manager ready — reused existing owner")
        if voxel_asset_manager is not None:
            asset_count = len(getattr(voxel_asset_manager, "assets", {}) or getattr(voxel_asset_manager, "_assets", {}) or {})
            logger.info("[16] Voxel asset manager ready — reused existing owner (%d assets)", asset_count)
        if studio_control is not None:
            logger.info("[18] Studio Control ready — reused existing owner")
        if evo_orchestrator is not None:
            await evo_orchestrator.start(evo_orchestrator._engine_node, evo_orchestrator._camera_manager)
        rearmed_camera_broadcast = getattr(application.state, "camera_broadcast", None)
        if rearmed_camera_broadcast is not None:
            rearmed_camera_broadcast.start()
        rearmed_camera_pool = getattr(application.state, "camera_pool", None)
        if rearmed_camera_pool is not None:
            rearmed_camera_pool.start()
        rearmed_cadet = getattr(application.state, "camera_cadet", None)
        if rearmed_cadet is not None:
            rearmed_cadet.start()
        application.state._pubcast_lifespan_users = 1
        try:
            yield
        finally:
            application.state._pubcast_lifespan_users = 0
            # Re-entry holds the data folder again for as long as it runs (the first boot let it go at shutdown).
            rearmed_folder_lock.release()
            if timeline_player is not None:
                await timeline_player.stop()
            await _finish_recordings_at_shutdown(application)
            if rearmed_camera_broadcast is not None:
                await rearmed_camera_broadcast.stop()
            if rearmed_cadet is not None:
                await rearmed_cadet.stop()
            if rearmed_camera_pool is not None:
                rearmed_camera_pool.close()
            if evo_orchestrator is not None:
                await evo_orchestrator.stop()
            if rearmed_conductor is not None:
                await rearmed_conductor.shutdown()
            if bot_manager is not None:
                await bot_manager.shutdown()
            if blackbox_witness is not None:
                await blackbox_witness.stop_chat_replay()
                blackbox_witness.close()
            if rearmed_pete is not None and hasattr(rearmed_pete, "shutdown_twin_engine_system"):
                try:
                    await rearmed_pete.shutdown_twin_engine_system()
                except Exception:
                    logger.debug("Re-entrant e-PETE shutdown failed", exc_info=True)
            if rearmed_twin is not None and hasattr(rearmed_twin, "shutdown"):
                try:
                    await rearmed_twin.shutdown()
                except Exception:
                    logger.debug("Re-entrant TwinEngineService shutdown failed", exc_info=True)
            if rearmed_system_memory is not None and hasattr(rearmed_system_memory, "close"):
                try:
                    await rearmed_system_memory.close()
                except Exception:
                    logger.debug("Re-entrant SystemMemory shutdown failed", exc_info=True)
        return
    # Hold the data folder before the first write, so a second PubCast or PubPartner window on the same folder
    # stops with a plain message instead of forking memory records (modules/data_folder_lock.py). Let go at the
    # end of shutdown; if the process dies first, the operating system lets it go.
    from modules import data_folder_lock
    application.state.data_folder_lock = data_folder_lock.acquire(DATA_DIR, program="PubCast (main.py)")
    application.state._pubcast_booted = True

    logger.info("— PubCast AI v5.6 starting —")
    t0 = time.time()

    # 1. Hub + append-only EQ development evidence seam
    hub = Hub(DATA_DIR)
    from modules.eq_monitoring_recorder import EQMonitoringRecorder
    eq_monitoring_recorder = EQMonitoringRecorder(DATA_DIR, enabled=os.getenv("PUBCAST_EQ_DEV_RECORDING", "1") != "0")
    hub.eq_monitoring_recorder = eq_monitoring_recorder
    application.state.eq_monitoring_recorder = eq_monitoring_recorder
    logger.info("[1/12] Hub ready | EQ development recorder armed")

    # 2. RoomManager
    room_manager = RoomManager()
    logger.info("[2/12] RoomManager ready — %d rooms", len(room_manager.list_rooms()))

    # 2b. PerformanceManager (optional)
    if _HAS_PERFORMANCE and PerformanceManager is not None:
        try:
            performance_manager = init_performance_manager(
                data_dir=DATA_DIR,
                policy_path=Path("system_policy.json"),
            )
            application.state.performance_manager = performance_manager
            logger.info("[2b/12] Performance profile active — %s", performance_manager.active_profile)
        except Exception as exc:
            logger.warning("[2b/12] Performance manager failed: %s", exc)
    else:
        logger.info("[2b/12] Performance profiles — not available")

    # 2c. ChoreographyController (optional)
    if _HAS_CHOREO and ChoreographyController is not None:
        try:
            requested_tick_hz = float(os.getenv("PUBCAST_CHOREO_TICK_HZ", "30"))
            tick_hz = max(10.0, min(60.0, requested_tick_hz))
            choreo_controller = ChoreographyController(hub=hub, tick_hz=tick_hz)

            # Wire AnimationAuthority as the layer arbitration system
            if _HAS_ANIM_AUTHORITY and AnimationAuthority is not None:
                choreo_controller._anim_authority = AnimationAuthority()
                logger.info("[2c/12] Choreography controller ready — %.1f Hz | %d actions | AnimationAuthority wired",
                            tick_hz, len(choreo_controller.list_actions()))
            else:
                logger.info("[2c/12] Choreography controller ready — %.1f Hz | %d actions",
                            tick_hz, len(choreo_controller.list_actions()))
        except Exception as exc:
            logger.warning("[2c/12] Choreography controller failed: %s", exc)
    else:
        logger.info("[2c/12] Choreography controller — not available")

    # 2d. LightingEngine (optional)
    if _HAS_LIGHTING and LightingEngine is not None and LightingHubPatch is not None:
        try:
            lighting_engine    = LightingEngine()
            lighting_hub_patch = LightingHubPatch(lighting_engine, hub)
            preset_count = len(list_lighting_presets() or []) if list_lighting_presets else 0
            logger.info("[2d/12] Lighting engine ready — %d presets", preset_count)
        except Exception as exc:
            logger.warning("[2d/12] Lighting engine failed: %s", exc)
    else:
        logger.info("[2d/12] Lighting engine — not available")

    # 3. Inference
    inference = InferenceManager()
    await inference.startup()
    inf_status = inference.status()
    logger.info(
        "[3/12] Inference — Studio %s | Architect %s",
        "ready"   if inf_status.get("studio",    {}).get("available") else "offline",
        "ready"   if inf_status.get("architect", {}).get("available") else "optional/unavailable",
    )

    # 3a. Auth / user database
    try:
        await userdb.init_db()
        await userdb.create_owner_if_not_exists()
        auth_routes.set_auth_instance(auth_module)
        application.include_router(auth_routes.router)
        logger.info("[3a/12] Auth routes + user database ready")
    except Exception as exc:
        logger.warning("[3a/12] Auth system failed: %s", exc)

    # 3b. Alex + Alex/Jeremy Bridge + explicit Pub Manager authority reviewer
    blackbox_witness = create_blackbox_witness(DATA_DIR)
    internal_audit_logger = blackbox_witness.internal_audit_logger(dr_security.log_black_box_event)
    try:
        alex_core_instance = AlexCore(user_id='default', data_dir=DATA_DIR / 'alex')
        alex_core_instance.eq_monitoring_recorder = eq_monitoring_recorder
        if choreo_controller is not None:
            from modules.affect_choreo_bridge import get_bridge as get_affect_choreo_bridge
            _affect_choreo_bridge = get_affect_choreo_bridge()
            async def _apply_affect_choreo(alex, session_id):
                return await _affect_choreo_bridge.apply(alex, choreo_controller, room=session_id or "main", avatar_id="pete")
            alex_core_instance.affect_choreo_callback = _apply_affect_choreo
        pub_manager_authority = PubManagerAuthorityStore(
            DATA_DIR,
            blackbox_logger=internal_audit_logger,
            executor=_execute_pub_manager_engineering_action,
        )
        alex_bridge = AlexJeremyBridge(
            DATA_DIR,
            authority_reviewer=pub_manager_authority.reviewer,
            blackbox_logger=internal_audit_logger,
        )
        try:
            from modules.alex_memory_backup import build_alex_backup_from_env
            alex_bridge.alex_backup = build_alex_backup_from_env(DATA_DIR)
            alex_routes.set_alex_backup(alex_bridge.alex_backup)
            # The default Alex instance is created before the bridge; wire it too.
            if alex_core_instance is not None:
                alex_core_instance.after_turn_hook = alex_bridge._notify_alex_backup
        except Exception as _backup_exc:
            print(f"[alex-backup] disabled: {type(_backup_exc).__name__}: {_backup_exc}")
        from modules.care_eq import CareCoordinator
        care_eq_coordinator = CareCoordinator(DATA_DIR)
        alex_bridge.care_eq = care_eq_coordinator
        alex_routes.set_care_eq(care_eq_coordinator)
        application.state.care_eq = care_eq_coordinator
        alex_routes.set_alex_instance(alex_core_instance)
        alex_routes.set_alex_provider(alex_bridge.alex_for)
        alex_routes.set_alex_bridge(alex_bridge)
        application.include_router(alex_routes.router)
        application.include_router(create_pub_manager_authority_router(pub_manager_authority, alex_bridge))
        application.include_router(create_pub_manager_control_router(pub_manager_authority, alex_bridge))
        logger.info("[3b/12] Alex core + Alex/Jeremy bridge + deterministic Pub Manager control plane ready")
    except Exception as exc:
        alex_core_instance = None
        alex_bridge = None
        pub_manager_authority = None
        logger.warning("[3b/12] Alex bridge failed: %s", exc)
    # 4. Jeremy memory infrastructure: SystemMemory is operational/protocol
    # memory; CricketKeeper is per-character private memory. They are distinct.
    system_memory = SystemMemory(data_dir=DATA_DIR / "system")
    await system_memory.init()
    application.state.system_memory = system_memory

    if _HAS_CRICKET and CricketKeeper is not None:
        cricket_keeper = CricketKeeper(data_dir=DATA_DIR / "jeremy")
        await cricket_keeper.init()
        logger.info("[4/12] CricketKeeper + SystemMemory ready")
    else:
        logger.info("[4/12] SystemMemory ready — CricketKeeper not available")

    # 5. BotManager
    # The integrated PubPartner uses the existing System Alex/Jeremy owners.
    # It must not launch a second coordination service or a second live route.
    from modules import pubpartner_routes
    from modules.pubpartner_memory_startup import open_vessel, start_memory, stop_memory
    partner_vessel = open_vessel(DATA_DIR)
    application.state.pubpartner_vessel = partner_vessel
    application.state.pubpartner_spine = pubpartner_routes.configure_pubpartner_spine(
        data_dir=DATA_DIR, alex_bridge=alex_bridge,
        cricket_keeper=cricket_keeper, vessel_runtime=partner_vessel, scoped_memory=True,
    )
    # Same memory start-up as the standalone PubPartner host: stepping stones, a vessel
    # copy if its state is new, and pubpartner/memory_status.json. Never stops the host.
    _partner_memory = start_memory(
        application.state.pubpartner_spine, partner_vessel, DATA_DIR,
        jeremy_open=cricket_keeper is not None, host="pubcast",
    )
    application.state.memory_runtime = _partner_memory["runtime"]
    application.state.memory_status = _partner_memory["status"]
    application.state.pubpartner_spine.provider_dispatcher.runtime_repo_root = Path(__file__).resolve().parent
    from modules.pubpartner_chatgpt_link import callback_access_filter
    logging.getLogger("uvicorn.access").addFilter(callback_access_filter)
    from modules.pubpartner_connector_host import ConnectorHost
    from modules.pubpartner_local_setup import LocalOllama
    application.state.pubpartner_local_ollama = LocalOllama()
    application.state.pubpartner_connector = ConnectorHost(DATA_DIR)
    application.include_router(pubpartner_routes.router)
    from modules.writers_room import create_writers_room_router
    application.include_router(create_writers_room_router(DATA_DIR))
    from modules.manuscript_intelligence import make_router as create_manuscript_intelligence_router
    application.include_router(create_manuscript_intelligence_router(DATA_DIR))

    bot_manager = BotManager(data_dir=DATA_DIR, hub=hub)
    if cricket_keeper:
        bot_manager.set_cricket_keeper(cricket_keeper)
    async def communications_chat_callback(payload):
        conductor = getattr(application.state, 'room_conductor', None)
        if conductor is not None:
            room = payload['room']
            if any(room in cfg.rooms for cfg in bot_manager.list_configs()):
                await conductor.watch_room(room)
                await conductor.on_message(room, str(payload.get('user_id') or ''), str(payload.get('text') or ''))
        await bot_manager.on_chat_message(payload)
    hub.on_chat_callback = communications_chat_callback
    logger.info("[5/12] BotManager ready — %d bots", len(bot_manager.list_configs()))

    # PEQ (Alex's probabilistic EQ) is on unless PUBCAST_PEQ=off. Every person's chat line is observed in the
    # background (never the bots' own lines); characters receive only the thin care signal as a whisper
    # (modules/bots.py, modules/character_service.py). Two parts of the donor module are deliberately NOT
    # switched on: attach_hub_push (it would broadcast a person's care level to every connected client) and the
    # /api/peq router (tested 2026-12-01: it answers with no login, so anyone could read a person's signal or
    # write observations about them). Both wait for the owner's word and for an authenticated version.
    from modules import peq_integration as _peq
    if _peq.enabled():
        _bot_uids = lambda: {bot_manager.bot_user_id(cfg.bot_id) for cfg in bot_manager.list_configs()}
        hub.on_chat_callback = _peq.make_chat_observer(communications_chat_callback, skip_user=lambda uid: uid in _bot_uids())
        if _peq.start_for_host(Path(__file__).resolve().parent / "modules"):
            logger.info("PEQ on: observing chat, whispering care posture to characters")
        else:
            logger.warning("PEQ started DEGRADED (engine not importable); every signal reads AMBIENT")
    else:
        logger.info("PEQ off (PUBCAST_PEQ)")

    # DECISION-2026-12-01-VDI-CHAT: people's chat (never the bots') also feeds the VDI.
    # On unless PUBCAST_VDI_CHAT=off; it is attached to the EVO orchestrator further
    # down, in step 11. Nothing in this host drives the VDI yet, so this has no live
    # effect today. If the VDI looks wrong, read the decision block above class
    # VDIEngine in modules/evo/vdi_engine.py and handoffs/decisions/.
    from modules import vdi_chat_input as _vdichat
    if _vdichat.enabled():
        _vdi_bot_uids = lambda: {bot_manager.bot_user_id(cfg.bot_id) for cfg in bot_manager.list_configs()}
        hub.on_chat_callback = _vdichat.make_chat_observer(hub.on_chat_callback, skip_user=lambda uid: uid in _vdi_bot_uids())
        logger.info("VDI chat input on: people's chat feeds the VDI at weight %.2f", _vdichat.weight())
    else:
        logger.info("VDI chat input off (PUBCAST_VDI_CHAT)")

    # Conversation orchestration belongs to RoomConductor / Jeremy Cricket and the Nudge Protocol.
    if _HAS_IRM and IRMController is not None:
        irm_controller = IRMController()
        logger.info("[5b/12] IRM engine monitor ready")
    else:
        logger.info("[5b/12] IRM engine monitor — not available")
    if _HAS_AVATAR_PERFORMER and AvatarPerformerManager is not None:
        performer_manager = AvatarPerformerManager()
        # Fire-and-forget: PerformerStreamer.connect() already retries forever
        # with backoff (see modules/avatar_performer.py). Awaiting it directly
        # here would block boot indefinitely whenever no Rust renderer is
        # running. Backgrounding it means boot never waits, and the connection
        # comes up automatically the moment a renderer is reachable.
        application.state.avatar_performer_connect_task = asyncio.create_task(
            performer_manager.start()
        )
        application.state.avatar_performer_manager = performer_manager
        logger.info(
            "[5b/12] AvatarPerformerManager ready — connecting to Rust renderer "
            "at %s in the background (non-blocking)", performer_manager._url
        )
    else:
        logger.info("[5b/12] AvatarPerformerManager — not available")
    if _HAS_CRED_STORE and CredentialStore is not None:
        try:
            cred_store = CredentialStore(DATA_DIR)
            logger.info("[5b/12] CredentialStore ready")
        except Exception as exc:
            logger.warning("[5b/12] CredentialStore failed: %s", exc)
    else:
        logger.info("[5b/12] CredentialStore — not available")

    # 6. Cameras + Recording
    cameras   = create_default_cameras()
    application.state.pubpartner_spine.blackbox_witness = blackbox_witness
    hub.blackbox_witness = blackbox_witness  # All Hub chat paths emit an offline witness event.
    await blackbox_witness.start_chat_replay()
    application.include_router(create_blackbox_router(blackbox_witness))
    recording = create_recording_service(DATA_DIR, cameras, blackbox_witness=blackbox_witness)
    program_audio_state = ProgramAudioState()
    production_router = create_production_router(
        cameras, recording, hub, blackbox=blackbox_witness,
        program_audio_state=program_audio_state, include_overlapping_compat_routes=False,
        emergency_snapshot=_studio_emergency_snapshot,
    )
    application.include_router(production_router)
    # Kept so shutdown (first entry or a re-entry) can finish the files of takes still recording.
    application.state.production_router = production_router
    # Performer data: where each 2.5D performer stands and moves, mouth weights, gestures and
    # on-screen graphics, written into every live take's show data (modules/performance_capture.py).
    from modules.performance_capture import PerformanceAuthority, create_performance_router
    _performance_sends: set = set()

    def _broadcast_performance(message: dict) -> None:
        task = asyncio.get_running_loop().create_task(hub.broadcast_system_event(message))
        _performance_sends.add(task)
        task.add_done_callback(_performance_sends.discard)

    performance_authority = PerformanceAuthority(record=production_router.recording_modes.record_event,
                                                 broadcast=_broadcast_performance)
    application.state.performance_authority = performance_authority
    production_router.recording_modes.snapshot_providers.append(performance_authority.snapshot)
    application.include_router(create_performance_router(performance_authority))
    # Reconstruction: render a stopped take from its show data, from any camera (modules/reconstruction.py).
    from modules.reconstruction_routes import ReconstructionService, create_reconstruction_router
    reconstruction_service = ReconstructionService(recording)
    application.state.reconstruction_service = reconstruction_service
    application.include_router(create_reconstruction_router(reconstruction_service))
    from modules.studio25d_recording_ingest import create_studio25d_recording_router
    application.include_router(create_studio25d_recording_router(recording))
    application.include_router(create_slate_router(DATA_DIR / "production_slates.sqlite3"))
    from modules.pubcast_vision_integration import PubcastVisionManager
    from modules.pubcast_vision_routes import create_vision_router
    vision_manager = PubcastVisionManager(camera_manager=cameras, data_dir=DATA_DIR)
    application.state.vision_manager = vision_manager
    application.include_router(create_vision_router(vision_manager))
    # Post-baseline director/switcher and reviewed 2.5D stage runtime.
    from modules.director_engine import AutonomousDirector
    from modules.switcher_routes import SwitcherService, create_switcher_router
    director_engine = AutonomousDirector()
    switcher_service = SwitcherService(cameras, director=director_engine, recording=recording)
    application.state.director_engine = director_engine
    application.state.switcher_service = switcher_service
    application.include_router(create_switcher_router(switcher_service))
    # Browser-origin 2.5D camera pixels, shared with the SAME canonical switcher.
    # Bounded authenticated confidence previews; not a claim of full WebRTC ingest.
    from modules.camera_pool import CameraPool, create_camera_pool_router
    camera_pool = CameraPool(cameras)
    application.state.camera_pool = camera_pool
    application.include_router(create_camera_pool_router(camera_pool))
    application.include_router(create_studio25d_media_router(cameras, pool=camera_pool))
    # Live camera view: authoritative camera pose + avatar motion for static/camera_avatar_live.html.
    from modules.camera_view_routes import create_camera_view_router
    application.include_router(create_camera_view_router(cameras))
    # Real cameras and microphones: listener addresses for phones/pro cameras, and the host's audio inputs.
    from modules.live_source_routes import create_live_source_router
    application.include_router(create_live_source_router(cameras))
    from modules.studio25d_voxel_props import create_voxel_placement_router
    application.include_router(create_voxel_placement_router(DATA_DIR))
    # Every program/preview change, from any route, reaches the stage pages.
    from modules.camera_broadcast import CameraBroadcastBridge
    camera_broadcast = CameraBroadcastBridge(cameras, hub)
    camera_broadcast.start()
    application.state.camera_broadcast = camera_broadcast

    from modules.pubworld_stage.manifest_store import ManifestStore
    from modules.pubworld_stage.stage_service import StageService
    from modules.pubworld_stage.routes import create_stage_router
    stage_store = ManifestStore(DATA_DIR / "pubworld" / "scenes")
    stage_service = StageService(stage_store)
    application.state.stage_service = stage_service
    application.include_router(create_stage_router(stage_service))

    from modules.rust_camera_runtime import RustCameraRuntime
    from modules.rust_camera_routes import create_rust_camera_router
    rust_camera_runtime = RustCameraRuntime(cameras)
    application.state.rust_camera_runtime = rust_camera_runtime
    application.include_router(create_rust_camera_router(rust_camera_runtime))
    try:
        await rust_camera_runtime.start()
        if rust_camera_runtime.enabled:
            logger.info("[6a] Authenticated Rust camera Stage-1 control connected")
        else:
            logger.info("[6a] Rust camera Stage-1 source ready but transport disabled (set PUBCAST_ENABLE_RUST_CAMERA_CONTROL=1)")
    except Exception as exc:
        logger.warning("[6a] Rust camera Stage-1 transport unavailable: %s", exc)

    # Supplemental camera operator; an optional subsystem must not prevent the
    # existing human-operated studio from starting.
    try:
        from modules.camera_cadet_runtime import CameraCadetRuntime, create_camera_cadet_router
        camera_cadet = CameraCadetRuntime(cameras, stage_service, rust_camera_runtime)
        application.state.camera_cadet = camera_cadet
        application.include_router(create_camera_cadet_router(camera_cadet))
        camera_cadet.start()
    except Exception:
        logger.exception("Camera Cadet unavailable; canonical cameras and switcher remain active")

    from modules.performance.avatar_adapter import AvatarPerformanceAdapter
    avatar_performance_adapter = AvatarPerformanceAdapter()
    application.state.avatar_performance_adapter = avatar_performance_adapter
    if performer_manager is not None:
        from modules.performance.routes import create_performance_router
        application.include_router(create_performance_router(avatar_performance_adapter, performer_manager))

    logger.info(
        "[6/12] Cameras (%d) + Recording (%d profiles) + Switcher + 2.5D Stage + Avatar adapter ready",
        len(cameras.list_sources()), len(recording.list_profiles()),
    )

    # AdvancedCameraManager is preserved as an incubating donor, not booted as a
    # second camera authority. Enable only for deliberate isolated compatibility.
    application.state.advanced_cameras = None
    if _HAS_CAMERAS_ADVANCED and os.getenv("PUBCAST_ENABLE_LEGACY_ADVANCED_CAMERA", "0") == "1":
        try:
            advanced_cameras = AdvancedCameraManager(config_path=DATA_DIR / "cameras.json")
            application.state.advanced_cameras = advanced_cameras
            logger.warning("[6b] Legacy AdvancedCameraManager explicitly enabled; canonical CameraManager remains production authority")
        except Exception as exc:
            logger.warning("[6b] Legacy AdvancedCameraManager failed: %s", exc)

    # 7. Governance
    governance = GovernanceEngine(DATA_DIR)
    from modules.guest_identity import GuestAdmission
    from modules.guest_identity_routes import create_guest_identity_router
    application.state.guest_admission = GuestAdmission(governance)
    auth_module.set_guest_admission(application.state.guest_admission)
    application.include_router(create_guest_identity_router(application.state.guest_admission, cred_store))
    application.include_router(create_governance_router(governance, hub, authority_bridge=alex_bridge, authority_store=pub_manager_authority))
    host_router = create_host_control_router(governance, hub, DATA_DIR, senders=[pubworld_private.send], roster=pubworld_private.roster)   # possession, timeout, profile, gifts, tracker log, roster
    pubworld_private.on_room_change = host_router.host.on_room_change
    pubworld_private.pending_for = host_router.host.pending_for
    application.include_router(host_router)
    global _door_log
    _door_log = host_router.host.log                      # knocks and door changes go in the tracker log beside the host's actions
    application.include_router(create_doors_router(pubworld_doors, _doors_changed))
    # Production notes (the sticky notes) and the PubCast profile they belong to. Spots come from the studio's own file.
    application.include_router(create_production_notes_router(DATA_DIR, STATIC_DIR / "world" / "note_spots.json"))
    logger.info("[7/12] Governance ready — bans, freeze, consent, waiting room")

    # 7b. PubWorld Hotspot API
    try:
        hotspot_router = create_hotspot_router(DATA_DIR)
        application.include_router(hotspot_router)
        logger.info("[7b] PubWorld hotspot API ready")
    except Exception as exc:
        logger.warning("[7b] PubWorld hotspot API failed: %s", exc)

    # 7c. NEW: Structured Production Logging
    try:
        production_log = init_production_log(DATA_DIR / "logs")
        emit("startup", "boot_start", {"version": "5.5"})
        application.include_router(structured_log_routes.router)
        logger.info("[7c] Structured production logging ready")
    except Exception as exc:
        logger.warning("[7c] Structured logging failed: %s", exc)

    # 7d. NEW: Timeline Automation System
    try:
        timeline_routes.init_timeline_system(DATA_DIR)
        timeline_player = timeline_routes.player
        application.include_router(timeline_routes.router)
        logger.info("[7d] Timeline automation ready")
    except Exception as exc:
        logger.warning("[7d] Timeline system failed: %s", exc)

    # 7e. NEW: Waiting Room / Airlock
    try:
        waiting_room_manager = governance_waiting_room.init_waiting_room(auto_approve=False)
        application.include_router(governance_waiting_room.create_full_host_waiting_room_router(governance))
        logger.info("[7e] Waiting room / airlock ready")
    except Exception as exc:
        logger.warning("[7e] Waiting room failed: %s", exc)

    # 7e2. Chat room system — role-gated rooms + private messaging with request/accept/decline
    if _HAS_CHAT_ROOMS:
        try:
            from modules.route_security import current_identity
            chat_router = create_chat_router(hub, current_identity)
            application.include_router(chat_router)
            install_chat_websocket(application, hub, current_identity)
            logger.info(
                "[7e2] Chat rooms ready — %d rooms, 6 roles, DM bypass: host/security/mod "
                "| /api/chat/rooms  /ws/chat/{room_id}  /api/chat/dm/request",
                len(__import__('modules.chat_rooms', fromlist=['ROOM_REGISTRY']).ROOM_REGISTRY),
            )
        except Exception as exc:
            logger.warning("[7e2] Chat rooms failed: %s", exc)

    # 7f. NEW: Hotspot Trigger System
    try:
        hotspot_manager = hotspot_system.init_hotspot_system(DATA_DIR)
        application.include_router(hotspot_system.router)
        # Register default handlers
        hotspot_manager.register_handler("transition", hotspot_system.default_transition_handler)
        hotspot_manager.register_handler("animation", hotspot_system.default_animation_handler)
        hotspot_manager.register_handler("custom", hotspot_system.default_custom_handler)
        logger.info("[7f] Hotspot system ready — %d rooms", len(hotspot_manager._rooms))
    except Exception as exc:
        logger.warning("[7f] Hotspot system failed: %s", exc)

    # 7g. NEW: Recording Pipeline Routes
    try:
        application.include_router(recording_pipeline_routes.create_recording_pipeline_router(include_marker_route=False))
        logger.info("[7g] Recording pipeline export routes ready")
    except Exception as exc:
        logger.warning("[7g] Recording pipeline routes failed: %s", exc)

    # 7g2. Audio device management + mic routes -- these routers were fully
    # built (correct /api/audio/... and /api/mic/... paths, real device
    # enumeration logic) but never wired into the app with include_router.
    try:
        application.include_router(audio_devices_module.router)
        application.include_router(mic_routes_module.router)
        logger.info("[7g2] Audio device + mic routes ready")
    except Exception as exc:
        logger.warning("[7g2] Audio device + mic routes failed: %s", exc)

    # 7g3. Bubble Stack spatial-awareness routes
    # Recovered and regression-tested in the historical line; the missing piece
    # was registration in the full host. Keep Bubble state owned by its router
    # and expose only its summary provider to Jeremy/RoomConductor.
    if _HAS_BUBBLE_STACK and bubble_routes_module is not None:
        try:
            application.include_router(bubble_routes_module.router)
            if BubbleJeremyAdapter is not None and hasattr(bubble_routes_module, "get_bubble_summary"):
                bubble_jeremy_adapter = BubbleJeremyAdapter(bubble_routes_module.get_bubble_summary)
                application.state.bubble_jeremy_adapter = bubble_jeremy_adapter
            logger.info("[7g3] Bubble Stack routes ready — /api/bubble-stack")
        except Exception as exc:
            bubble_jeremy_adapter = None
            logger.warning("[7g3] Bubble Stack route registration failed: %s", exc)
    else:
        logger.info("[7g3] Bubble Stack — not available")

    # 7h. Character/story/memory route surface
    try:
        universal_memory_system = UniversalMemorySystem(data_dir=DATA_DIR)
        for character_id in ("pete", "repeat", "sir_purfluous", "jeremy", "default"):
            universal_memory_system.get_or_create_bank(character_id)
        loaded_count = universal_memory_system.load_from_db(DATA_DIR)
        memory_ingestor = MemoryIngestor(
            DATA_DIR,
            memory_system=universal_memory_system,
            alex=alex_core_instance,
            project_id="pubcast",
        )
        memory_routes.set_memory_instance(universal_memory_system)
        personal_ai_memory_api.configure_personal_memory_api(
            data_dir=DATA_DIR,
            memory_system=universal_memory_system,
            ingestor=memory_ingestor,
        )

        class _CharacterProfileAdapter:
            def list_characters(self):
                return character_profiles.list_characters()

            def get_character(self, character_id: str):
                profile = character_profiles.get_character_profile(character_id)
                return profile.__dict__ if profile else None

        class _CharacterEngineAdapter:
            async def speak(self, character_id: str, message: str, context: Optional[Dict[str, Any]] = None):
                # Legacy character endpoint delegates to the canonical BotManager
                # and the same private transcript authority as Foresight.
                # No parallel inference shortcut may bypass profiles/memory.
                from modules.character_service import speak_to_character
                result = await speak_to_character(
                    bot_manager, hub, bot_id=character_id, message=message,
                    user_id=(context or {}).get("user_id", ""),
                    room_id=(context or {}).get("room_id", "studio"),
                )
                return result["reply"]

            def get_character_context(self, character_id: str):
                profile = character_profiles.get_character_profile(character_id)
                return profile.__dict__ if profile else {"character_id": character_id, "known": False}

        class _StoryBibleAdapter:
            def get_overview(self):
                return {
                    "themes": pubcast_story_bible.THEMES,
                    "theme_song_fragment": pubcast_story_bible.THEME_SONG_LYRICS_FRAGMENT,
                }

            def get_characters(self):
                roots = getattr(pubcast_story_bible, "CHARACTER_ROOTS", {})
                return {key: value.__dict__ for key, value in roots.items()}

            def get_beats(self):
                beats = getattr(pubcast_story_bible, "STORY_BEATS", {})
                if isinstance(beats, dict):
                    return {key: value.__dict__ if hasattr(value, "__dict__") else value for key, value in beats.items()}
                return beats

        character_routes.set_character_instances(_CharacterEngineAdapter(), _CharacterProfileAdapter())
        story_routes.set_story_instance(_StoryBibleAdapter())
        application.include_router(memory_routes.router)
        application.include_router(character_routes.router)
        application.include_router(story_routes.router)
        application.include_router(pete_enhanced_routes.router)
        application.include_router(personal_ai_memory_api.router)
        logger.info("[7h] Character/story/memory routes ready; loaded %d persisted memories", loaded_count)
    except Exception as exc:
        logger.warning("[7h] Character/story/memory routes failed: %s", exc)

    # 8. BYOK
    if _HAS_BYOK and BYOKManager is not None:
        try:
            byok_mgr = BYOKManager(DATA_DIR / "byok")
            create_byok_router(application, byok_mgr)
            bot_manager.set_byok_manager(byok_mgr)
            application.state.pubpartner_spine.set_byok_manager(byok_mgr)
            logger.info("[8/12] BYOK ready — user-supplied API keys enabled")
        except Exception as exc:
            logger.warning("[8/12] BYOK failed: %s", exc)
    else:
        logger.info("[8/12] BYOK — not available")

    # 9. ThinkingContext
    #
    # tc_mount() is not idempotent: it captures whatever is currently set as
    # application.router.lifespan_context and wraps a NEW lifespan around it,
    # then reassigns application.router.lifespan_context to that wrapper. This
    # boot sequence *is* application.router.lifespan_context (it runs on every
    # ASGI lifespan startup, once per app boot). Calling tc_mount() from inside
    # it therefore wraps this very lifespan around its own previously-installed
    # wrapper on every re-entrant boot (a second TestClient/server start on the
    # same app object, a test suite that opens more than one TestClient against
    # main.app, a process restart of the ASGI lifespan without a fresh app
    # object) — each boot nests one more layer, with no matching unwrap. The
    # chain is unbounded: enough accumulated boots against the same app
    # eventually exceed Python's recursion limit on entry/exit of the nested
    # async-context-manager chain (observed directly: RecursionError inside
    # TestClient.wait_startup on the ~500th cumulative full-suite boot).
    #
    # application.state persists on the app singleton across separate lifespan
    # executions (Starlette does not reset it between boots), so it is a valid
    # place to mark "already mounted for this app object" and skip re-wrapping
    # on every subsequent boot. This guards the call site only; it does not
    # modify thinking_context/mount.py, whose documented contract is a single
    # call at app-build time — this restores that contract without touching
    # the library.
    if _HAS_THINKING_CONTEXT and tc_mount is not None:
        if getattr(application.state, "thinking_context", None) is not None:
            logger.info("[9/12] ThinkingContext — already mounted on this app, skipping re-mount")
        else:
            try:
                adapter    = PubCastContextAdapter(hub, bot_manager)
                characters = _build_character_profiles()
                tc_mount(
                    application, adapter,
                    characters=characters,
                    snapshot_path=str(DATA_DIR / "memory_snapshot.json"),
                    startup_rooms=["studio", "green_room"],
                )
                logger.info("[9/12] ThinkingContext registered — %d characters (its wrapper lifespan "
                            "only runs on the next app start; RoomConductor [12/12] drives rooms now)", len(characters))
            except Exception as exc:
                logger.warning("[9/12] ThinkingContext failed: %s", exc)
    else:
        logger.info("[9/12] ThinkingContext — not available")

    # 10. Ethereal Avatars
    if _HAS_ETHEREAL and EtherealAvatarManager is not None:
        try:
            ethereal_mgr = EtherealAvatarManager(DATA_DIR)
            application.include_router(create_ethereal_router(ethereal_mgr))
            avatar_studio = AvatarStudioBridge(ethereal_mgr, cameras, hub)
            application.include_router(create_avatar_studio_router(avatar_studio))
            logger.info("[10/12] Ethereal Avatars ready — 57 joints, %d colors",
                        len(ethereal_mgr.get_available_colors()))
            logger.info("[10b/12] Avatar Studio bridge ready")
        except Exception as exc:
            logger.warning("[10/12] Ethereal Avatars failed: %s", exc)
    else:
        logger.info("[10/12] Ethereal Avatars — not available")

    # 11. EVO Protocol — Switchblade + VDI + E-Pete
    if _HAS_EVO and EVOOrchestrator is not None:
        try:
            from modules.evo_host import EVOInferenceBackend
            evo_orchestrator = EVOOrchestrator(
                active_character="pete",
                llm_backend=EVOInferenceBackend(inference),
            )
            # Start the owned worker. Render/camera attachments remain explicit;
            # construction alone must not be reported as an active runtime.
            await evo_orchestrator.start(engine_node=None, camera_manager=None)
            # DECISION-2026-12-01-VDI-CHAT (see the chat callback wiring in step 5)
            if _vdichat.enabled():
                evo_orchestrator.attach_chat_input(_vdichat.get_input(), _vdichat.weight())
            application.state.evo_orchestrator = evo_orchestrator
            logger.info("[11/12] EVO worker started; render/camera attachments are not configured")
        except Exception as exc:
            logger.warning("[11/12] EVO Protocol failed: %s", exc)
    else:
        logger.info("[11/12] EVO Protocol — not available")

    # 12. Vault
    if _HAS_VAULT and PubCastVault is not None:
        try:
            vault = PubCastVault(DATA_DIR / "vault")
            application.include_router(create_vault_router(vault))
            logger.info("[12/12] Vault ready — OS-level protection active")
        except Exception as exc:
            logger.warning("[12/12] Vault failed: %s", exc)
    else:
        logger.info("[12/12] Vault — not available")

    logger.info("[12b] Doctor — %s", "ready" if _HAS_DOCTOR else "not available")

    # 12c. Key recovery — vault key backup and passphrase recovery path
    if _HAS_KEY_RECOVERY:
        try:
            key_recovery = KeyRecovery(DATA_DIR / "vault")
            application.state.key_recovery = key_recovery
            logger.info("[12c] Key recovery ready — vault backup path available")
        except Exception as exc:
            logger.warning("[12c] Key recovery failed: %s", exc)

    # — New subsystems boot —

    # PubWorld router — live production state broadcast to map/world clients
    if _HAS_PUBWORLD_ROUTER and _pubworld_router:
        try:
            if configure_pubworld_state_provider is not None:
                configure_pubworld_state_provider(hub.get_production_state)
            application.include_router(_pubworld_router)
            logger.info("[13] PubWorld router ready — /pubworld/ws live broadcast")
        except Exception as exc:
            logger.warning("[13] PubWorld router failed: %s", exc)

    # Surface manager — placeable media screens in rooms
    if _HAS_SURFACES:
        try:
            surface_manager = SurfaceManager(DATA_DIR)
            logger.info("[14] Surface manager ready")
        except Exception as exc:
            logger.warning("[14] Surface manager failed: %s", exc)

    # Conversation orchestrator — multi-agent turn coordination
    if _HAS_ORCHESTRATOR:
        try:
            conv_orchestrator = ConversationOrchestrator()
            logger.info("[15] ConversationOrchestrator ready")
        except Exception as exc:
            logger.warning("[15] ConversationOrchestrator failed: %s", exc)

    # 15b. Room conductor — Jeremy Cricket conversation orchestra (memory, whisper, conduct)
    if _HAS_ROOM_CONDUCTOR:
        try:
            _room_conductor = await create_room_conductor(
                memory_system    = universal_memory_system,
                bot_manager      = bot_manager,
                hub              = hub,
                adapter_registry = {},   # adapters wired in when inference is live
                cricket_keeper   = cricket_keeper,
                system_memory    = system_memory,
            )
            if _HAS_BUBBLE_STACK and bubble_routes_module is not None and hasattr(bubble_routes_module, "get_bubble_summary"):
                _room_conductor.set_bubble_summary_provider(bubble_routes_module.get_bubble_summary)
            application.state.room_conductor = _room_conductor
            for room in sorted({room for cfg in bot_manager.list_configs() for room in cfg.rooms}):
                await _room_conductor.watch_room(room)
            logger.info("[15b] RoomConductor (Jeremy Cricket) ready — conducting conversations")
        except Exception as exc:
            logger.warning("[15b] RoomConductor failed: %s", exc)

    # Voxel stack — asset manager + LLM generator + studio integration
    if _HAS_VOXEL:
        try:
            voxel_library_path = _ensure_default_voxel_asset_library(DATA_DIR)
            voxel_asset_manager = VoxelAssetManager(library_path=voxel_library_path)
            logger.info("[16] Voxel asset manager ready — %d assets catalogued",
                        len(voxel_asset_manager.get_all_assets()))
        except Exception as exc:
            logger.warning("[16] Voxel stack failed: %s", exc)

    # Twin-engine connection — V3 Windows SHM -> TCP -> filesystem fallback
    if _HAS_BRIDGE:
        try:
            voxel_bridge = VoxelBridge(DATA_DIR)
            if voxel_asset_manager is not None and hasattr(voxel_asset_manager, "config"):
                voxel_asset_manager.config["bridge"] = voxel_bridge
            bridge_status = (
                voxel_bridge.status()
                if hasattr(voxel_bridge, "status") and callable(voxel_bridge.status)
                else getattr(voxel_bridge, "status", "available")
            )
            # Do not connect here. PeteEnhanced activates the shared bridge when
            # available; TwinEngineService connects it otherwise. This prevents
            # three independent connect() calls against one transport.
            logger.info("[17] Voxel bridge constructed — activation deferred to runtime owner (%s)", bridge_status)
        except Exception as exc:
            logger.warning("[17] Voxel bridge not connected (renderer not running): %s", exc)

    # e-PETE — internal twin-engine diagnostics/orchestration.
    # Historical Horizon wiring placed this *after* the real VoxelBridge exists.
    # motion_system is intentionally empty here: PeteEnhanced currently stores the
    # reference for compatibility but does not consume it. Do not replace this with
    # a fake motion runtime just to make the constructor look complete.
    if _HAS_PETE_ENHANCED and PeteEnhanced is not None and voxel_bridge is not None:
        try:
            candidate_pete = PeteEnhanced(
                hub=hub,
                bridge=voxel_bridge,
                motion_system={},
                data_dir=DATA_DIR,
                owns_bridge=False,
            )
            pete_ready = await candidate_pete.initialize_twin_engine_system()
            if pete_ready:
                pete_enhanced = candidate_pete
                pete_enhanced_routes.set_pete_enhanced_instance(pete_enhanced)
                application.state.pete_enhanced = pete_enhanced
                logger.info(
                    "[17a] e-PETE diagnostics active — mode=%s activation=%s",
                    pete_enhanced.get_runtime_component_status().get("runtime_mode"),
                    pete_enhanced.get_runtime_component_status().get("runtime_activation"),
                )
            else:
                pete_enhanced = None
                application.state.pete_enhanced = None
                logger.warning("[17a] e-PETE diagnostics unavailable — bridge/runtime activation failed")
        except Exception as exc:
            pete_enhanced = None
            application.state.pete_enhanced = None
            logger.warning("[17a] e-PETE guarded initialization failed: %s", exc)
    else:
        application.state.pete_enhanced = None
        logger.info("[17a] e-PETE — not available or bridge missing")

    # Twin engine service — proper mount with camera state + /api/twin/* routes
    if _HAS_TWIN_ENGINE:
        try:
            _twin = await mount_twin_engine(app, bridge=voxel_bridge, camera_manager=cameras)
            install_twin_engine_routes(app)
            logger.info(
                "[17b] Twin engine service mounted — mode=%s  /api/twin/status ready",
                _twin.mode.value,
            )
        except Exception as exc:
            logger.warning("[17b] Twin engine service failed to mount: %s", exc)

    # Camera boxer — tiered resource donation, driven by real bridge stress
    if _HAS_CAMERA_BOXER:
        try:
            _boxer = CameraBoxer(bridge=voxel_bridge)
            _boxer.start()
            install_camera_boxer_routes(app, _boxer)
            app.state.camera_boxer = _boxer
            logger.info(
                "[17c] Camera boxer ready — "
                "T1≥65%% T2≥80%% T3≥92%% | audio always protected | /api/boxer/status"
            )
        except Exception as exc:
            logger.warning("[17c] Camera boxer failed to start: %s", exc)

    # Local speech assets are explicit installs; configured does not mean loaded.
    if _HAS_STT:
        try:
            stt_engine = STTEngine(
                model_size   = os.getenv("PUBCAST_STT_MODEL", "tiny.en"),
                device       = os.getenv("PUBCAST_STT_DEVICE", "auto"),
                compute_type = os.getenv("PUBCAST_STT_COMPUTE", "auto"),
                data_dir     = DATA_DIR,
            )
            app.state.stt_engine = stt_engine
            logger.info(
                "[17d] STT configured — Whisper %s on %s; availability at /api/stt/status",
                stt_engine.model_size, stt_engine.device,
            )
        except Exception as exc:
            logger.warning("[17d] STT engine failed: %s", exc)

    # Local neural/system voice provider; no automatic download or GPU load.
    if _HAS_TTS_ENGINE:
        try:
            tts_engine = TTSEngine(data_dir=DATA_DIR)
            app.state.tts_engine = tts_engine
            voices = tts_engine.list_voices()
            logger.info(
                "[17e] TTS configured — %d local voice choice(s); availability at /api/tts/status",
                len(voices),
            )
            if voices:
                logger.info("[17e] Character voices: %s", list(voices.keys()))
        except Exception as exc:
            logger.warning("[17e] TTS engine failed: %s", exc)

    # Studio control — Iron Core preflight, audio matrix, dead man's switch
    if _HAS_STUDIO_CONTROL:
        try:
            # Prefer the real internal e-PETE orchestrator when available.
            # StudioControl's Pete hooks are advisory and remain safe with the
            # local shim if e-PETE could not activate.
            studio_pete = pete_enhanced if pete_enhanced is not None else _StudioPeteShim()
            studio_control = StudioControl(hub=hub, pete=studio_pete, data_dir=DATA_DIR)
            if _HAS_VOXEL and voxel_asset_manager is not None:
                try:
                    voxel_studio = VoxelStudioIntegration(
                        asset_manager=voxel_asset_manager,
                        studio_control=studio_control,
                        pete=pete_enhanced,
                    )
                    voxel_hooks_active = await voxel_studio.register_preflight_hooks()
                    if voxel_hooks_active:
                        logger.info("[18a] Native voxel preflight and Scene-on-Roll active")
                    else:
                        logger.info("[18a] Voxel manager present; native preflight and Scene-on-Roll inactive")
                except Exception as exc:
                    logger.warning("[18a] Voxel studio integration failed: %s", exc)
            studio_ws_handler = StudioWebSocketHandler(
                studio_control=studio_control,
            )
            logger.info("[18] Studio Control ready — preflight + audio matrix active")
        except Exception as exc:
            logger.warning("[18] Studio Control failed: %s", exc)

    # Unity bridge — Unity — PubCast hub WebSocket
    if _HAS_UNITY_BRIDGE:
        try:
            unity_bridge = UnityBridge(hub=hub)
            logger.info("[19] Unity bridge ready — /unity/ws")
        except Exception as exc:
            logger.warning("[19] Unity bridge failed: %s", exc)

    # MoCap integration — live motion capture streaming
    if _HAS_MOCAP:
        try:
            mocap = MocapIntegration(hub=hub, pete=pete_enhanced)
            logger.info("[20] MoCap transport ready — Hub broadcast active; optional avatar/render/record hooks report their own capability state")
        except Exception as exc:
            logger.warning("[20] MoCap integration failed: %s", exc)

    elapsed = time.time() - t0
    logger.info("— PubCast AI v5.5 ready in %.1fs —", elapsed)
    logger.info("    http://%s:%d/",                                       settings.host, settings.port)
    logger.info("    Stage:         /static/stage.html")
    logger.info("    Panoramic:     /static/stage_panoramic.html")
    logger.info("    Control Room:  /static/control_room.html")
    logger.info("    Studio Ctrl:   /studio-control")
    logger.info("    World:         /static/world.html")
    logger.info("    PubWorld Stage:/pubworld-stage")
    logger.info("    Builder:       /builder")
    logger.info("    Map:           /static/map.html")
    logger.info("    Dressing:      /dressing")
    logger.info("    Launch:        /launch")
    logger.info("    Bar:           /bar")
    logger.info("    Gallery:       /gallery")
    logger.info("    Analytics:     /analytics")
    logger.info("    Health:        /health")
    logger.info("    Doctor:        /static/doctor.html  |  /api/doctor")
    logger.info("    Lighting Lab:  /static/pubcast_lighting_explorer.html")
    logger.info("    Voxel API:     /api/voxel/assets  |  /api/voxel/generate")
    logger.info("    Studio API:    /api/studio/status  |  /api/studio/preflight")
    logger.info("    Unity WS:      /unity/ws/{client_id}")
    logger.info("    Studio WS:     /studio/ws")

    # — NEW: Wire event handlers —
    
    # Timeline event handlers
    if timeline_player:
        try:
            # Camera switches
            async def handle_timeline_camera(params):
                requested = params.get('to') or params.get('cam') or 'wide_shot'
                to_cam = {'wide': 'wide_shot', 'medium': 'medium_shot', 'close': 'close_up'}.get(requested, requested)
                transition = params.get('transition', 'cut')
                if not cameras or not cameras.set_program_source(to_cam):
                    raise ValueError(f"Unavailable timeline camera: {to_cam}")
                if production_log:
                    emit("timeline", "camera_switch", {"to": to_cam, "transition": transition})

            # Lighting changes
            async def handle_timeline_lighting(params):
                preset = params.get('preset')
                if lighting_engine and preset:
                    # Use correct method: set_preset
                    lighting_engine.set_preset(preset)
                if production_log:
                    emit("timeline", "lighting_change", {"preset": preset})
            
            # Bot chat
            async def handle_timeline_chat(params):
                user = params.get('user', '')
                text = params.get('text', '')
                room = params.get('room', 'studio')  # Default room for timeline events
                if hub and user and text:
                    # Use correct Hub method: post_chat_message(room, user_id, text)
                    await hub.post_chat_message(room, user, text)
                if production_log:
                    emit("timeline", "bot_chat", {"user": user, "room": room})
            
            # Recording control. The timeline owns exactly one take at a time and only ever
            # stops that take, so an operator's own session is never touched by a stop cue.
            timeline_take = None

            async def handle_timeline_record(params):
                nonlocal timeline_take
                action = params.get("action")
                if action == "start":
                    if timeline_take and recording.get_session(timeline_take).state.value in {"active", "paused", "countdown"}:
                        raise ValueError("Timeline already has an active recording")
                    program = cameras.get_program_source()
                    session = recording.start_session(
                        session_id=None,
                        sources=params.get("sources", [program.source_id] if program else []),
                        profile_id=params.get("profile_id", "broadcast_mp4"),
                        operator="timeline_automation", preset=params.get("preset"),
                        countdown_seconds=0,
                    )
                    timeline_take = session.session_id
                    try:
                        paths = await production_router.begin_take(session)
                        if len(paths) != len(session.sources):
                            raise RuntimeError("Timeline could not start every requested encoder")
                    except BaseException:
                        try:
                            await production_router.end_take(timeline_take)
                        except Exception:
                            logger.exception("Timeline take %s could not be closed after a failed start", timeline_take)
                        raise
                elif action == "stop":
                    if not timeline_take:
                        raise ValueError("Timeline has no recording to stop")
                    _session, artifacts, warnings = await production_router.end_take(timeline_take)
                    if warnings:
                        raise RuntimeError("Timeline recording has capture problems: " + "; ".join(warnings))
                    if not artifacts:
                        raise RuntimeError("Timeline recording produced no media")
                else:
                    raise ValueError("Unknown timeline recording action")
                if production_log:
                    emit("timeline", "recording_" + action, {"session_id": timeline_take})

            register_timeline_handler(EventType.CAMERA, handle_timeline_camera)
            register_timeline_handler(EventType.LIGHTING, handle_timeline_lighting)
            register_timeline_handler(EventType.CHAT, handle_timeline_chat)
            register_timeline_handler(EventType.RECORD, handle_timeline_record)
            
            logger.info("[INIT] Timeline event handlers registered")
        except Exception as exc:
            logger.warning("[INIT] Timeline handler registration failed: %s", exc)
    
    # Hotspot event handlers
    if hotspot_manager and hub:
        try:
            # Override default transition handler with hub broadcast
            async def handle_hotspot_transition(action, user_id, hotspot_id, room):
                destination = action.get("destination", "unknown")
                spawn_point = action.get("spawnPoint", "default")
                
                await hub.broadcast_system_event({
                    "type": "transition",
                    "user_id": user_id,
                    "from_room": room,
                    "to_room": destination,
                    "spawn_point": spawn_point,
                })
                
                if production_log:
                    emit("hotspots", "transition", {
                        "user_id": user_id,
                        "from": room,
                        "to": destination,
                    })
                
                return {"transitioned": True, "destination": destination}
            
            hotspot_manager.register_handler("transition", handle_hotspot_transition)
            logger.info("[INIT] Hotspot event handlers registered")
        except Exception as exc:
            logger.warning("[INIT] Hotspot handler registration failed: %s", exc)
    
    # Camera switch logging
    if cameras and production_log:
        try:
            original_set_program = cameras.set_program_source
            def logged_set_program(source_id: str, **how) -> bool:
                from_cam = cameras.get_program_source()
                result = original_set_program(source_id, **how)
                emit("cameras", "switch", {"from": from_cam.source_id if from_cam else "unknown", "to": source_id})
                return result
            cameras.set_program_source = logged_set_program
            logger.info("[INIT] Camera logging enabled")
        except Exception as exc:
            logger.warning("[INIT] Camera logging failed: %s", exc)
    
    if production_log:
        emit("startup", "boot_complete", {"duration_ms": int((time.time() - t0) * 1000)})

    # — Test/introspection aliases —
    # The startup test suite (tests/test_01_startup.py through test_06_regression.py)
    # checks service readiness via short module-level aliases and via
    # application.state, rather than the full internal names above. Expose
    # both so that contract holds without renaming the internal globals
    # everything else in this file already depends on.
    global bot_mgr, cam, rec, room_mgr, studio_ctrl, voxel_asset_mgr, unity_bridge_mgr
    global performer_mgr
    bot_mgr = bot_manager
    cam = cameras
    rec = recording
    room_mgr = room_manager
    studio_ctrl = studio_control
    voxel_asset_mgr = voxel_asset_manager
    unity_bridge_mgr = unity_bridge
    performer_mgr = performer_manager
    application.state.hub = hub
    application.state.data_dir = DATA_DIR
    application.state._pubcast_lifespan_users = 1

    yield
    application.state._pubcast_lifespan_users = 0

    # — Shutdown —
    logger.info("— PubCast AI shutting down —")
    if timeline_player is not None:
        await timeline_player.stop()
    if mocap is not None:
        await mocap.stop_stream()
    await _finish_recordings_at_shutdown(application)
    for _speech in (stt_engine, tts_engine):
        if _speech is not None:
            await _speech.close()
    _camera_broadcast = getattr(application.state, "camera_broadcast", None)
    if _camera_broadcast is not None:
        await _camera_broadcast.stop()
    # Stop only processes started through this authenticated host boundary.
    _stop_shells = getattr(application.state, "foresight_stop_sessions", None)
    if callable(_stop_shells):
        await _stop_shells()
    if choreo_controller and hasattr(choreo_controller, "stop"):
        try:
            await choreo_controller.stop()
        except Exception:
            pass
    if evo_orchestrator and hasattr(evo_orchestrator, "stop"):
        try:
            await evo_orchestrator.stop()
        except Exception:
            pass
    await application.state.pubpartner_local_ollama.stop()
    await application.state.pubpartner_connector.stop()
    # Save Alex's vessel state before the rest of the host closes. Never raises.
    stop_memory(application.state.pubpartner_vessel, DATA_DIR)
    if pete_enhanced and hasattr(pete_enhanced, "shutdown_twin_engine_system"):
        try:
            await pete_enhanced.shutdown_twin_engine_system()
        except Exception:
            logger.debug("e-PETE shutdown failed", exc_info=True)
    camera_cadet = getattr(application.state, "camera_cadet", None)
    if camera_cadet is not None:
        await camera_cadet.stop()
    rust_camera_runtime = getattr(application.state, "rust_camera_runtime", None)
    camera_pool = getattr(application.state, "camera_pool", None)
    if camera_pool is not None:
        camera_pool.close()
    if rust_camera_runtime is not None:
        try:
            await rust_camera_runtime.stop()
        except Exception:
            logger.debug("RustCameraRuntime shutdown failed", exc_info=True)
    twin_engine_runtime = getattr(application.state, "twin_engine", None)
    if twin_engine_runtime is not None and hasattr(twin_engine_runtime, "shutdown"):
        try:
            await twin_engine_runtime.shutdown()
        except Exception:
            logger.debug("TwinEngineService shutdown failed", exc_info=True)
    if vault and hasattr(vault, "shutdown"):
        vault.shutdown()
    if _room_conductor and hasattr(_room_conductor, "shutdown"):
        try:
            await _room_conductor.shutdown()
        except Exception:
            logger.debug("RoomConductor shutdown failed", exc_info=True)
    if system_memory and hasattr(system_memory, "close"):
        try:
            await system_memory.close()
        except Exception:
            logger.debug("SystemMemory shutdown failed", exc_info=True)
    if bot_manager is not None:
        await bot_manager.shutdown()
    if cricket_keeper and hasattr(cricket_keeper, "close_all"):
        await cricket_keeper.close_all()
    if blackbox_witness is not None:
        await blackbox_witness.stop_chat_replay()
        blackbox_witness.close()
    # Last: let the data folder go only after every writer above has stopped.
    application.state.data_folder_lock.release()
    logger.info("— PubCast AI stopped —")


# —
# Application
# —

app = FastAPI(
    title="PubCast AI",
    version="5.5.0",
    description="Collaborative AI-Infused Virtual Production — Rear View Foresight LLC",
    lifespan=lifespan,
)

_cors_origins, _cors_credentials = _resolve_cors_origins()
app.add_middleware(CORSMiddleware,
    allow_origins=_cors_origins, allow_credentials=_cors_credentials,
    allow_methods=["*"], allow_headers=["*"])
app.add_middleware(SlateOverlayMiddleware)
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(BodySizeLimitMiddleware)
from modules.unicode_guard import UnicodeGuardMiddleware  # noqa: E402
app.add_middleware(UnicodeGuardMiddleware)
from modules.control_plane_guard import ControlPlaneGuardMiddleware  # noqa: E402
app.add_middleware(ControlPlaneGuardMiddleware)
from modules.guest_session_guard import GuestSessionGuardMiddleware  # noqa: E402
app.add_middleware(GuestSessionGuardMiddleware)
app.mount("/2i-assets", StaticFiles(directory=str(Path(__file__).resolve().parent / "2i" / "2i-assets")), name="writers-room-assets")

if STATIC_DIR.exists() and any(STATIC_DIR.iterdir()):
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
# ASSETS_DIR is created at startup. Mount it even when initially empty, or a
# newly uploaded VTR clip cannot be played until the next server restart.
app.mount("/assets", StaticFiles(directory=str(ASSETS_DIR)), name="assets")

# Conversation Ownership is a separate transcript/archive authority. It is
# intentionally mounted outside the 2i manuscript and PubPartner memory seams.
from modules.conversation_routes import create_conversation_router
app.include_router(create_conversation_router(DATA_DIR))

# Foresight is the unified same-origin entry point for characters and distinct
# optional 2i utilities. It calls the authoritative managers; no copies.
from modules.foresight_gateway import create_foresight_gateway
app.include_router(create_foresight_gateway(lambda: bot_manager, lambda: hub))
# The authenticated local formats, workspace, and host tooling all belong to
# this Reach/Foresight process. They are not independent servers.
from modules.foresight_file_formats import create_file_format_router
from modules.foresight_workspace import create_workspace_router
from modules.foresight_host_tools import create_host_tools_router
app.include_router(create_file_format_router())
app.include_router(create_workspace_router(DATA_DIR))
_foresight_host_tools = create_host_tools_router(DATA_DIR)
app.include_router(_foresight_host_tools)

# Imported avatars: any GLB/glTF/OBJ/FBX, converted in the browser, stored as a
# canonical-height GLB. The server re-measures every upload (modules/avatar_imports.py).
from modules.avatar_imports import create_avatar_import_router  # noqa: E402
_avatar_imports = create_avatar_import_router(DATA_DIR)
app.include_router(_avatar_imports)
# A picture in, an editable rigged avatar out (modules/avatar_likeness/routes.py). Needs requirements-avatar.txt; without it the
# routes answer 503 with the install line and the rest of the host is unaffected. Nothing is downloaded at startup.
from modules.avatar_likeness.routes import create_avatar_likeness_router  # noqa: E402
app.include_router(create_avatar_likeness_router(DATA_DIR, _avatar_imports.store))
# Bella Faux Pas Studio progress (room, spot, who you walk as, your avatars, size tuning), per owner on this host.
from modules.studio_progress import create_studio_progress_router  # noqa: E402
app.include_router(create_studio_progress_router(DATA_DIR))
# Liar's Dice at the Vortex Bar booth: server-side game, one per signed-in person (modules/liars_dice.py).
from modules.liars_dice_api import create_liars_dice_router  # noqa: E402
app.include_router(create_liars_dice_router(DATA_DIR))
from modules.keymap_store import create_keymap_router  # noqa: E402
app.include_router(create_keymap_router(DATA_DIR))          # per-person key assignments (static/keymap.js)
from modules.camera_moves import create_camera_moves_router  # noqa: E402
app.include_router(create_camera_moves_router(DATA_DIR))    # saved, repeatable camera moves (static/camera_rig.js)
from modules.counter_layout import create_counter_layout_router  # noqa: E402
app.include_router(create_counter_layout_router(DATA_DIR))
# New PubPartner cartridges (pubpartner/cartridge.py init_cartridge), each registered as a friend; never the Alex vessel.
from modules.pubpartner_cartridges import create_pubpartner_cartridge_router  # noqa: E402
app.include_router(create_pubpartner_cartridge_router(DATA_DIR))
app.state.foresight_stop_sessions = _foresight_host_tools.stop_owned_sessions



# —
# Routes
# —

@app.get("/")
async def root():
    for candidate in [STATIC_DIR / "index.html", STATIC_DIR / "waiting_room.html"]:
        if candidate.exists():
            return FileResponse(candidate)
    return {"message": "PubCast AI v5.5", "health": "/health", "doctor": "/api/doctor"}


@app.get("/airlock")
async def serve_airlock():
    """Serve the waiting room / airlock UI."""
    airlock_path = STATIC_DIR / "waiting_room.html"
    if airlock_path.exists():
        return FileResponse(airlock_path)
    return {"error": "Airlock UI not found", "expected": str(airlock_path)}


@app.get("/health")
async def health():
    return {
        "status": "ok", "version": "5.5.0",
        "systems": {
            "hub":                hub is not None,
            "rooms":              len(room_manager.list_rooms()) if room_manager else 0,
            "bots":               len(bot_manager.list_configs()) if bot_manager else 0,
            "inference":          inference.status() if inference else None,
            "cameras":            len(cameras.list_sources()) if cameras else 0,
            "recording_profiles": len(recording.list_profiles()) if recording else 0,
            "governance":         governance is not None,
            "performance":        performance_manager is not None,
            "choreography":       choreo_controller is not None,
            "lighting":           lighting_engine is not None,
            "cricket":            cricket_keeper is not None,
            "byok":               byok_mgr is not None,
            "thinking_context":   _HAS_THINKING_CONTEXT,
            "ethereal":           _HAS_ETHEREAL and ethereal_mgr is not None,
            "evo":                _HAS_EVO and evo_orchestrator is not None,
            "vault":              _HAS_VAULT and vault is not None,
            "doctor":             _HAS_DOCTOR,
            # New subsystems
            "pubworld_router":    _HAS_PUBWORLD_ROUTER,
            "surfaces":           surface_manager is not None,
            "voxel":              voxel_asset_manager is not None,
            "voxel_bridge":       voxel_bridge is not None,
            "studio_control":     studio_control is not None,
            "unity_bridge":       unity_bridge is not None,
            "mocap":              mocap is not None,
            "orchestrator":       conv_orchestrator is not None,
            "room_conductor":     getattr(app.state, "room_conductor", None) is not None,
            "chat_rooms":         _HAS_CHAT_ROOMS,
            "recording":          recording is not None,
            "stt":                bool(stt_engine and stt_engine.status()["available"]),
            "tts":                bool(tts_engine and tts_engine.status()["available"]),
            # NEW: v5.5 Integration systems
            "production_log":     production_log is not None,
            "timeline":           timeline_player is not None,
            "waiting_room":       waiting_room_manager is not None,
            "hotspot_system":     hotspot_manager is not None,
        },
    }


@app.get("/api/state/production")
async def get_production_state():
    return hub.get_production_state() if hub else {}


@app.post("/api/state/production")
async def update_production_state(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    if not hub:
        raise HTTPException(503, "Hub not initialized")
    body = await _json_dict(request)
    from pydantic import ValidationError
    try:
        updated = hub.update_production_state(body)
    except ValidationError:
        raise HTTPException(422, "Invalid production state fields")
    await hub.broadcast_system_event({"type": "production_state", "payload": updated})
    # Also push to PubWorld map clients
    if _HAS_PUBWORLD_ROUTER and push_production_state_to_pubworld:
        await push_production_state_to_pubworld(updated)
    return updated


@app.get("/api/state/user")
async def get_user_state(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
    """Return persisted display name / avatar colour for the requesting client."""
    client_id = bound_actor(request=request, identity=identity, explicit_value=request.headers.get("X-Client-Id"), field_name="X-Client-Id", allow_privileged_override=False)
    user_file  = DATA_DIR / "users" / f"{storage_key(client_id)}.json"
    if user_file.exists():
        try:
            payload = read_json(user_file)
            if alex_little_one_enabled():
                from modules.alex_little_one.care_profile import normalize_care_profile
                payload["care_profile"] = normalize_care_profile(payload.get("care_profile"))
            else:
                payload.pop("care_profile", None)
            return payload
        except Exception as exc:
            logger.warning("user state read failed for %s: %s", client_id, exc)
    payload = {"user_id": client_id, "display_name": "", "avatar_color": "#00e0ff", "badge": ""}
    if alex_little_one_enabled():
        from modules.alex_little_one.care_profile import DEFAULT_CARE_PROFILE
        payload["care_profile"] = dict(DEFAULT_CARE_PROFILE)
    return payload


@app.post("/api/state/user")
async def set_user_state(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
    """Persist display name / avatar colour for the requesting client."""
    body       = await _json_dict(request)
    client_id  = bound_actor(request=request, identity=identity, explicit_value=request.headers.get("X-Client-Id"), field_name="X-Client-Id", allow_privileged_override=False)
    user_file  = DATA_DIR / "users" / f"{storage_key(client_id)}.json"
    existing = read_json(user_file) if user_file.exists() else {}
    payload = dict(existing)
    payload.update({
        "user_id":      client_id,
        "display_name": str(body.get("display_name", payload.get("display_name", "")))[:64],
        "avatar_color": str(body.get("avatar_color", payload.get("avatar_color", "#00e0ff")))[:20],
        "badge":        str(body.get("badge", payload.get("badge", "")))[:32],
    })
    if alex_little_one_enabled():
        from modules.alex_little_one.care_profile import normalize_care_profile
        if "care_profile" in body:
            payload["care_profile"] = normalize_care_profile(body.get("care_profile"), payload.get("care_profile"))
        else:
            payload["care_profile"] = normalize_care_profile(payload.get("care_profile"))
    write_json(user_file, payload)
    if hub:
        await hub.broadcast_presence_update(client_id, payload["display_name"])
    response_payload = dict(payload)
    if not alex_little_one_enabled():
        response_payload.pop("care_profile", None)
    return {"ok": True, **response_payload}


@app.post("/api/upload")
async def upload_file(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    """Bounded host upload with an atomic, non-overwriting final publication.

    A replay is public media: it is not put under /assets until the completed
    bytes have passed validation. Staging remains outside the mounted asset root.
    """
    import os
    import tempfile

    MAX_FILE_BYTES = 5 * 1024 * 1024
    # Reject declared oversized requests before multipart parsing/spooling.
    # Transfer-encoded requests still need an upstream request-body limit.
    declared = request.headers.get("content-length")
    if declared is not None:
        try:
            content_length = int(declared)
        except ValueError:
            raise HTTPException(400, "Invalid Content-Length")
        if content_length < 0 or content_length > MAX_FILE_BYTES + 256 * 1024:
            raise HTTPException(413, "Upload exceeds the 5 MB limit")

    form = None
    temporary = None
    try:
        form = await request.form(max_files=1, max_fields=1)
        upload = form.get("file")
        target = str(form.get("target", "")).strip()
        if not upload or not hasattr(upload, "filename") or not hasattr(upload, "read"):
            raise HTTPException(400, "No file provided")
        if target not in {"", "vod"}:
            raise HTTPException(400, "Unknown upload destination")
        safe_name = sanitize_filename(upload.filename or "upload") or "upload"
        if safe_name in {".", ".."}:
            raise HTTPException(400, "Invalid filename")
        extension = Path(safe_name).suffix.lower()
        if target == "vod" and extension not in {".mp4", ".webm", ".ogv"}:
            raise HTTPException(400, "Replay uploads must be MP4, WebM or Ogg video")

        dest_dir = ASSETS_DIR / "vod" if target == "vod" else DATA_DIR / "imports"
        dest_dir.mkdir(parents=True, exist_ok=True)
        # This sibling directory is not exposed by the /assets StaticFiles mount.
        # Use the same filesystem so os.link can atomically publish validated bytes.
        staging_dir = ASSETS_DIR.parent if target == "vod" else DATA_DIR
        fd, temporary_name = tempfile.mkstemp(prefix=".pubcast-upload-", dir=staging_dir)
        temporary = Path(temporary_name)
        size = 0
        with os.fdopen(fd, "wb") as out:
            while True:
                chunk = await upload.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > MAX_FILE_BYTES:
                    raise HTTPException(413, "Upload exceeds the 5 MB limit")
                out.write(chunk)
            out.flush()
            os.fsync(out.fileno())

        if not size:
            raise HTTPException(400, "Cannot upload an empty file")
        if target == "vod":
            import shutil
            import subprocess
            from starlette.concurrency import run_in_threadpool

            with temporary.open("rb") as media:
                magic = media.read(12)
            is_mp4 = extension == ".mp4" and len(magic) >= 8 and magic[4:8] == b"ftyp"
            is_webm = extension == ".webm" and magic.startswith(bytes.fromhex("1a45dfa3"))
            is_ogg = extension == ".ogv" and magic.startswith(b"OggS")
            if not (is_mp4 or is_webm or is_ogg):
                raise HTTPException(400, "Replay file content does not match its video format")
            probe = shutil.which("ffprobe")
            if not probe:
                raise HTTPException(503, "Replay validation requires FFprobe on this host")
            try:
                inspected = await run_in_threadpool(
                    subprocess.run,
                    [probe, "-v", "error", "-protocol_whitelist", "file,pipe",
                     "-select_streams", "v:0",
                     "-show_entries", "stream=codec_type,width,height:format=format_name",
                     "-of", "json", str(temporary)],
                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    timeout=10, check=False,
                )
            except subprocess.TimeoutExpired:
                raise HTTPException(422, "Replay video inspection timed out")
            except OSError:
                raise HTTPException(503, "Replay video inspection could not run")
            if inspected.returncode:
                raise HTTPException(422, "Replay video container is not readable")
            try:
                inspected_data = json.loads(inspected.stdout)
                streams = inspected_data.get("streams", [])
                formats = set(str(inspected_data["format"]["format_name"]).split(","))
                is_video = bool(streams and streams[0].get("codec_type") == "video"
                                and int(streams[0].get("width") or 0) > 0
                                and int(streams[0].get("height") or 0) > 0)
                format_ok = bool(formats.intersection(
                    {".mp4": {"mov", "mp4"}, ".webm": {"matroska", "webm"},
                     ".ogv": {"ogg"}}[extension]))
            except (TypeError, ValueError, KeyError, IndexError):
                raise HTTPException(422, "Replay video inspection returned invalid metadata")
            if not is_video or not format_ok:
                raise HTTPException(422, "Replay must contain a supported video track")

        # A link publishes the already complete file atomically, without
        # overwriting any other upload if two names collide between checks.
        for attempt in range(1000):
            dest_path = unique_child_path(dest_dir, safe_name)
            try:
                os.link(temporary, dest_path)
                break
            except FileExistsError:
                continue
            except OSError:
                raise HTTPException(503, "Storage does not support safe atomic upload publishing")
        else:
            raise HTTPException(409, "No unique upload filename could be allocated")

        logger.info("Upload received: %s — %s (target=%s)", upload.filename, dest_path, target)
        result = {"ok": True, "filename": dest_path.name, "target": target, "size": size}
        if target == "vod":
            result["asset"] = "vod/" + dest_path.name
        return result
    except HTTPException:
        raise
    except Exception:
        logger.exception("Upload failed")
        raise HTTPException(500, "Upload could not be saved")
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        if form is not None:
            await form.close()

@app.get("/api/bots")
async def list_bots(identity: Dict[str, Any] = Depends(current_identity)):
    if not bot_manager:
        return []
    configs = bot_manager.list_configs()
    if identity.get("authenticated") and identity.get("role") in {"mod", "admin", "owner"}:
        return [cfg.model_dump() for cfg in configs]
    # Ordinary participants need names/models, not private character prompts,
    # key variable names, provider settings or owner identifiers.
    return [{"bot_id": cfg.bot_id, "name": cfg.name, "provider": cfg.provider.value,
             "model": cfg.model, "rooms": list(cfg.rooms)} for cfg in configs]


@app.post("/api/bots")
async def register_bot(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    if not bot_manager:
        raise HTTPException(503, "BotManager not initialized")
    body   = await _json_dict(request)
    config = BotConfig(**body)
    bot_manager.upsert_config(config)
    return {"ok": True, "bot_id": config.bot_id}


@app.post("/api/bots/{bot_id}/chat")
async def chat_with_bot(bot_id: str, request: Request,
                        identity: Dict[str, Any] = Depends(current_identity)):
    """
    Send a message directly to a named bot and get a reply.
    This is the primary interface for talking to characters.

    Body: { "message": str, "room_id": str, "user_id": str }
    """
    if not identity.get("authenticated"):
        raise HTTPException(401, "Sign in to use private character chat")
    if not bot_manager:
        raise HTTPException(503, "BotManager not initialized")
    body = await _json_dict(request)
    message = body.get("message")
    room_id = body.get("room_id", "studio")
    user_id = bound_actor(request=request, identity=identity,
                          explicit_value=body.get("user_id"), field_name="user_id",
                          allow_privileged_override=False)

    if not message:
        raise HTTPException(400, "message is required")

    cfg = bot_manager.get_config(bot_id)
    if cfg is None:
        raise HTTPException(404, f"Bot '{bot_id}' not found")

    from modules.character_service import speak_to_character
    return await speak_to_character(bot_manager, hub, bot_id=bot_id,
                                    message=message, room_id=room_id, user_id=user_id)


@app.post("/api/bots/{bot_id}/speak")
async def bot_speak(
    bot_id: str,
    request: Request,
    identity: Dict[str, Any] = Depends(require_role("mod")),
):
    """Post text verbatim into a room as a named bot; no LLM call.

    This is a control-plane impersonation surface, so production auth uses the
    same mod boundary as bot registration/deletion. Relaxed local mode remains
    backward compatible through ``require_role``.
    """
    if not bot_manager:
        raise HTTPException(503, "BotManager not initialized")
    body = await _json_dict(request)
    room = (body.get("room") or "studio").strip()
    text = (body.get("text") or "").strip()
    if not text:
        raise HTTPException(400, "text is required")
    cfg = bot_manager.get_config(bot_id)
    if cfg is None:
        raise HTTPException(404, f"Bot '{bot_id}' not found")
    if hub is None:
        raise HTTPException(503, "Hub not initialized")
    bot_uid = bot_manager.bot_user_id(bot_id)
    await hub.post_chat_message(room, bot_uid, text)
    return {"ok": True, "bot_id": bot_id, "room": room, "text": text}


async def _requested_partner_turn(bot_id, request, identity, required):
    from modules.auth import role_gte
    if not identity.get('authenticated') or not role_gte(identity.get('role', 'guest'), 'mod'):
        raise HTTPException(403, 'Authenticated host required')
    if bot_manager is None:
        raise HTTPException(503, 'BotManager not initialized')
    body = await _json_dict(request)
    room = str(body.get('room') or 'studio').strip()
    hint = str(body.get('direction') or '').strip()
    if len(hint) > 8000:
        raise HTTPException(400, 'Direction exceeds 8000 characters')
    try:
        outcome = await bot_manager.request_turn(bot_id, room, hint,
            actor=identity['user_id'], required=required)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {'ok': outcome['state'] == 'completed', **outcome}


@app.post('/api/bots/{bot_id}/invite')
async def invite_partner(bot_id: str, request: Request, identity=Depends(current_identity)):
    return await _requested_partner_turn(bot_id, request, identity, required=False)


@app.post('/api/bots/{bot_id}/request-turn')
async def require_partner_turn(bot_id: str, request: Request, identity=Depends(current_identity)):
    # Existing /speak retains its exact-text contract. This requests generation.
    return await _requested_partner_turn(bot_id, request, identity, required=True)


@app.get('/api/bots/{bot_id}/turn-requests/{request_id}')
async def partner_turn_receipt(bot_id: str, request_id: str, identity=Depends(current_identity)):
    from modules.auth import role_gte
    if not identity.get('authenticated') or not role_gte(identity.get('role', 'guest'), 'mod'):
        raise HTTPException(403, 'Authenticated host required')
    if bot_manager is None:
        raise HTTPException(503, 'BotManager not initialized')
    item = bot_manager.turn_requests.get(request_id)
    if item is None or item['bot_id'] != bot_id:
        raise HTTPException(404, 'Turn request not found')
    return item


@app.get("/api/bots/{bot_id}/status")
async def bot_status(bot_id: str, identity: Dict[str, Any] = Depends(current_identity)):
    """Check a specific bot's config and whether it has a key configured."""
    if not bot_manager:
        raise HTTPException(503, "BotManager not initialized")
    cfg = bot_manager.get_config(bot_id)
    if cfg is None:
        raise HTTPException(404, f"Bot '{bot_id}' not found")
    has_key = bool(os.getenv(cfg.api_key_env, "").strip()) if cfg.api_key_env else False
    metadata = {"bot_id": cfg.bot_id, "name": cfg.name,
                "provider": cfg.provider.value, "model": cfg.model,
                "rooms": list(cfg.rooms)}
    # Keys and deployment variable names are privileged diagnostic information.
    if identity.get("authenticated") and identity.get("role") in {"mod", "admin", "owner"}:
        metadata.update({"has_key": has_key, "key_env": cfg.api_key_env})
    return metadata
    if bot_manager:
        bot_manager.delete_config(bot_id)
    return {"ok": True}


@app.get("/api/rooms")
async def list_rooms():
    return room_manager.to_dict() if room_manager else {"rooms": []}


@app.post("/api/inference/generate")
async def generate_text(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
    if not inference:
        raise HTTPException(503, "Inference not initialized")
    body = await _json_dict(request)
    return await inference.generate_text(
        prompt          = body.get("prompt", ""),
        temperature     = body.get("temperature", 0.7),
        max_tokens      = body.get("max_tokens", 256),
        requested_route = body.get("route", body.get("role", "auto")),
        task_type       = body.get("task_type", ""),
        user_facing     = body.get("user_facing"),
        allow_fallback  = body.get("allow_fallback"),
    )


@app.post("/api/inference/tts")
async def text_to_speech(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
    if not inference:
        raise HTTPException(503, "Inference not initialized")
    body = await _json_dict(request)
    return await inference.synthesize_speech(
        text  = body.get("text", ""),
        voice = body.get("voice", "default"),
    )


@app.get("/api/inference/status")
async def inference_status():
    """Report inference configuration and availability without turning diagnostics into a 500."""
    if not inference:
        return {
            "available": False,
            "reason": "Inference not initialized",
            "profile": None,
            "available_profiles": [],
        }
    try:
        payload = inference.status()
        payload.setdefault("available", True)
        return payload
    except Exception as exc:
        return {
            "available": False,
            "error": str(exc),
            "profile": None,
            "available_profiles": [],
        }


# Local speech keeps the existing URLs and uses the same lifespan engines.
from modules.speech_routes import create_speech_router
app.include_router(create_speech_router(lambda: stt_engine, lambda: tts_engine, DATA_DIR))


@app.get("/api/lighting/presets")
async def get_lighting_presets():
    if not lighting_engine:
        return {"available": False, "presets": []}
    presets = list_lighting_presets() if list_lighting_presets else []
    return {"available": True, "presets": presets}


@app.get("/api/lighting/active")
async def get_active_lighting():
    """Current lighting state -- what's actually live right now, not just the preset catalog."""
    if not lighting_engine:
        return {"available": False, "state": None}
    return {"available": True, "state": lighting_engine.serialize()}


@app.post("/api/lighting/apply")
async def apply_lighting_preset(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    if not lighting_engine:
        raise HTTPException(503, "Lighting engine not initialized")
    body = await _json_dict(request)
    preset = body.get("preset", "normal")
    try:
        lighting_engine.apply_preset(preset)
        # A preset can be validly applied in partial/test initialization before
        # the Hub exists. Broadcasting is supplemental; do not turn a successful
        # lighting state change into a false API failure when hub is unavailable.
        if hub is not None:
            await hub.broadcast_system_event({"type": "lighting_preset", "payload": {"preset": preset}})
        return {"ok": True, "preset": preset}
    except Exception as exc:
        raise HTTPException(400, str(exc))


@app.get("/api/evo/status")
async def evo_status():
    if not _HAS_EVO or evo_orchestrator is None:
        return {"available": False}
    try:
        s = evo_orchestrator.get_status() if hasattr(evo_orchestrator, "get_status") else {}
        return {"available": True, **s}
    except Exception as exc:
        return {"available": False, "error": str(exc)}


@app.get("/api/doctor")
async def doctor_report():
    if not _HAS_DOCTOR or _run_doctor_fn is None:
        return {"available": False, "message": "Doctor module not loaded"}
    try:
        return _run_doctor_fn(DATA_DIR)
    except Exception as exc:
        return {"available": False, "error": str(exc)}


@app.get("/api/doctor/launch-gate")
async def doctor_launch_gate():
    """Return only the launch-gate sub-report — used by doctor.html to decide
    whether to show a GO / NO-GO banner without fetching the full report."""
    if not _HAS_DOCTOR or _run_launch_gate_fn is None:
        return {"allowed": False, "reason": "Doctor module not loaded", "blocking_checks": ["doctor_module_unavailable"]}
    try:
        return _run_launch_gate_fn(DATA_DIR)
    except Exception as exc:
        return {"allowed": False, "reason": str(exc), "blocking_checks": []}


# — Choreography routes —

@app.get("/api/choreo/actions")
async def choreo_list_actions():
    """Return the full action catalogue (label, duration, category) for the UI."""
    if choreo_controller is None:
        # Degrade gracefully: return the static default table so the UI still renders
        from modules.choreography_controller import DEFAULT_ACTIONS
        return {"available": False, "actions": DEFAULT_ACTIONS}
    return {"available": True, "actions": choreo_controller.list_actions()}


@app.post("/api/choreo/start")
async def choreo_start(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    """Start a choreography sequence. Body: {room, tick_hz, avatars, steps, constraints}"""
    if choreo_controller is None:
        raise HTTPException(503, "Choreography controller not initialized")
    body = await _json_dict(request)
    room        = body.get("room", "studio")
    steps       = body.get("steps", [])
    avatars     = body.get("avatars")
    tick_hz     = body.get("tick_hz")
    constraints = body.get("constraints")
    if not steps:
        raise HTTPException(400, "steps is required")
    result = await choreo_controller.start(
        room=room, avatars=avatars, steps=steps,
        tick_hz=tick_hz, constraints=constraints,
    )
    return result


@app.post("/api/choreo/stop")
async def choreo_stop(identity: Dict[str, Any] = Depends(require_role("mod"))):
    if choreo_controller is None:
        raise HTTPException(503, "Choreography controller not initialized")
    await choreo_controller.stop()
    return {"ok": True, "stopped": True}



@app.get("/api/choreo/constraints")
async def choreo_get_constraints():
    """Return current MotionConstraints as a plain dict."""
    if choreo_controller is None:
        from dataclasses import asdict
        from modules.choreography_controller import MotionConstraints
        return {"available": False, "constraints": asdict(MotionConstraints())}
    return {"available": True, "constraints": choreo_controller.get_constraints()}


@app.post("/api/choreo/constraints")
async def choreo_set_constraints(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    """Patch MotionConstraints fields.
    Accepts either a flat body  { enabled, max_horizontal_speed, — }
    or the wrapped shape        { constraints: { enabled, — } }
    that stage_panoramic.html sends.
    """
    if choreo_controller is None:
        raise HTTPException(503, "Choreography controller not initialised")
    body = await _json_dict(request)
    # Unwrap nested { constraints: {...} } if present
    patch = body.get("constraints", body) if isinstance(body, dict) else body
    updated = choreo_controller.set_constraints(patch)
    return {"ok": True, "constraints": updated}


@app.post("/api/choreo/cue")
async def choreo_cue_action(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    """Fire an action cue for an avatar.
    Body: { room, avatar_id, action, intensity?, duration?, props? }
    Broadcasts an avatar_action_cue WS event to all room subscribers.
    """
    if choreo_controller is None:
        raise HTTPException(503, "Choreography controller not initialised")
    body = await _json_dict(request)
    room      = body.get("room", "studio")
    avatar_id = body.get("avatar_id", "")
    action    = body.get("action", "")
    if not avatar_id or not action:
        raise HTTPException(400, "avatar_id and action are required")
    try:
        result = await choreo_controller.cue_action(
            room      = room,
            avatar_id = avatar_id,
            action    = action,
            intensity = float(body.get("intensity", 1.0)),
            duration  = body.get("duration"),
            props     = body.get("props"),
        )
        return {"ok": True, "cue": result}
    except ValueError as exc:
        raise HTTPException(400, str(exc))


# — Performance profile route —

@app.get("/api/performance/status")
async def performance_status():
    """Return the active performance profile and its settings.
    stage_panoramic.html uses this to gate high-fidelity render features."""
    if performance_manager is None:
        return {
            "available": False,
            "profile": "medium",
            "settings": {"architect_enabled": True, "max_fps": 30, "shadows": True},
        }
    snap = performance_manager.current_profile_snapshot()
    return {"available": True, **snap}


# —
# Static page routes — serve pages from the pubworld build
# —

TEMPLATE_PAGES = {
    "analytics.html",
    "bar.html",
    "control.html",
    "dressing.html",
    "dressing_foundry.html",
    "gallery.html",
}
templates = Jinja2Templates(directory=str(STATIC_DIR))

def _page(name: str, request: Request):
    """Return a rendered template for Jinja pages or a raw static file otherwise."""
    p = STATIC_DIR / name
    if not p.exists():
        raise HTTPException(404, f"Page not found: {name}")
    if name in TEMPLATE_PAGES:
        return templates.TemplateResponse(request, name)
    return FileResponse(p)


@app.get("/api/studio/foley-manifest")
async def installed_foley_manifest():
    manifest = json.loads((STATIC_DIR / "foley_manifest.json").read_text(encoding="utf-8"))
    missing = []
    for group in ("one_shots", "loops"):
        installed = {}
        for name, entry in manifest[group].items():
            url = entry["url"]
            if url.startswith("/assets/") and not (ASSETS_DIR / url.removeprefix("/assets/")).is_file():
                missing.append(name)
            else:
                installed[name] = entry
        manifest[group] = installed
    return {**manifest, "missing": missing}


@app.get("/foresight", include_in_schema=False)
@app.get("/counter", include_in_schema=False)
async def page_foresight(request: Request):
    return _page("foresight.html", request)


# The Foresight Counter: the tray system with physics, the fan and the tray menus (foresight_counter.html). It runs
# beside the earlier page until it takes over /foresight.
@app.get("/foresight-counter", include_in_schema=False)
async def page_foresight_counter(request: Request):
    return _page("foresight_counter.html", request)


@app.get("/login", include_in_schema=False)
async def page_login(request: Request):
    return _page("login.html", request)

@app.get("/control",         include_in_schema=False) 
async def page_control(request: Request):        return _page("control.html", request)

@app.get("/studio-control",  include_in_schema=False)
async def page_studio_control(request: Request): return _page("studio_control_room.html", request)

@app.get("/audio-console", include_in_schema=False)
async def page_audio_console(request: Request): return _page("audio_console.html", request)

@app.get("/director-console", include_in_schema=False)
async def page_director_console(request: Request): return _page("director_console.html", request)

@app.get("/typewriter-console", include_in_schema=False)
async def page_typewriter_console(request: Request): return _page("typewriter_console.html", request)

@app.get("/safe-console", include_in_schema=False)
async def page_safe_console(request: Request): return _page("safe_console.html", request)

@app.get("/recovery", include_in_schema=False)
async def page_recovery_console(request: Request): return _page("safe_console.html", request)

@app.get("/director-switcher", include_in_schema=False)
async def page_director_switcher(request: Request): return _page("director_switcher.html", request)

@app.get("/avatar-import", include_in_schema=False)
async def page_avatar_import(request: Request): return _page("avatar_import.html", request)

@app.get("/avatar-from-picture", include_in_schema=False)
async def page_avatar_from_picture(request: Request): return _page("avatar_from_picture.html", request)

@app.get("/avatar-walk-test", include_in_schema=False)
async def page_avatar_walk_test(request: Request): return _page("avatar_walk_test.html", request)

@app.get("/data/avatars/manifest.json", include_in_schema=False)
async def avatar_manifest_file():
    manifest_path = DATA_DIR / "avatars" / "manifest.json"
    if not manifest_path.exists():
        raise HTTPException(404, "Avatar manifest not found")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return FileResponse(manifest_path, media_type="application/json")
    # Imported avatars appear as one more pack; the curated file is never rewritten.
    imported = _avatar_imports.store.manifest_pack()
    if imported["assets"]:
        manifest["packs"] = [p for p in manifest.get("packs", []) if p.get("pack_id") != "imported"] + [imported]
    return JSONResponse(manifest)

@app.get("/dressing",        include_in_schema=False)
async def page_dressing(request: Request):       return _page("dressing.html", request)

@app.get("/dressing-foundry",include_in_schema=False)
async def page_dressing_foundry(request: Request): return _page("dressing_foundry.html", request)

@app.get("/pubworld-stage",  include_in_schema=False)
async def page_pubworld_stage(request: Request): return _page("pubworld_stage.html", request)

@app.get("/builder",         include_in_schema=False)
async def page_builder(request: Request):        return _page("builder.html", request)

@app.get("/launch",          include_in_schema=False)
async def page_launch(request: Request):         return _page("launch.html", request)

@app.get("/bar",             include_in_schema=False)
async def page_bar(request: Request):            return _page("bar.html", request)

@app.get("/gallery",         include_in_schema=False)
async def page_gallery(request: Request):        return _page("gallery.html", request)

@app.get("/analytics",       include_in_schema=False)
async def page_analytics(request: Request):      return _page("analytics.html", request)

# Compatibility aliases for legacy/front-end navigation paths that several
# bundled pages still use directly. Keep these small and explicit so the UI
# stops shipping dead links during static navigation flows.
@app.get("/world",           include_in_schema=False)
async def page_world(request: Request):          return _page("world.html", request)

# Bella Faux Pas Studio, the game section of PubCast: the walkable 2.5D world. The same rooms and PubWorld backend as
# /world, walked on each picture's own floor at its own camera scale (static/world_walk.html, docs/WORLD_WALK.md).
# ?live=<room id> or ?view=<room>/<view> picks where to start; with neither it starts in the dressing room.
@app.get("/walk",            include_in_schema=False)
@app.get("/world-walk",      include_in_schema=False)
async def page_world_walk(request: Request):     return _page("world_walk.html", request)

# The hosts' background chat (modules/chat_rooms.py "hostline"): Jeremy announces knocks and requests to speak. The page
# itself is plain; the room's API and socket refuse anyone below moderator.
@app.get("/host-line",       include_in_schema=False)
async def page_host_line(request: Request):      return _page("host_line.html", request)

@app.get("/stage",           include_in_schema=False)
async def page_stage(request: Request):          return _page("stage.html", request)

@app.get("/studio",          include_in_schema=False)
async def page_studio(request: Request):         return _page("stage_panoramic.html", request)

@app.get("/byok",            include_in_schema=False)
async def page_byok(request: Request):           return _page("byok.html", request)

@app.get("/api/byok")
async def byok_root_info():
    """Compatibility endpoint for older pages that probe /api/byok directly."""
    return {
        "ok": True,
        "mounted": byok_mgr is not None,
        "catalog": "/api/byok/catalog",
        "hardware": "/api/byok/hardware",
        "models": "/api/byok/models",
        "ollama_status": "/api/byok/ollama/status",
    }

@app.get("/map",             include_in_schema=False)
async def page_map(request: Request):            return _page("map.html", request)


# —
# PubWorld Scenes API
# —

@app.get("/api/pubworld/scenes")
async def pw_list_scenes():
    if not _HAS_PUBWORLD_SCENES:
        return {"scenes": []}
    return {"scenes": [s.model_dump() for s in list_scenes(DATA_DIR)]}

@app.post("/api/pubworld/scenes")
async def pw_create_scene(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    if not _HAS_PUBWORLD_SCENES:
        raise HTTPException(503, "PubWorld scene manager not available")
    body = await _json_dict(request)
    name = body.get("name", "Untitled Scene")
    desc = body.get("description", "")
    scene = create_scene(DATA_DIR, name=name, description=desc)
    return {"ok": True, "scene": scene.model_dump()}

@app.get("/api/pubworld/scenes/{scene_id}")
async def pw_get_scene(scene_id: str):
    if not _HAS_PUBWORLD_SCENES:
        raise HTTPException(503, "PubWorld scene manager not available")
    scene = get_scene(DATA_DIR, scene_id)
    if not scene:
        raise HTTPException(404, f"Scene not found: {scene_id}")
    return scene.model_dump()

@app.get("/api/pubworld/props")
async def pw_list_props(scene_id: str | None = None):
    if list_props is None:
        return {"props": []}
    props = list_props(DATA_DIR, scene_id=scene_id)
    return {"props": [p.model_dump() for p in props]}


def _generated_blocks_to_pubworld_blocks(blocks: Any) -> List[Dict[str, Any]]:
    """Normalize generated voxel block shapes into PubWorld Block payloads."""
    rows: List[Dict[str, Any]] = []
    for block in blocks or []:
        if not isinstance(block, dict):
            continue
        raw_pos = block.get("position")
        if isinstance(raw_pos, (list, tuple)) and len(raw_pos) >= 3:
            x, y, z = raw_pos[:3]
        else:
            x = block.get("x", 0)
            y = block.get("y", 0)
            z = block.get("z", 0)
        try:
            row = {
                "x": int(round(float(x))),
                "y": int(round(float(y))),
                "z": int(round(float(z))),
                "kind": str(block.get("kind") or block.get("type") or "cube"),
            }
        except (TypeError, ValueError):
            continue
        color = block.get("color")
        if color:
            row["color"] = str(color)
        texture = block.get("texture")
        if texture:
            row["texture"] = str(texture)
        rows.append(row)
    return rows


def _pubworld_blocks_to_stage_voxels(blocks: Any) -> List[List[int]]:
    voxels: List[List[int]] = []
    for block in blocks or []:
        if isinstance(block, dict):
            x = block.get("x", 0)
            y = block.get("y", 0)
            z = block.get("z", 0)
        else:
            x = getattr(block, "x", 0)
            y = getattr(block, "y", 0)
            z = getattr(block, "z", 0)
        try:
            voxels.append([int(x), int(y), int(z)])
        except (TypeError, ValueError):
            continue
    return voxels


@app.post("/api/pubworld/props")
async def pw_create_prop(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    if create_prop is None:
        raise HTTPException(503, "PubWorld block manager not available")
    body = await _json_dict(request)
    scene_id = str(body.get("scene_id") or "scene_default")
    label = str(body.get("label") or body.get("name") or "Voxel Prop")
    description = str(body.get("description") or "")
    blocks = _generated_blocks_to_pubworld_blocks(body.get("blocks") or body.get("voxels") or [])
    prop = create_prop(
        DATA_DIR,
        scene_id=scene_id,
        label=label,
        description=description,
        blocks=blocks,
        variants=body.get("variants"),
    )
    return {"ok": True, "prop": prop.model_dump(), "voxels": _pubworld_blocks_to_stage_voxels(prop.blocks)}


@app.post("/api/pubworld/props/generate")
async def pw_generate_prop(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    if create_prop is None:
        raise HTTPException(503, "PubWorld block manager not available")
    body = await _json_dict(request)
    prompt = str(body.get("prompt") or "").strip()
    if not prompt:
        raise HTTPException(400, "prompt required")
    scene_id = str(body.get("scene_id") or "scene_default")
    provider = str(body.get("provider") or "pubworld_rules")

    provider_used = "pubworld_rules"
    label = prompt[:64] or "Voxel Prompt"
    generated_blocks: List[Dict[str, Any]] = []
    if _HAS_VOXEL and voxel_generate is not None and provider != "pubworld_rules":
        result, provider_used = await voxel_generate(prompt, provider=provider)
        if result:
            label, generated_blocks = result
    if not generated_blocks and pubworld_generate_from_prompt is not None:
        label, rule_blocks = pubworld_generate_from_prompt(prompt)
        generated_blocks = [b.model_dump() if hasattr(b, "model_dump") else dict(b) for b in rule_blocks]
        provider_used = "pubworld_rules"

    blocks = _generated_blocks_to_pubworld_blocks(generated_blocks)
    prop = create_prop(
        DATA_DIR,
        scene_id=scene_id,
        label=str(body.get("label") or label),
        description=prompt,
        blocks=blocks,
    )
    return {
        "ok": True,
        "label": label,
        "provider": provider_used,
        "count": len(blocks),
        "blocks": blocks,
        "voxels": _pubworld_blocks_to_stage_voxels(blocks),
        "prop": prop.model_dump(),
    }


@app.get("/api/pubworld/generate/status")
async def pw_generate_status():
    """Generation is synchronous (no background job queue) — this reports
    which generator backends are actually available rather than a fake
    job-progress payload."""
    return {
        "async": False,
        "local_available": _HAS_PUBWORLD_BLOCKS and pubworld_generate_from_prompt is not None,
        "cloud_available": _HAS_VOXEL and voxel_generate is not None,
    }


@app.get("/api/pubworld/prototypes")
async def pw_list_prototypes():
    if list_prototypes is None:
        return {"prototypes": []}
    return {"prototypes": [p.model_dump() for p in list_prototypes(DATA_DIR)]}


@app.post("/api/pubworld/prototypes")
async def pw_save_prototype(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    if save_prototype is None:
        raise HTTPException(503, "PubWorld prototype recognition not available")
    body = await _json_dict(request)
    label = str(body.get("label") or "Prototype")
    description = str(body.get("description") or "")
    blocks = _generated_blocks_to_pubworld_blocks(body.get("blocks") or [])
    proto = save_prototype(DATA_DIR, label=label, description=description, blocks=blocks)
    return {"ok": True, "prototype": proto.model_dump()}


@app.post("/api/pubworld/recognize")
async def pw_recognize_prop(request: Request):
    """Match a set of placed blocks against saved prototypes (rotation-aware)."""
    if recognize_prop is None or list_prototypes is None:
        raise HTTPException(503, "PubWorld prototype recognition not available")
    body = await _json_dict(request)
    blocks = _generated_blocks_to_pubworld_blocks(body.get("blocks") or body.get("voxels") or [])
    if not blocks:
        raise HTTPException(400, "blocks required")
    match = recognize_prop(blocks, list_prototypes(DATA_DIR))
    return {"ok": True, "match": match}


@app.post("/api/visual-patch/propose")
async def visual_patch_propose(
    body: VisualProposalRequest,
    identity: Dict[str, Any] = Depends(require_role("mod")),
):
    """Evaluate a selected stage region or prop fit for director review."""
    return propose_visual_patch(body, actor=str(identity.get("user_id") or "director"))


@app.post("/api/visual-patch/approve")
async def visual_patch_approve(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    """Persist an approved Visual Patch Kit proposal through PubWorld/voxel storage."""
    if not _HAS_VISUAL_PATCH_BRIDGE or submit_approved_visual_patch is None:
        raise HTTPException(503, "Visual Patch approval bridge not available")
    body = await _json_dict(request)
    try:
        result = submit_approved_visual_patch(
            DATA_DIR,
            body,
            create_prop_func=create_prop,
            save_voxel_set_func=save_voxel_set,
            stage_voxels_func=_pubworld_blocks_to_stage_voxels,
        )
        if blackbox_witness is not None:
            blackbox_witness.record_event("visual_patch.approved", source="visual_patch", actor=str(identity.get("user_id") or "director"), data={"patch_kind": result.get("patch_kind"), "target": result.get("target"), "scene_id": body.get("scene_id", "scene_default"), "auto_approved": bool(result.get("approval", {}).get("auto_approved"))})
        return result
    except VisualPatchApprovalError as exc:
        raise HTTPException(400, str(exc))
    except Exception as exc:
        logger.exception("Visual Patch approval submission failed")
        raise HTTPException(500, str(exc))


@app.get("/api/pubworld/builder/presets")
async def pw_list_builder_presets():
    if list_builder_presets is None:
        return {"presets": []}
    return {"presets": [p.model_dump() for p in list_builder_presets(DATA_DIR)]}


@app.post("/api/pubworld/builder/presets")
async def pw_save_builder_preset(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    if save_builder_preset is None:
        raise HTTPException(503, "PubWorld builder presets not available")
    body = await _json_dict(request)
    name = str(body.get("name") or "Builder Preset")
    blocks = _generated_blocks_to_pubworld_blocks(body.get("blocks") or [])
    preset = save_builder_preset(DATA_DIR, name=name, blocks_data=blocks, links_data=body.get("links"))
    return {"ok": True, "preset": preset.model_dump(), "voxels": _pubworld_blocks_to_stage_voxels(preset.blocks)}


# —
# Surfaces API
# —

@app.get("/api/surfaces")
async def list_surfaces_ep(room_id: str = None):
    if surface_manager is None:
        return {"surfaces": []}
    surfaces = await surface_manager.list_surfaces(room_id=room_id)
    return {"surfaces": [s.model_dump() for s in surfaces]}

@app.post("/api/surfaces")
async def create_surface_ep(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    if surface_manager is None:
        raise HTTPException(503, "Surface manager not available")
    body = await _json_dict(request)
    s = await surface_manager.create_surface(
        room_id=body.get("room_id", "studio"),
        label=body.get("label", "Screen"),
        kind=body.get("kind", "custom"),
        quad=body.get("quad"),
        creator_id=bound_actor(request=request, identity=identity, explicit_value=body.get("creator_id"), field_name="creator_id"),
        media_mode=body.get("media_mode", "video"),
    )
    return {"ok": True, "surface": s.model_dump()}


# —
# Projects / autosave API
# —

@app.get("/api/projects/{slug}/autosaves")
async def list_project_autosaves(slug: str):
    if not _HAS_PROJECTS:
        return {"autosaves": []}
    return {"autosaves": list_autosaves(DATA_DIR, slug)}

@app.post("/api/projects/{slug}/autosaves")
async def save_project_autosave(slug: str, request: Request, identity: Dict[str, Any] = Depends(current_identity)):
    if not _HAS_PROJECTS or save_autosave_snapshot is None:
        raise HTTPException(503, "Project autosave system unavailable")
    body = await _json_dict(request)
    session_id = body.get('session_id')
    if session_id:
        try:
            body['session_credits'] = session_runtime.session_credit_block(DATA_DIR, session_id)
        except Exception:
            pass
    save_path = await save_autosave_snapshot(DATA_DIR, slug, body)
    saved = json.loads(save_path.read_text(encoding="utf-8"))
    return {
        "ok": True,
        "path": str(save_path),
        "save_manifest": saved.get("save_manifest", {}),
        "project_identity": saved.get("project_identity", {}),
        "session_credits": saved.get("session_credits", {}),
    }

@app.post("/api/projects/{slug}/savefile/preview")
async def preview_project_savefile(slug: str, request: Request, identity: Dict[str, Any] = Depends(current_identity)):
    body = await _json_dict(request)
    wrapped = attach_save_metadata(slug=slug, payload=body, save_kind="manual_save")
    return {"ok": True, "savefile": wrapped}


# —
# Voxel API
# —

@app.get("/api/projects/{slug}/credits/export")
async def export_project_credits(slug: str, mode: str = 'industry_standard'):
    return {"ok": True, **credits_export.generate_credits(DATA_DIR, slug, mode=mode)}



@app.get("/api/projects/{slug}/credits/crawl.txt")
async def export_project_credit_crawl(slug: str, mode: str = 'industry_standard'):
    data = credits_export.generate_credits(DATA_DIR, slug, mode=mode)
    content = credits_export.render_credit_crawl(data)
    return JSONResponse({'ok': True, 'filename': f'{slug}_credits.txt', 'content': content})

@app.get("/api/voxel/assets")
async def voxel_list_assets(category: str = None):
    if voxel_asset_manager is None:
        return {"available": False, "assets": []}
    if category:
        assets = voxel_asset_manager.get_assets_by_category(category)
    else:
        assets = voxel_asset_manager.get_all_assets()
    return {"available": True, "count": len(assets),
            "assets": [a.to_dict() for a in assets]}

@app.get("/api/voxel/assets/search")
async def voxel_search_assets(q: str = ""):
    if voxel_asset_manager is None:
        return {"assets": []}
    results = voxel_asset_manager.search_assets(q)
    return {"assets": [a.to_dict() for a in results]}

@app.post("/api/voxel/generate")
async def voxel_generate_ep(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    """Generate voxel blocks from a text prompt, using the local voxel path by default."""
    if not _HAS_VOXEL or voxel_generate is None:
        raise HTTPException(503, "Voxel generator not available")
    body = await _json_dict(request)
    prompt = body.get("prompt", "").strip()
    if not prompt:
        raise HTTPException(400, "prompt required")
    provider = body.get("provider", "local")
    try:
        result, provider_used = await voxel_generate(prompt, provider=provider)
        if not result:
            raise HTTPException(502, "Voxel generator returned no blocks")
        label, blocks = result
        voxels = _pubworld_blocks_to_stage_voxels(_generated_blocks_to_pubworld_blocks(blocks))
        return {
            "ok": True,
            "label": label,
            "provider": provider_used,
            "blocks": blocks,
            "voxels": voxels,
            "count": len(blocks) if blocks else 0,
        }
    except Exception as exc:
        if isinstance(exc, HTTPException):
            raise exc
        raise HTTPException(500, str(exc))

@app.get("/api/voxel/status")
async def voxel_status():
    integration_status = voxel_studio.get_integration_status() if voxel_studio is not None else None
    return {
        "asset_manager": voxel_asset_manager is not None,
        "studio_integration": voxel_studio is not None,
        "studio_integration_status": integration_status,
        "bridge": voxel_bridge is not None,
        "bridge_status": (voxel_bridge.status() if hasattr(voxel_bridge, "status") and callable(voxel_bridge.status) else getattr(voxel_bridge, "status", None)) if voxel_bridge else None,
    }


@app.get("/api/bridge/status")
async def bridge_status():
    """Dedicated status endpoint for the voxel/render bridge (Rust renderer
    connection). Same underlying data as /api/voxel/status's bridge fields,
    exposed at its own path since the render bridge is a distinct concern
    from voxel asset management."""
    if not voxel_bridge:
        return {"connected": False, "status": None}
    status = voxel_bridge.status()
    status_value = status.value if hasattr(status, "value") else status
    return {
        "connected": status_value not in (None, "disconnected", "emergency"),
        "status": status_value,
    }


@app.post("/api/bridge/connect")
async def bridge_connect(identity: Dict[str, Any] = Depends(require_role("mod"))):
    """Attempt (or re-attempt) a real handshake with the Rust renderer.
    Honest result — returns connected=False if no renderer is actually
    listening, it does not fabricate success."""
    if not voxel_bridge:
        raise HTTPException(503, "Voxel bridge not initialised")
    connected = voxel_bridge.connect()
    return {"ok": True, **voxel_bridge.to_dict(), "connected": connected}


@app.get("/api/engine/status")
async def engine_status():
    """Distributed-engine resource health (CPU/memory/GPU) from the IRM
    controller. Real system metrics — psutil when available, /proc fallback
    otherwise, 0.0 for GPU fields when no GPU/nvidia-smi is present."""
    if irm_controller is None:
        return {"available": False}
    report = irm_controller.check()
    return {"available": True, **report.to_dict()}


def _voxel_block_kit_status() -> Dict[str, Any]:
    try:
        from modules.voxel_block_kit import DEFAULT_MATERIALS
        from modules.voxel_set_contract import (
            DEFAULT_UNIT_PROFILE,
            PUB_BLOCK_INCHES,
            PUB_BLOCK_METERS,
            PUB_BLOCK_SUBDIVISIONS,
            inches_to_pub_units,
            pub_block_measurement,
        )
    except Exception as exc:
        return {
            "available": False,
            "severity": "warn",
            "message": f"PubBlock voxel kit unavailable: {type(exc).__name__}: {exc}",
        }

    measurements = {name: pub_block_measurement(subdivision) for name, subdivision in PUB_BLOCK_SUBDIVISIONS.items()}
    return {
        "available": True,
        "severity": "ok",
        "message": "PubBlock voxel block kit available as read-only build metadata",
        "unit_profile": DEFAULT_UNIT_PROFILE,
        "base_block_inches": PUB_BLOCK_INCHES,
        "base_block_meters": PUB_BLOCK_METERS,
        "subdivisions": dict(PUB_BLOCK_SUBDIVISIONS),
        "unit_inches": {name: measurement["unit_inches"] for name, measurement in measurements.items()},
        "unit_meters": {name: measurement["unit_meters"] for name, measurement in measurements.items()},
        "builders": [
            "stage_floor",
            "flat_wall",
            "backdrop_panel",
            "guide_grid",
            "doorway_wall",
            "rectangular_prism",
            "make_voxel_set",
        ],
        "materials": sorted(DEFAULT_MATERIALS.keys()),
        "capabilities": [
            "pubblock_measurements",
            "full_half_quarter_blocks",
            "floor_builder",
            "wall_builder",
            "doorway_builder",
            "image_backdrop_surfaces",
            "hidden_guide_grids",
            "contract_validation",
            "sandbox_only_asset_creation",
        ],
        "sample_checks": {
            "six_foot_avatar_rounded_full_blocks": inches_to_pub_units(72, subdivision=1),
            "six_foot_avatar_quarter_units": inches_to_pub_units(72, subdivision=4),
            "quarter_block_inches": measurements["quarter"]["unit_inches"],
        },
        "read_only": True,
        "creates_map_rooms": False,
        "creates_consoles": False,
    }


@app.get("/api/voxel/block-kit/status")
async def voxel_block_kit_status():
    return _voxel_block_kit_status()


@app.get("/api/voxel/block-kit/preview/capabilities")
async def voxel_block_kit_preview_capabilities():
    try:
        from modules.voxel_block_preview import preview_capabilities
        return preview_capabilities()
    except Exception as exc:
        return {"available": False, "read_only": True, "error": f"{type(exc).__name__}: {exc}"}


@app.post("/api/voxel/block-kit/preview")
async def voxel_block_kit_preview(request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    if not isinstance(body, dict):
        raise HTTPException(400, "preview request body must be an object")
    kind = str(body.get("preview_kind") or body.get("kind") or "stage_floor")
    params = body.get("params") if isinstance(body.get("params"), dict) else body
    try:
        from modules.voxel_block_preview import VoxelBlockPreviewError, preview_voxel_asset
        return preview_voxel_asset(kind, params)
    except VoxelBlockPreviewError as exc:
        raise HTTPException(400, str(exc))
    except Exception as exc:
        raise HTTPException(500, f"{type(exc).__name__}: {exc}")


# —
# Studio Control API
# —

@app.get("/api/studio/status")
async def studio_status():
    if studio_control is None:
        return {"available": False}
    try:
        return {"available": True, **studio_control.get_status_summary()}
    except Exception as exc:
        return {"available": False, "error": str(exc)}

@app.post("/api/studio/preflight")
async def studio_preflight(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    """Trigger the 5-second preflight countdown."""
    if studio_control is None:
        raise HTTPException(503, "Studio Control not available")
    body = await _json_dict(request)
    room = body.get("room", "studio")
    try:
        result = await studio_control.start_preflight(room=room)
        return {"ok": bool(result.get("success")), "result": result}
    except Exception as exc:
        raise HTTPException(500, str(exc))

async def _studio_emergency_snapshot() -> Dict[str, Any]:
    """Persist the console state after the production router stops capture."""
    if studio_control is None:
        return {"ok": False, "error": "Studio Control not available"}
    return await studio_control.emergency_save()


# —


def _ai_model_slot_status() -> Dict[str, Any]:
    try:
        from modules.ai_runtime_slots import load_model_slot_status
        status = load_model_slot_status(Path(__file__).resolve().parent)
    except Exception as exc:
        return {"available": False, "severity": "warn", "message": str(exc)}
    slots = status.get("slots", {}) if isinstance(status, dict) else {}
    missing = [role for role, item in slots.items() if not item.get("available")]
    disabled = [role for role, item in slots.items() if item.get("available") and not item.get("enabled")]
    severity = "warn" if missing or disabled else "ok"
    message = "model slots configured" if severity == "ok" else "model slots configured but not fully enabled"
    return {"available": True, "severity": severity, "message": message, **status}
# ------------------------------------------------------------------------------
# Pub Manager Recovery API

def _pub_manager_raw_status() -> Dict[str, Any]:
    return {
        "runtime": {"message": "main route layer responding"},
        "websocket": {"message": "hub present" if hub is not None else "hub unavailable", "warning": None if hub is not None else "hub unavailable"},
        "assets": {"message": "avatar manifest present" if (DATA_DIR / "avatars" / "manifest.json").exists() else "avatar manifest missing", "warning": None if (DATA_DIR / "avatars" / "manifest.json").exists() else "avatar manifest missing"},
        "avatar": {"message": "avatar routes mounted"},
        "motion": {"message": "mocap available" if mocap is not None else "mocap not active", "warning": None if mocap is not None else "mocap not active"},
        "audio": {"message": "program audio state available" if program_audio_state is not None else "program audio unavailable", "warning": None if program_audio_state is not None else "program audio unavailable", "status": program_audio_state.status() if program_audio_state is not None else None},
        "recording": {"message": "recording service available" if recording is not None else "recording unavailable", "warning": None if recording is not None else "recording unavailable"},
        "visual_patch": {"message": "visual patch approval available" if _HAS_VISUAL_PATCH_BRIDGE else "visual patch bridge unavailable", "warning": None if _HAS_VISUAL_PATCH_BRIDGE else "visual patch bridge unavailable"},
        "conversation_ai": {"message": "conversation orchestrator available" if conv_orchestrator is not None else "conversation orchestrator not active", "warning": None if conv_orchestrator is not None else "conversation orchestrator not active"},
        "alex": {"message": "Alex bridge available" if alex_bridge is not None else "Alex bridge not active", "warning": None if alex_bridge is not None else "Alex bridge not active"},
        "jeremy": {"message": "Jeremy Cricket available" if cricket_keeper is not None else "Jeremy Cricket not active", "warning": None if cricket_keeper is not None else "Jeremy Cricket not active"},
        "evo": {"message": "EVO orchestrator available" if evo_orchestrator is not None else "EVO orchestrator not active", "warning": None if evo_orchestrator is not None else "EVO orchestrator not active"},
        "eq": {"message": "EQ layer file present" if (Path(__file__).resolve().parent / "modules" / "wired" / "eq_adaptor.py").exists() else "EQ layer file missing", "warning": None if (Path(__file__).resolve().parent / "modules" / "wired" / "eq_adaptor.py").exists() else "EQ layer file missing"},
        "model_slots": _ai_model_slot_status(),
        "voxel_block_kit": _voxel_block_kit_status(),
        "storage": {"message": "data dir present" if DATA_DIR.exists() else "data dir missing", "warning": None if DATA_DIR.exists() else "data dir missing"},
    }

@app.get("/api/ai/model-slots")
async def ai_model_slots_status():
    return _ai_model_slot_status()

@app.get("/api/menu/coverage")
async def menu_coverage_status():
    path = Path(__file__).resolve().parent / "config" / "menu_coverage.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"available": False, "error": str(exc)}
    return {"available": True, **data}

@app.get("/api/runtime-spine/status")
async def runtime_spine_status():
    spine_root = Path(__file__).resolve().parent / "runtime" / "spine"
    expected_files = [
        "event_bus.py", "runtime_state.py", "station_registry.py", "performer_registry.py",
        "performers/performer_state.py", "performers/locomotion.py", "performers/animation_authority.py",
        "performers/replication.py", "stations/base_station.py", "stations/camera_station.py",
        "stations/director_station.py", "stations/pub_station.py",
    ]
    missing = [rel for rel in expected_files if not (spine_root / rel).exists()]
    try:
        from runtime.spine import EventBus, PerformerRegistry, RuntimeState, StationRegistry
        from runtime.spine.performers.animation_authority import AnimationAuthority
        from runtime.spine.performers.locomotion import LocomotionSystem
        exported = [cls.__name__ for cls in (EventBus, PerformerRegistry, RuntimeState, StationRegistry, AnimationAuthority, LocomotionSystem)]
        import_ok = True
        error = ""
    except Exception as exc:
        exported = []
        import_ok = False
        error = f"{type(exc).__name__}: {exc or 'no detail'}"
    return {
        "available": import_ok and not missing,
        "import_ok": import_ok,
        "error": error,
        "missing_files": missing,
        "exported": exported,
        "capabilities": ["event_bus", "performer_registry", "station_registry", "locomotion", "animation_authority", "replication_scaffold"],
    }

async def _execute_pub_manager_recovery_action(action_id: str) -> Dict[str, Any]:
    """Execute only recovery actions this host can prove it performed."""
    if action_id == "program_audio.stop_all":
        if program_audio_state is None:
            raise HTTPException(503, "Program audio state unavailable")
        return {"action_id": action_id, "status": apply_audio_event(program_audio_state, {"action": "stop_all"})}

    if action_id == "animation.stop_all":
        if choreo_controller is None:
            raise HTTPException(503, "Choreography controller unavailable")
        await choreo_controller.stop()
        return {"action_id": action_id, "stopped": True}

    if action_id == "avatar.reset_pose":
        if performer_manager is None:
            raise HTTPException(503, "Avatar performer manager unavailable")
        await performer_manager.broadcast_dropout()
        return {"action_id": action_id, "reset": True, "performer_count": performer_manager.performer_count}

    if action_id == "mocap.pause":
        if mocap is None:
            raise HTTPException(503, "Mocap manager unavailable")
        await mocap.stop_stream()
        return {"action_id": action_id, "paused": True, "status": mocap.get_status()}

    if action_id == "room.reload_assets":
        if voxel_asset_manager is None:
            raise HTTPException(503, "Voxel asset manager unavailable")
        return {"action_id": action_id, **voxel_asset_manager.reload_asset_library()}

    if action_id == "recording.status":
        if recording is None:
            raise HTTPException(503, "Recording service unavailable")
        sessions = recording.list_sessions() if hasattr(recording, "list_sessions") else []
        normalized = [item if isinstance(item, dict) else item.to_dict() for item in (sessions or [])]
        return {"action_id": action_id, "sessions": normalized, "count": len(normalized)}

    if action_id == "assets.check_manifest":
        manifest_path = DATA_DIR / "avatars" / "manifest.json"
        if not manifest_path.exists():
            return {"action_id": action_id, "ok": False, "manifest_path": str(manifest_path), "error": "manifest_missing"}
        try:
            payload = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception as exc:
            return {"action_id": action_id, "ok": False, "manifest_path": str(manifest_path), "error": f"{type(exc).__name__}: {exc}"}
        return {"action_id": action_id, "ok": True, "manifest_path": str(manifest_path), "entries": len(payload) if hasattr(payload, "__len__") else None}

    if action_id == "issue.export":
        if issue_report is None or build_snapshot is None:
            raise HTTPException(503, "Issue-report support unavailable")
        snapshot = build_snapshot(_pub_manager_raw_status())
        report = issue_report(snapshot)
        export_dir = DATA_DIR / "exports" / "pub_manager"
        export_dir.mkdir(parents=True, exist_ok=True)
        path = export_dir / f"issue_{int(time.time() * 1000)}.json"
        write_json(path, report)
        return {"action_id": action_id, "path": str(path), "report": report}

    if action_id == "ai.model_slots":
        return {"action_id": action_id, **_ai_model_slot_status()}

    if action_id == "ai.switchblade_status":
        return {"action_id": action_id, "status": await switchblade_status()}

    if action_id == "runtime.spine_status":
        return {"action_id": action_id, "status": await runtime_spine_status()}

    if action_id == "voxel.block_kit_status":
        return {"action_id": action_id, **_voxel_block_kit_status()}

    if action_id == "voxel.block_kit_preview":
        from modules.voxel_block_preview import preview_voxel_asset
        return {"action_id": action_id, "preview": preview_voxel_asset("stage_floor", {})}

    raise HTTPException(404, f"Recovery action is not implemented on this host: {action_id}")

@app.get("/api/pub-manager/safe-actions")
async def pub_manager_safe_actions():
    if not _HAS_PUB_MANAGER_RECOVERY or safe_actions is None:
        return {"available": False, "error": "Pub Manager recovery scaffold unavailable"}
    risky = approval_required_actions() if approval_required_actions is not None else []
    return {"available": True, "safe_actions": safe_actions(), "approval_required_actions": risky}

@app.get("/api/switchblade/status")
async def switchblade_status():
    from modules.pub_partner_chat import ROLE_TO_SLOT, chat_status
    from modules.switchblade_router import AUTO_ROLES, CREATIVE_TERMS, SUPPORT_TERMS, TECHNICAL_TERMS
    try:
        slot_status = chat_status(Path(__file__).resolve().parent)
    except Exception as exc:
        slot_status = {"available": False, "error": str(exc), "slots": {}}
    return {
        "available": True,
        "auto_roles": sorted(AUTO_ROLES),
        "manual_roles": sorted(role for role in ROLE_TO_SLOT if role not in AUTO_ROLES),
        "slot_status": slot_status,
        "signals": {
            "creative_terms": sorted(CREATIVE_TERMS),
            "technical_terms": sorted(TECHNICAL_TERMS),
            "support_terms": sorted(SUPPORT_TERMS),
        },
    }

@app.post("/api/switchblade/route-preview")
async def switchblade_route_preview(request: Request):
    from modules.pub_partner_chat import chat_status
    from modules.switchblade_router import decide_switchblade_role
    body = await _json_dict(request)
    decision = decide_switchblade_role(str(body.get("role") or "auto"), str(body.get("message") or ""))
    try:
        slots = chat_status(Path(__file__).resolve().parent).get("slots", {})
    except Exception:
        slots = {}
    return {"available": True, "decision": decision.to_dict(), "slot_status": slots.get(decision.slot, {})}
@app.get("/api/pub-manager/status")
async def pub_manager_status():
    if not _HAS_PUB_MANAGER_RECOVERY or build_snapshot is None:
        return {"available": False, "error": "Pub Manager recovery scaffold unavailable"}
    snapshot = build_snapshot(_pub_manager_raw_status())
    return {"available": True, **snapshot.to_dict(), "suggestions": suggest_recovery(snapshot)}

@app.post("/api/pub-manager/action")
async def pub_manager_action(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    if not _HAS_PUB_MANAGER_RECOVERY or validate_action is None:
        raise HTTPException(503, "Pub Manager recovery scaffold unavailable")
    body = await _json_dict(request)
    action_id = str(body.get("action_id") or "").strip()
    result = validate_action(action_id)
    if result.get("requires_approval"):
        return {"ok": False, "result": result, "message": "Action requires explicit approval or is unknown."}
    execution = await _execute_pub_manager_recovery_action(action_id)
    return {
        "ok": True,
        "result": result,
        "execution": execution,
        "actor": str(identity.get("user_id") or "director"),
        "message": "Recovery action executed.",
    }
@app.get("/api/pub-manager/issue-report")
async def pub_manager_issue_report():
    if not _HAS_PUB_MANAGER_RECOVERY or issue_report is None or build_snapshot is None:
        return {"available": False, "error": "Pub Manager recovery scaffold unavailable"}
    snapshot = build_snapshot(_pub_manager_raw_status())
    return {"available": True, "report": issue_report(snapshot)}


@app.get("/general-chat", include_in_schema=False)
async def general_chat_page():
    return FileResponse(STATIC_DIR / "general_chat.html")

@app.get("/pub-partner-chat", include_in_schema=False)
async def pub_partner_chat_page():
    return FileResponse(STATIC_DIR / "pub_partner_chat.html")

@app.get("/api/pub-partner-chat/status")
async def pub_partner_chat_status():
    from modules.pub_partner_chat import chat_status
    try:
        return {"available": True, **chat_status(Path(__file__).resolve().parent)}
    except Exception as exc:
        return {"available": False, "error": str(exc)}

@app.post("/api/pub-partner-chat/message")
async def pub_partner_chat_message(request: Request, identity=Depends(current_identity)):
    from modules.pub_partner_chat import chat_with_pub_partner
    if not identity.get('authenticated'):
        raise HTTPException(401, 'Sign in to use private partner chat')
    body = await _json_dict(request)
    body['user_id'] = bound_actor(request=request, identity=identity, explicit_value=body.get('user_id'),
                                  allow_privileged_override=False)
    return await chat_with_pub_partner(
        repo_root=Path(__file__).resolve().parent,
        data_dir=DATA_DIR,
        body=body,
        alex_bridge=alex_bridge,
        blackbox_witness=blackbox_witness,
        spine=request.app.state.pubpartner_spine,
    )


@app.get("/2i-v22", include_in_schema=False)
async def writers_room_v22_page():
    """Compatibility URL for the integrated v22 writer."""
    return FileResponse(Path(__file__).resolve().parent / "2i" / "writers-room-v22.html")


@app.get("/2i", include_in_schema=False)
@app.get("/writers-room", include_in_schema=False)
async def writers_room_page():
    return FileResponse(Path(__file__).resolve().parent / "2i" / "writers-room-v22.html")


@app.get("/pubpartner", include_in_schema=False)
async def pubpartner_page():
    return FileResponse(STATIC_DIR / "pubpartner.html")

@app.get("/api/internal/room-conductor/status")
async def internal_room_conductor_status(identity: Dict[str, Any] = Depends(require_role("mod"))):
    """Internal-only Room Conductor diagnostics; not a guest character surface."""
    conductor = getattr(app.state, "room_conductor", None)
    if conductor is None:
        raise HTTPException(503, "Room Conductor not initialized")
    try:
        stats = conductor.get_stats() if hasattr(conductor, "get_stats") else {}
        return {
            "ok": True,
            "internal_only": True,
            "guest_visible": False,
            "character_slot": False,
            "bubble_context_provider": bool(getattr(conductor, "_bubble_summary_provider", None)),
            "stats": stats,
        }
    except Exception as exc:
        raise HTTPException(500, f"Room Conductor status error: {exc}") from exc


# Unity Bridge API
# —

@app.get("/api/internal/pete/status")
async def internal_pete_status(identity: Dict[str, Any] = Depends(require_role("mod"))):
    """Internal e-PETE status alias; never a guest-visible character surface."""
    pete = getattr(app.state, "pete_enhanced", None)
    if pete is None:
        raise HTTPException(503, "Pete Enhanced not initialized")
    return pete.get_twin_engine_status()


@app.get("/api/internal/pete/diagnostics")
async def internal_pete_diagnostics(identity: Dict[str, Any] = Depends(require_role("mod"))):
    """Detailed internal diagnostics while preserving honest fallback state."""
    pete = getattr(app.state, "pete_enhanced", None)
    if pete is None:
        raise HTTPException(503, "Pete Enhanced not initialized")
    status = pete.get_twin_engine_status()
    return {
        "ok": True,
        "internal_only": True,
        "guest_visible": False,
        "status": status,
        "component_status": status.get("components", {}),
    }


@app.get("/api/internal/pete/runtime-components")
async def internal_pete_runtime_components(identity: Dict[str, Any] = Depends(require_role("mod"))):
    """Detected runtime pieces; file presence never implies runtime success."""
    pete = getattr(app.state, "pete_enhanced", None)
    if pete is None:
        raise HTTPException(503, "Pete Enhanced not initialized")
    return {
        "ok": True,
        "internal_only": True,
        "guest_visible": False,
        "components": pete.get_runtime_component_status(),
    }


@app.get("/api/unity/status")
async def unity_status():
    if unity_bridge is None:
        return {"available": False}
    return {"available": True, **unity_bridge.status()}


@app.get("/api/unity/world-brain")
async def unity_world_brain():
    """Snapshot of the shared world-state key/value store Unity reads from."""
    if unity_bridge is None or not hasattr(unity_bridge, "_world_brain"):
        return {"available": False, "keys": {}}
    snapshot = await unity_bridge._world_brain.snapshot()
    return {"available": True, "keys": snapshot}


# —
# MoCap API
# —

@app.get("/api/mocap/status")
async def mocap_status():
    if mocap is None:
        return {"available": False}
    try:
        s = mocap.get_status() if hasattr(mocap, "get_status") else {}
        return {"available": True, **s}
    except Exception as exc:
        return {"available": False, "error": str(exc)}

@app.post("/api/mocap/start")
async def mocap_start(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    if mocap is None:
        raise HTTPException(503, "MoCap not available")
    body = await _json_dict(request)
    source_url = _bounded_text(body.get("source_url") or body.get("url") or "udp://127.0.0.1:9001", max_len=500)
    try:
        result = await mocap.start_stream(source_url)
        if not result:
            raise HTTPException(503, f"MoCap stream could not start from {source_url}")
        return {"ok": True, "source_url": source_url, "status": mocap.get_status()}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(500, str(exc))

@app.post("/api/mocap/stop")
async def mocap_stop(identity: Dict[str, Any] = Depends(require_role("mod"))):
    if mocap is None:
        raise HTTPException(503, "MoCap not available")
    try:
        await mocap.stop_stream()
        return {"ok": True, "status": mocap.get_status()}
    except Exception as exc:
        raise HTTPException(500, str(exc))


# —
# Frontend compatibility routes backed by current Reach runtime owners.
# Routes report unavailable state honestly when their owner is absent.
# —

@app.get("/api/health")
async def api_health_alias():
    """Comprehensive health check — some pages call /api/health instead of
    /health and expect subsystem counts plus AI provider key presence,
    not just a bare status flag."""
    return {
        "status": "ok",
        "version": "5.6.0",
        "timestamp": time.time(),
        "cameras": len(cameras.list_sources()) if cameras else 0,
        "ws_rooms": len(room_manager.list_rooms()) if room_manager else 0,
        "ai_providers": {
            "anthropic": bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("PUBCAST_ANTHROPIC_KEY")),
            "openai": bool(os.environ.get("OPENAI_API_KEY") or os.environ.get("PUBCAST_OPENAI_KEY")),
            "gemini": bool(os.environ.get("GEMINI_API_KEY") or os.environ.get("PUBCAST_GEMINI_KEY")),
        },
    }


@app.get("/api/agents")
async def list_agents():
    """conference.js lists agents/bots for the conference room."""
    if bot_manager is None:
        return {"agents": []}
    return {"agents": [
        {"agent_id": cfg.bot_id, "name": cfg.display_name,
         "provider": cfg.provider, "active": True}
        for cfg in bot_manager.list_configs()
    ]}



@app.post("/api/session/register")
async def register_session_user(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
    body = await _json_dict(request)
    caller_id = _caller_or_body_identity(request=request, identity=identity, explicit_value=body.get('user_id'), field_name='user_id', allow_privileged_override=True)
    user_id = _bounded_text(caller_id, max_len=120) or 'anon'
    display_name = _bounded_text(body.get('display_name') or user_id, max_len=120) or user_id
    session_id = _bounded_text(body.get('session_id') or f"session_{int(time.time())}", max_len=120)
    project_id = _bounded_text(body.get('project_id') or 'default', max_len=120)
    raw_host_user_id = _bounded_text(body.get('host_user_id'), max_len=120) or None
    host_user_id = raw_host_user_id
    if raw_host_user_id:
        # Host assignment may not contradict the caller unless a privileged token is present.
        host_user_id = bound_actor(request=request, identity=identity, explicit_value=raw_host_user_id, field_name='host_user_id')
    stored_user_state = read_json(DATA_DIR / "users" / f"{user_id}.json")
    care_profile = None
    if alex_little_one_enabled():
        from modules.alex_little_one.care_profile import normalize_care_profile
        care_profile = normalize_care_profile(body.get('care_profile'), stored_user_state.get('care_profile'))
    participant = session_runtime.register_participant(
        DATA_DIR,
        session_id=session_id,
        user_id=user_id,
        display_name=display_name,
        project_id=project_id,
        session_role=_bounded_string_list(body.get('session_role'), field_name='session_role'),
        project_role=_bounded_string_list(body.get('project_role'), field_name='project_role'),
        license_role=_bounded_text(body.get('license_role') or 'personal', max_len=40),
        host_user_id=host_user_id,
        credit_name=_bounded_text(body.get('credit_name') or display_name, max_len=120),
        presence_mode=_bounded_text(body.get('presence_mode') or 'avatar_static', max_len=40),
        availability=_bounded_text(body.get('availability') or 'available', max_len=40),
        creditable=bool(body.get('creditable', True)),
        care_profile=care_profile,
    )
    entry_context = await _alex_entry_context(
        user_id=user_id,
        session_id=session_id,
        project_id=project_id,
        room_id=participant.get('dressing_room_id', 'dressing_room'),
        display_name=display_name,
        metadata=body,
    )
    return {
        'ok': True,
        'participant': participant,
        'alex_bridge': entry_context['packet'],
        'jeremy_whisper': entry_context['jeremy_whisper'],
        'session_resurrection': entry_context['resurrection'],
    }


@app.get("/api/session/{session_id}/roster")
async def session_roster(session_id: str):
    return {'ok': True, 'session_id': session_id, 'participants': session_runtime.get_roster(DATA_DIR, session_id)}


async def _alex_entry_context(
    *,
    user_id: str,
    session_id: str,
    project_id: str,
    room_id: str,
    display_name: str = "",
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Build the Alex/Jeremy entry packet, preferring warm resurrection when available."""
    if not alex_bridge:
        return {"packet": None, "jeremy_whisper": "", "resurrection": None}

    try:
        alex = alex_bridge.alex_for(user_id)
        resurrector = SessionResurrector(
            alex=alex,
            bridge=alex_bridge,
            memory_engine=memory_engine,
            data_dir=DATA_DIR,
        )
        context = await resurrector.resurrect(
            user_id=user_id,
            session_id=session_id,
            project_id=project_id,
            room_id=room_id,
            display_name=display_name,
        )
        bridge_whisper = alex_bridge.jeremy_whisper(user_id=user_id, session_id=session_id)
        return {
            "packet": context.packet,
            "jeremy_whisper": "\n\n".join(part for part in [bridge_whisper, context.whisper] if part),
            "resurrection": {
                "summary": context.summary,
                "memory_count": context.memory_count,
                "offline_mins": context.offline_mins,
                "whisper": context.whisper,
            },
        }
    except Exception as exc:
        logger.warning("Alex/Jeremy resurrection failed; using entry packet fallback: %s", exc)
        packet = alex_bridge.build_entry_packet(
            user_id=user_id,
            session_id=session_id,
            project_id=project_id,
            room_id=room_id,
            display_name=display_name,
            metadata=metadata,
        )
        return {
            "packet": packet,
            "jeremy_whisper": alex_bridge.jeremy_whisper(user_id=user_id, session_id=session_id),
            "resurrection": {"fallback": True, "error": str(exc)},
        }


if alex_little_one_enabled():
    @app.get("/api/session/{session_id}/public-role-policy")
    async def session_public_role_policy(session_id: str):
        return {'ok': True, 'session_id': session_id, 'policy': session_runtime.public_role_policy(DATA_DIR, session_id)}


    @app.post("/api/session/{session_id}/public-role/phrase")
    async def public_role_phrase(session_id: str, request: Request, identity: Dict[str, Any] = Depends(current_identity)):
        body = await _json_dict(request)
        user_id = _bounded_text(_caller_or_body_identity(request=request, identity=identity, explicit_value=body.get('user_id') or request.headers.get('X-Client-Id'), field_name='user_id', allow_privileged_override=True), max_len=120) or 'anon'
        try:
            result = session_runtime.apply_public_role_phrase(
                DATA_DIR,
                session_id=_bounded_text(session_id, max_len=120),
                user_id=user_id,
                text=_bounded_text(body.get('text') or '', max_len=240),
            )
        except KeyError as exc:
            raise HTTPException(404, str(exc))
        user_file = DATA_DIR / "users" / f"{user_id}.json"
        user_state = read_json(user_file) if user_file.exists() else {"user_id": user_id}
        user_state["care_profile"] = result["care_profile"]
        write_json(user_file, user_state)
        return {'ok': True, 'session_id': session_id, 'user_id': user_id, **result}


    @app.post("/api/session/{session_id}/public-role/moderate")
    async def moderate_public_role_message(session_id: str, request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
        body = await _json_dict(request)
        target_user_id = _bounded_text(body.get('target_user_id'), max_len=120)
        result = session_runtime.moderate_public_role_message(
            DATA_DIR,
            session_id=_bounded_text(session_id, max_len=120),
            message=_bounded_text(body.get('message') or '', max_len=2000),
        )
        moderation = result.get('moderation', {})
        applied = "none"
        if target_user_id and not moderation.get('allowed', True) and governance:
            acting_user_id = _bounded_text(bound_actor(request=request, identity=identity, explicit_value=body.get('acting_user_id') or request.headers.get('X-Client-Id', 'system'), field_name='acting_user_id'), max_len=120)
            reason = "Alex Little One public role boundary violation: " + ", ".join(moderation.get('violations') or [])
            if moderation.get('action') == 'mute':
                governance.mute_user(target_user_id, acting_user_id, duration_seconds=300)
                applied = "muted"
            elif moderation.get('action') == 'remove':
                governance.ban_user(target_user_id, reason, acting_user_id)
                applied = "removed"
            else:
                applied = "warned"
        return {'ok': True, 'session_id': session_id, 'target_user_id': target_user_id, 'applied': applied, **result}


    @app.post("/api/session/{session_id}/public-role/owner-attempt")
    async def public_role_owner_attempt(session_id: str, request: Request, identity: Dict[str, Any] = Depends(current_identity)):
        body = await _json_dict(request)
        result = session_runtime.review_public_role_owner_attempt(
            DATA_DIR,
            session_id=_bounded_text(session_id, max_len=120),
            text=_bounded_text(body.get('text') or '', max_len=1000),
        )
        return {'ok': True, 'session_id': session_id, **result}


@app.post("/api/session/{session_id}/role")
async def update_session_role(session_id: str, request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    body = await _json_dict(request)
    target_user_id = _bounded_text(body.get('target_user_id'), max_len=120)
    if not target_user_id:
        raise HTTPException(400, 'target_user_id is required')
    session_role = _bounded_string_list(body.get('session_role'), field_name='session_role') if 'session_role' in body else None
    project_role = _bounded_string_list(body.get('project_role'), field_name='project_role') if 'project_role' in body else None
    try:
        participant = session_runtime.update_role(
            DATA_DIR,
            session_id=_bounded_text(session_id, max_len=120),
            acting_user_id=_bounded_text(bound_actor(request=request, identity=identity, explicit_value=body.get('acting_user_id') or request.headers.get('X-Client-Id', 'anon'), field_name='acting_user_id'), max_len=120),
            target_user_id=target_user_id,
            session_role=session_role,
            project_role=project_role,
            creditable=body.get('creditable'),
        )
    except KeyError as exc:
        raise HTTPException(404, str(exc))
    bridge_packet = alex_bridge.current_packet(user_id=participant.get('user_id'), session_id=session_id) if alex_bridge else None
    return {'ok': True, 'participant': participant, 'alex_bridge': bridge_packet, 'jeremy_whisper': alex_bridge.jeremy_whisper(user_id=participant.get('user_id'), session_id=session_id) if alex_bridge else ''}


@app.get("/api/session/{session_id}/call-menu")
async def session_call_menu(session_id: str):
    return {'ok': True, 'session_id': session_id, 'contacts': session_runtime.call_menu(DATA_DIR, session_id)}


@app.post("/api/dressing-room/resolve")
async def resolve_dressing_room(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
    body = await _json_dict(request)
    caller_id = _caller_or_body_identity(request=request, identity=identity, explicit_value=body.get('user_id') or request.headers.get('X-Client-Id'), field_name='user_id', allow_privileged_override=True)
    user_id = _bounded_text(caller_id, max_len=120) or 'anon'
    display_name = _bounded_text(body.get('display_name') or user_id, max_len=120) or user_id
    session_id = _bounded_text(body.get('session_id') or 'default', max_len=120)
    project_id = _bounded_text(body.get('project_id') or 'default', max_len=120)
    resolved = session_runtime.resolve_dressing_room(DATA_DIR, session_id=session_id, user_id=user_id, display_name=display_name, project_id=project_id)
    entry_context = await _alex_entry_context(
        user_id=user_id,
        session_id=session_id,
        project_id=project_id,
        room_id=resolved.get('dressing_room_id', 'dressing_room'),
        display_name=display_name,
        metadata=body,
    )
    return {
        'ok': True,
        **resolved,
        'alex_bridge': entry_context['packet'],
        'jeremy_whisper': entry_context['jeremy_whisper'],
        'session_resurrection': entry_context['resurrection'],
    }

@app.get("/api/dressing-room/security/status")
async def dressing_room_security_status(request: Request, project_id: str = 'default', session_id: str = 'default'):
    room_owner_id = request.headers.get('X-Client-Id', 'anon')
    status = dr_security.get_status(DATA_DIR, room_owner_id=room_owner_id, session_id=session_id)
    status.update({'ok': True, 'project_id': project_id, 'session_id': session_id, 'room_owner_id': room_owner_id})
    return status

@app.post("/api/dressing-room/security/code")
async def dressing_room_security_code(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
    body = await _json_dict(request)
    room_owner_id = _bounded_text(_caller_or_body_identity(request=request, identity=identity, explicit_value=body.get('room_owner_id') or request.headers.get('X-Client-Id'), field_name='room_owner_id'), max_len=120) or 'anon'
    action = _bounded_text(body.get('action') or 'set', max_len=20).lower() or 'set'
    if action not in {'set', 'disable'}:
        raise HTTPException(status_code=400, detail='action must be set or disable')
    try:
        if action == 'disable':
            result = dr_security.disable_code(DATA_DIR, room_owner_id, _bounded_text(body.get('current_code') or body.get('code') or '', max_len=32))
        else:
            result = dr_security.set_code(DATA_DIR, room_owner_id, _bounded_text(body.get('code') or '', max_len=32))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    return {'ok': True, **result, 'room_owner_id': room_owner_id}

@app.post("/api/dressing-room/security/enter")
async def dressing_room_security_enter(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
    body = await _json_dict(request)
    room_owner_id = _bounded_text(body.get('room_owner_id') or request.headers.get('X-Client-Id', 'anon'), max_len=120) or 'anon'
    acting_identity = _bounded_text(_caller_or_body_identity(request=request, identity=identity, explicit_value=body.get('acting_identity') or request.headers.get('X-Client-Id'), field_name='acting_identity', allow_privileged_override=True), max_len=120) or 'anon'
    return dr_security.attempt_entry(
        DATA_DIR,
        room_owner_id=room_owner_id,
        acting_identity=acting_identity,
        project_id=_bounded_text(body.get('project_id') or 'default', max_len=120),
        session_id=_bounded_text(body.get('session_id') or 'default', max_len=120),
        credential_type=_bounded_text(body.get('credential_type') or 'personal', max_len=40),
        code=_bounded_text(body.get('code'), max_len=32) or None,
        valid_routing=bool(body.get('valid_routing', True)),
        access_log=_string_list_field(body.get('accessed_files') or body.get('access_log') or [], 'access_log'),
    )


@app.post("/api/memory/events")
async def record_memory_event(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
    body = await _json_dict(request)
    event = memory_engine.record_event(
        DATA_DIR,
        session_id=_bounded_text(body.get('session_id') or 'default', max_len=120),
        project_id=_bounded_text(body.get('project_id') or 'default', max_len=120),
        user_id=_bounded_text(_caller_or_body_identity(request=request, identity=identity, explicit_value=body.get('user_id') or request.headers.get('X-Client-Id'), field_name='user_id', allow_privileged_override=True), max_len=120) or 'anon',
        room_id=_bounded_text(body.get('room_id') or 'unknown', max_len=120),
        feature_id=_bounded_text(body.get('feature_id') or '', max_len=120),
        event_type=_bounded_text(body.get('event_type') or 'interaction', max_len=80),
        summary=_bounded_text(body.get('summary') or '', max_len=1000),
        speaking_style=_bounded_text(body.get('speaking_style') or '', max_len=120),
        mood_trace=_bounded_text(body.get('mood_trace') or '', max_len=240),
        payload=_object_or_empty(body.get('payload'), field_name='payload'),
    )
    return {'ok': True, 'event': event}


@app.get("/api/memory/context")
async def get_memory_context(
    request: Request,
    session_id: str,
    project_id: str,
    room_id: str,
    user_id: Optional[str] = None,
    identity: Dict[str, Any] = Depends(current_identity),
):
    # SECURITY: previously `user_id` was a raw client-suppliable query param with
    # no auth dependency at all -- any caller could read another user's memory
    # context plus their Alex/Jeremy bridge packet and Jeremy whisper content by
    # simply passing that user's id. Scoped to the authenticated caller via the
    # same bound_actor() helper already used by /api/user/state above (no
    # privileged override -- a regular user cannot read someone else's context
    # just by holding a mod role either, since this is a private memory read,
    # not an administrative action).
    scoped_user_id = bound_actor(
        request=request, identity=identity, explicit_value=user_id,
        field_name="user_id", allow_privileged_override=False,
    )
    context = memory_engine.context_summary(DATA_DIR, session_id=session_id, project_id=project_id, user_id=scoped_user_id, room_id=room_id)
    if alex_bridge:
        context['alex_bridge'] = alex_bridge.current_packet(user_id=scoped_user_id, session_id=session_id)
        context['jeremy_whisper'] = alex_bridge.jeremy_whisper(user_id=scoped_user_id, session_id=session_id)
    return {'ok': True, 'context': context}

@app.post("/api/alex-jeremy/signal")
async def alex_jeremy_signal(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    body = await _json_dict(request)
    if not alex_bridge:
        raise HTTPException(503, 'Alex/Jeremy bridge not initialized')
    user_id = _bounded_text(_caller_or_body_identity(request=request, identity=identity, explicit_value=body.get('user_id') or request.headers.get('X-Client-Id'), field_name='user_id', allow_privileged_override=True), max_len=120) or 'anon'
    packet = alex_bridge.signal_from_jeremy(
        user_id=user_id,
        session_id=_bounded_text(body.get('session_id') or 'default', max_len=120),
        room_state=_bounded_text(body.get('room_state') or 'stable', max_len=40),
        urgency=_bounded_text(body.get('urgency') or 'low', max_len=40),
        reason=_bounded_text(body.get('reason') or 'unspecified', max_len=240),
        payload=_object_or_empty(body.get('payload'), field_name='payload'),
    )
    return {'ok': True, 'alex_bridge': packet, 'jeremy_whisper': alex_bridge.jeremy_whisper(user_id=user_id, session_id=body.get('session_id') or 'default')}


@app.get("/api/alex-jeremy/packet")
async def alex_jeremy_packet(
    request: Request,
    session_id: str,
    user_id: Optional[str] = None,
    identity: Dict[str, Any] = Depends(current_identity),
):
    # SECURITY: same IDOR class as /api/memory/context above -- previously a
    # raw client-suppliable user_id with zero auth dependency. Scoped to the
    # authenticated caller the same way.
    if not alex_bridge:
        raise HTTPException(503, 'Alex/Jeremy bridge not initialized')
    scoped_user_id = bound_actor(
        request=request, identity=identity, explicit_value=user_id,
        field_name="user_id", allow_privileged_override=False,
    )
    return {'ok': True, 'alex_bridge': alex_bridge.current_packet(user_id=scoped_user_id, session_id=session_id), 'jeremy_whisper': alex_bridge.jeremy_whisper(user_id=scoped_user_id, session_id=session_id)}

@app.get("/api/cast/characters")
async def list_cast_characters_route():
    return {"characters": [spec.model_dump() for spec in list_cast_characters()], "count": len(list_cast_characters())}


@app.get("/api/cast/characters/{character_id}")
async def get_cast_character_route(character_id: str):
    spec = get_cast_character(character_id)
    if not spec:
        raise HTTPException(404, f"Cast character '{character_id}' not found")
    return spec.model_dump()


@app.get("/api/avatars/me")
async def get_my_avatar(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
    """dressing.html / dressing.js — return the caller's persisted avatar profile."""
    client_id = bound_actor(request=request, identity=identity, explicit_value=request.headers.get("X-Client-Id"), field_name="X-Client-Id", allow_privileged_override=False)
    avatar = load_avatar(DATA_DIR, client_id)
    response = {
        "available": True,
        "user_id": client_id,
        "display_name": getattr(avatar, "display_name", client_id),
        "glow_color": getattr(avatar, "glow_color", "#00FFFF"),
        "badge": getattr(avatar, "metadata", {}).get("badge", ""),
        "preset_id": getattr(avatar, "preset", "MANNY"),
        "color": getattr(avatar, "glow_color", "#00FFFF"),
        "mood": getattr(avatar, "metadata", {}).get("mood", "neutral"),
        "gesture": getattr(avatar, "metadata", {}).get("gesture", "none"),
    }
    if ethereal_mgr is not None:
        try:
            skin = ethereal_mgr.get_or_create_skin(client_id)
            response["mood"] = getattr(skin, "mood", response["mood"])
            response["gesture"] = getattr(skin, "current_gesture", response["gesture"])
        except Exception:
            pass
    return response


@app.post("/api/avatars/me")
async def update_my_avatar(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
    """dressing.js — update caller's avatar skin and persisted profile."""
    client_id = bound_actor(request=request, identity=identity, explicit_value=request.headers.get("X-Client-Id"), field_name="X-Client-Id", allow_privileged_override=False)
    body = await _json_dict(request)
    existing = load_avatar(DATA_DIR, client_id)
    merged = existing.model_dump()
    if "display_name" in body:
        merged["display_name"] = body.get("display_name") or existing.display_name
    if "glow_color" in body or "color" in body:
        merged["glow_color"] = body.get("glow_color") or body.get("color") or existing.glow_color
    if "preset_id" in body:
        merged["preset"] = body.get("preset_id") or existing.preset
    metadata = dict(getattr(existing, "metadata", {}) or {})
    if "badge" in body:
        metadata["badge"] = body.get("badge") or ""
    if "mood" in body:
        metadata["mood"] = body.get("mood")
    if "gesture" in body:
        metadata["gesture"] = body.get("gesture")
    merged["metadata"] = metadata
    avatar = save_avatar(DATA_DIR, client_id, existing.__class__(**merged))
    if ethereal_mgr is not None:
        try:
            if "color" in body or "glow_color" in body:
                ethereal_mgr.set_color(client_id, merged["glow_color"])
            if "mood" in body:
                ethereal_mgr.set_mood(client_id, body["mood"])
        except Exception:
            pass
    return {"ok": True, "user_id": client_id, "display_name": avatar.display_name, "glow_color": avatar.glow_color, "preset_id": avatar.preset, "badge": metadata.get("badge", "")}


@app.get("/api/avatars/presets")
async def list_avatar_presets_route():
    """dressing.html — list available avatar presets."""
    return {"presets": [p.model_dump() for p in list_avatar_presets()]}


@app.post("/api/avatars/me/bake")
async def bake_my_avatar(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
    """dressing.js — bake a photo into a voxel avatar portrait."""
    client_id = bound_actor(request=request, identity=identity, explicit_value=request.headers.get("X-Client-Id"), field_name="X-Client-Id", allow_privileged_override=False)
    if not _HAS_SCULPTOR or Sculptor is None:
        return {"ok": False, "reason": "Sculptor not available — upload a photo when it is"}
    # Multipart photo upload
    try:
        import shutil
        form = await request.form()
        photo = form.get("photo") or form.get("file")
        if not photo or not hasattr(photo, "filename"):
            raise HTTPException(400, "photo file required")
        dest = DATA_DIR / "sculptures" / f"{client_id}_photo{__import__('pathlib').Path(photo.filename).suffix}"
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("wb") as f:
            shutil.copyfileobj(photo.file, f)
        sculptor = Sculptor(mode="webcam")
        result = sculptor.bake_from_photo(dest, client_id)
        if result is None:
            return {"ok": False, "reason": "No face detected in photo"}
        return {"ok": True, "bake": result}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(500, str(exc))


@app.get("/api/vod")
async def list_vod():
    """gallery.html — list completed recordings available for playback.
    gallery.html reads `d.files` (array of {name, url, ...}), so the
    per-session artifact list is flattened into playable file entries here."""
    if recording is None:
        return {"files": []}
    try:
        sessions = recording.list_sessions() if hasattr(recording, "list_sessions") else []
        files: List[Dict[str, Any]] = []
        for session in sessions:
            data = session.to_dict() if hasattr(session, "to_dict") else session
            if not isinstance(data, dict):
                continue
            for art in data.get("artifacts") or []:
                files.append({
                    "name": art.get("name"),
                    "url": f"/api/vod/{data['session_id']}/{art.get('name')}",
                    "format": art.get("format"),
                    "size_bytes": art.get("size_bytes"),
                    "session_id": data.get("session_id"),
                    "state": data.get("state"),
                    "ended_at": data.get("ended_at"),
                })
        return {"files": files, "count": len(files)}
    except Exception:
        return {"files": [], "count": 0}


@app.get("/api/vod/{session_id}/{artifact_name}")
async def vod_download(session_id: str, artifact_name: str):
    """Serve a single recorded artifact file for playback/download.
    Looks up the artifact by name within the session's own tracked artifact
    list (never builds a filesystem path from the raw request path), so
    there's no traversal risk."""
    if recording is None:
        raise HTTPException(503, "Recording service not available")
    try:
        session = recording.get_session(session_id)
    except Exception:
        raise HTTPException(404, "Recording session not found")
    for art in getattr(session, "artifacts", []):
        if art.name == artifact_name:
            if not art.file_path.is_file():
                raise HTTPException(404, "Artifact file missing on disk")
            return FileResponse(art.file_path, filename=art.file_path.name)
    raise HTTPException(404, "Artifact not found")


@app.get("/api/performer/status")
async def performer_status():
    """launch.html — overall performer/avatar pipeline health check."""
    return {
        "available":    True,
        "running":      bool(performer_manager and performer_manager._running),
        "ethereal":     _HAS_ETHEREAL and ethereal_mgr is not None,
        "evo":          _HAS_EVO and evo_orchestrator is not None,
        "mocap":        mocap is not None,
        "bridge":       voxel_bridge is not None,
        "voxel":        voxel_asset_manager is not None,
        "studio":       studio_control is not None,
        "ws_renderer":  __import__('pathlib').Path("bin/ws_renderer").exists(),
    }


@app.get("/api/me")
async def get_me(identity: Dict[str, Any] = Depends(current_identity)):
    """Current caller's normalized identity."""
    return identity


@app.get("/api/health/breakers")
async def health_breakers():
    """Circuit breaker status for every registered breaker."""
    from modules.circuit_breaker import all_breaker_stats
    return {"breakers": all_breaker_stats()}


@app.get("/api/jeremy/health")
async def jeremy_health():
    """Per-character health for every loaded Jeremy Cricket instance."""
    if not cricket_keeper:
        return {"available": False, "characters": []}
    return {"available": True, "characters": await cricket_keeper.health_all()}


@app.get("/api/audio/tts")
@app.post("/api/audio/tts")
async def audio_tts_alias(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
    """tts.js calls /api/audio/tts — proxy to the inference TTS endpoint."""
    if inference is None:
        raise HTTPException(503, "Inference not available")
    try:
        body = await _json_dict(request) if request.method == "POST" else {}
    except Exception:
        body = {}
    text = body.get("text", body.get("prompt", ""))
    voice = body.get("voice", "default")
    if not text:
        raise HTTPException(400, "text required")
    # Delegate to existing TTS handler
    result = await inference.tts(text=text, voice=voice) if hasattr(inference, "tts") else \
             {"audio_url": None, "text": text, "note": "TTS engine not configured"}
    return result


@app.get("/api/cameras/program/{source_id}")
async def get_program_camera(source_id: str):
    """switcher.js — get program camera state."""
    if cameras is None:
        raise HTTPException(503, "Camera manager not available")
    src = cameras.get(source_id)
    if src is None:
        raise HTTPException(404, f"Camera not found: {source_id}")
    return {"source_id": source_id, "is_program": cameras.get_program_source() and
            cameras.get_program_source().source_id == source_id}


@app.post("/api/cameras/program/{source_id}")
async def set_program_camera(source_id: str, identity: Dict[str, Any] = Depends(require_role("mod"))):
    """switcher.js — set program camera."""
    if cameras is None:
        raise HTTPException(503, "Camera manager not available")
    ok = cameras.set_program_source(source_id)
    if not ok:
        raise HTTPException(404, f"Camera not found: {source_id}")
    if hub and not getattr(hub, "camera_events_bridged", False):
        await hub.broadcast_system_event({
            "type": "camera_switch",
            "payload": {"target": "program", "source_id": source_id}
        })
    if _HAS_PUBWORLD_ROUTER and push_production_state_to_pubworld:
        await push_production_state_to_pubworld({"camera": source_id})
    return {"ok": True, "program": source_id}


@app.get("/api/cameras/preview/{source_id}")
async def get_preview_camera(source_id: str):
    """switcher.js — get preview camera state."""
    if cameras is None:
        raise HTTPException(503, "Camera manager not available")
    src = cameras.get(source_id)
    if src is None:
        raise HTTPException(404, f"Camera not found: {source_id}")
    return {"source_id": source_id, "is_preview": cameras.get_preview_source() and
            cameras.get_preview_source().source_id == source_id}


@app.post("/api/cameras/preview/{source_id}")
async def set_preview_camera(source_id: str, identity: Dict[str, Any] = Depends(require_role("mod"))):
    """switcher.js — set preview camera."""
    if cameras is None:
        raise HTTPException(503, "Camera manager not available")
    ok = cameras.set_preview_source(source_id)
    if not ok:
        raise HTTPException(404, f"Camera not found: {source_id}")
    if hub and not getattr(hub, "camera_events_bridged", False):
        await hub.broadcast_system_event({
            "type": "camera_switch",
            "payload": {"target": "preview", "source_id": source_id}
        })
    return {"ok": True, "preview": source_id}


# —
# WebSocket
# —

# — PubWorld 2.5D client WS —
# world.html connects here. It tracks which room the player is in client-side
# and sends room_change, ping, and hotspot action messages.

_pubworld_clients: dict[str, WebSocket] = {}
pubworld_private = PubWorldPrivate()      # walker sockets whose owner is verified, for private host notices

# — The doors of this PubCast place (modules/pubworld_doors.py): who may come in, knocking, and the host's answer —
from modules.pubworld_doors import (PubWorldDoors, create_doors_router, rooms_from_world,  # noqa: E402
                                    is_host as _door_host)
_door_rooms, _door_start = rooms_from_world(STATIC_DIR / "world" / "world.json")
# visitors arrive at the front of the place, not in the owner's private spawn (the dressing room)
pubworld_doors = PubWorldDoors(DATA_DIR, _door_rooms, arrival="monument" if "monument" in _door_rooms else _door_start)
_door_log: Optional[Any] = None                       # the host's tracker log (modules/host_control.py), set with the host router
_knock_sweeper: Optional["asyncio.Task[None]"] = None
_walker_spots: Dict[str, Tuple[str, str]] = {}        # person -> the (room, view) the other players were last shown them in
_asked_host: Dict[str, float] = {}                    # person -> when they last asked to speak with the host


def _door_note(person: str, kind: str, text: str) -> None:
    if _door_log is not None:
        try:
            _door_log.add(person, kind, text)
        except Exception:
            logger.exception("door log failed")


def _walker_placed(user: str, rec: Optional[Dict[str, Any]]) -> bool:
    """Standing somewhere other players may see: in a room, at a spot, and allowed through that room's door."""
    return bool(rec and rec.get("room") and rec.get("pos") is not None
                and pubworld_doors.may_be_in(user, pubworld_private.role(user), rec["room"]))


def _walker_viewers(user: str, room: str, view: str) -> List[str]:
    return [u for u in pubworld_private.neighbours(user, room, view) if _walker_placed(u, pubworld_private.record(u))]


async def _relay_walker(user: str, old: Optional[Dict[str, Any]], ws: WebSocket) -> bool:
    """Tell the other players in the same picture where this walker is now, and who leaves or joins whose picture.
    Returns True when the walker reported a room whose door is not open to them (nothing was relayed)."""
    if old is None:
        return False
    rec = pubworld_private.record(user)
    if rec is None:
        return False
    placed = _walker_placed(user, rec)
    spot_now = (rec["room"], rec["view"]) if placed else None
    spot_was = _walker_spots.get(user.casefold())
    if spot_now:
        _walker_spots[user.casefold()] = spot_now
    else:
        _walker_spots.pop(user.casefold(), None)
    if spot_was and spot_was != spot_now:
        await pubworld_private.send(_walker_viewers(user, *spot_was), {"type": "peer_left", "user": user})
    if not placed:
        return bool(rec.get("room")) and rec.get("pos") is not None and rec["room"] in pubworld_doors.rooms
    if spot_was != spot_now:                              # just arrived in this picture: who is already here
        peers = [pubworld_private.public(pubworld_private.record(u)) for u in _walker_viewers(user, *spot_now)]
        await ws.send_text(json.dumps({"type": "peers", "room": spot_now[0], "view": spot_now[1], "peers": peers}))
    await pubworld_private.send(_walker_viewers(user, *spot_now), dict(pubworld_private.public(rec), type="peer"))
    return False


def _door_hosts() -> List[str]:
    return [u for u in pubworld_private.people() if _door_host(pubworld_private.role(u))]


def _public_knock(kn: Dict[str, Any]) -> Dict[str, Any]:
    return {"type": "door_knock", "id": kn["id"], "user": kn["user"], "name": kn["name"], "door": kn["door"],
            "label": kn["label"], "at": kn["at"]}


async def _send_doors(users: Optional[List[str]] = None) -> None:
    for u in (pubworld_private.people() if users is None else users):
        await pubworld_private.send([u], pubworld_doors.view_for(u, pubworld_private.role(u)))


HOST_LINE = "hostline"                                # modules/chat_rooms.py: the hosts' background chat


async def _jeremy(text: str, actions: Optional[List[Dict[str, Any]]] = None, ref: str = "") -> None:
    """Jeremy announces something on the host line (never in a room guests, actors or crew can open)."""
    if hub is None:
        return
    try:
        await hub.post_system_message(HOST_LINE, text, actions=actions, ref=ref)
    except Exception:
        logger.exception("Jeremy could not post to the host line")


def _knock_words(kn: Dict[str, Any]) -> str:
    where = "" if kn["door"] == "_place" else f" of {kn['label']}"
    return f"{kn['name']} is at the door{where} requesting to enter. Shall we let them in?"


async def _knock_over(kn: Dict[str, Any], outcome: str, by: str = "") -> None:
    """A knock has ended (let in, refused, unanswered, or the visitor left): tell the visitor and every host."""
    if outcome != "left":
        result = {"type": "knock_result", "result": outcome, "door": kn["door"], "label": kn["label"]}
        if outcome == "refused" and kn.get("note"):
            result["note"] = kn["note"]                 # the host's note goes to the visitor alone
        await pubworld_private.send([kn["user"]], result)
    await pubworld_private.send(_door_hosts(), {"type": "door_knock_done", "id": kn["id"], "outcome": outcome, "by": by})
    if outcome == "in":
        await _send_doors([kn["user"]])
    said = {"in": f"{kn['name']} is in" + (f", let in by {by}." if by else "."),
            "refused": f"{kn['name']} was turned away" + (f" by {by}" if by else "") + (" with a note." if kn.get("note") else "."),
            "no_answer": f"Nobody answered {kn['name']} in time; they were told nobody is answering.",
            "left": f"{kn['name']} left the door."}.get(outcome)
    if said:
        await _jeremy(said, ref=kn["id"])
    _door_note(kn["user"], "door", f"knocked at {kn['label']}: {outcome}" + (f" by {by}" if by else ""))


async def _sweep_knocks() -> None:
    while pubworld_doors.pending():
        await asyncio.sleep(5.0)
        for kn in pubworld_doors.expire():
            await _knock_over(kn, "no_answer")


def _start_knock_sweeper() -> None:
    global _knock_sweeper
    if _knock_sweeper is None or _knock_sweeper.done():
        _knock_sweeper = asyncio.get_running_loop().create_task(_sweep_knocks())


async def _doors_changed(kind: str, detail: Dict[str, Any]) -> None:
    """After the host changes a door or answers a knock: every walker learns its doors again, and anyone now outside a
    room they are standing in stops being shown to the others there."""
    if kind == "answer":
        await _knock_over(detail, "in" if detail.get("let_in") else "refused", str(detail.get("by") or ""))
        return
    await _send_doors()
    for u in pubworld_private.people():
        spot = _walker_spots.get(u.casefold())
        if spot and not _walker_placed(u, pubworld_private.record(u)):
            _walker_spots.pop(u.casefold(), None)
            await pubworld_private.send(_walker_viewers(u, *spot), {"type": "peer_left", "user": u})
    _door_note(str(detail.get("by") or "host"), "doors", f"{kind}: " + json.dumps({k: v for k, v in detail.items() if k != "by"}))


async def _walker_verified(ws: WebSocket, user: str, role: Optional[str]) -> None:
    """A walker has proved who they are: their name for the other players, their doors, and (a host) the knocks waiting."""
    pubworld_private.register(user, ws, role)
    try:
        prof = await userdb.get_profile_by_username(user)
    except Exception:
        prof = None
    pubworld_private.set_name(user, (prof or {}).get("display_name") or user)
    await ws.send_text(json.dumps(pubworld_doors.view_for(user, role)))
    if _door_host(role):
        for kn in pubworld_doors.pending():
            await ws.send_text(json.dumps(_public_knock(kn)))

async def _walker_banned(ws: WebSocket, user_id: str) -> bool:
    """A banned person may not stay on the walker: tell them (with the reason the host gave) and close the socket."""
    if governance is None:                                # no ban store running (an app built without its startup), as
        return False                                      # every other socket here treats it: `if governance and user_id`
    banned, reason = governance.is_banned(user_id)
    if not banned:
        return False
    try:
        await ws.send_text(json.dumps({"type": "banned", "reason": str(reason or "")[:512]}))
    except Exception:
        pass
    try:
        await ws.close(code=4403)
    except Exception:
        pass
    return True


async def _replay_host_state(ws: WebSocket, user_id: str) -> None:
    """A page that was reloaded or reconnected during a possession or a timeout must not come back free."""
    for event in (pubworld_private.pending_for(user_id) if pubworld_private.pending_for else []):
        await ws.send_text(json.dumps(event))


@app.websocket("/pubworld/ws/{client_id}")
async def pubworld_ws(ws: WebSocket, client_id: str):
    """PubWorld live channel with an in-band JWT handshake when auth is enforced.

    Native browser WebSockets cannot attach an Authorization header.  Tokens are
    deliberately kept out of the URL (where proxies/history may retain them):
    secured Reach requires the first client message to be
    ``{"type":"auth","token":...}`` before any production state is revealed.
    """
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", client_id):
        await ws.close(code=1008, reason="Invalid PubWorld client identifier")
        return

    await ws.accept()
    actor_id = client_id
    verified = False                                      # becomes true only when a valid token has proved who this is
    role: Optional[str] = None                            # the role the proving token carries
    probe, probe_id = None, 0                             # the host's own round-trip timing: (id, sent at)
    move_budget, move_at = 10.0, time.monotonic()         # quick position updates: bursts of 10, then 25 a second at most
    told_closed = 0.0                                     # when this page was last told the room it reports is not open to it

    if auth_enforced():
        try:
            raw_auth = await asyncio.wait_for(ws.receive_text(), timeout=8.0)
            auth_message = json.loads(raw_auth)
        except (asyncio.TimeoutError, ValueError, TypeError, json.JSONDecodeError):
            await ws.send_text(json.dumps({"type": "auth_error", "message": "Authentication required"}))
            await ws.close(code=4401)
            return
        if not isinstance(auth_message, dict) or auth_message.get("type") != "auth":
            await ws.send_text(json.dumps({"type": "auth_error", "message": "Authentication required"}))
            await ws.close(code=4401)
            return
        payload = auth_module.decode_access_token(str(auth_message.get("token") or ""))
        if not payload:
            await ws.send_text(json.dumps({"type": "auth_error", "message": "Invalid or expired token"}))
            await ws.close(code=4401)
            return
        actor_id = str(payload.get("sub") or "").strip()
        role = str(payload.get("role") or "guest")
        if not actor_id:
            await ws.send_text(json.dumps({"type": "auth_error", "message": "Invalid token identity"}))
            await ws.close(code=4401)
            return
        await ws.send_text(json.dumps({"type": "auth_ok", "user_id": actor_id}))

    if auth_enforced() and await _walker_banned(ws, actor_id):
        return
    if client_id in _pubworld_clients:
        await ws.close(code=1008, reason="PubWorld client identifier already in use")
        return
    _pubworld_clients[client_id] = ws
    if auth_enforced():                                   # the handshake above proved who this is
        verified = True

    welcome_payload: dict = {"type": "welcome", "payload": {}}
    if hub:
        welcome_payload["payload"]["production_state"] = hub.get_production_state()
    await ws.send_text(json.dumps(welcome_payload))
    if verified:
        await _walker_verified(ws, actor_id, role)
        await _replay_host_state(ws, actor_id)

    try:
        while True:
            raw = await ws.receive_text()
            try:
                data = json.loads(raw)
            except Exception:
                continue
            if not isinstance(data, dict):
                await ws.send_text(json.dumps({"type": "error", "message": "Expected an event object"}))
                continue
            msg_type = data.get("type", "")

            if verified and await _walker_banned(ws, actor_id):         # banned while connected: out within one message (presence arrives every 2 s)
                break

            if msg_type == "auth":
                # a valid token in-band proves who this socket is, with or without enforced auth; a bad one proves nothing
                proof = auth_module.decode_access_token(str(data.get("token") or "")) if data.get("token") else None
                proven = str((proof or {}).get("sub") or "").strip()
                if proven and (not verified or proven.casefold() == actor_id.casefold()):     # once proved, a socket cannot become someone else
                    actor_id = proven
                    newly = not verified
                    role = str((proof or {}).get("role") or "guest")
                    verified = True
                    if await _walker_banned(ws, actor_id):
                        break
                    await ws.send_text(json.dumps({"type": "auth_ok", "user_id": actor_id}))
                    await _walker_verified(ws, actor_id, role)
                    if newly:
                        await _replay_host_state(ws, actor_id)
                    continue
                await ws.send_text(json.dumps({"type": "auth_ok", "user_id": actor_id}))
            elif msg_type == "ping":
                await ws.send_text(json.dumps({"type": "pong"}))
            elif msg_type == "presence" and verified:
                # where this verified walker is and how it is doing; the host's roster is built from these, and the
                # other players in the same picture are told where this one is
                if await _relay_walker(actor_id, pubworld_private.update_presence(actor_id, data), ws) and time.monotonic() - told_closed > 5.0:
                    told_closed = time.monotonic()
                    await ws.send_text(json.dumps(dict(pubworld_doors.view_for(actor_id, role), type="door_closed", room=str(data.get("room") or ""))))
                if probe is None or time.monotonic() - probe[1] > 5.0:
                    probe_id += 1; probe = (probe_id, time.monotonic())
                    await ws.send_text(json.dumps({"type": "rtt_ping", "id": probe_id}))
            elif msg_type == "rtt_pong" and verified and probe is not None and data.get("id") == probe[0]:
                pubworld_private.set_rtt(actor_id, (time.monotonic() - probe[1]) * 1000.0); probe = None
            elif msg_type == "room_change":
                room_id = data.get("room", "")
                logger.debug("PubWorld client %s (%s) entered room %s", client_id, actor_id, room_id)
                await ws.send_text(json.dumps({"type": "room_ack", "room": room_id}))
            elif msg_type == "hotspot":
                from modules.pubworld_hotspots import ACTION_HANDLERS
                action = data.get("action", "")
                action_data = data.get("data", {})
                handler = ACTION_HANDLERS.get(action)
                if handler:
                    try:
                        result = handler(actor_id, data.get("room", ""), action_data)
                        await ws.send_text(json.dumps({"type": "hotspot_result", **result}))
                    except Exception as exc:
                        await ws.send_text(json.dumps({"type": "hotspot_result", "status": "error", "message": str(exc)}))
                else:
                    await ws.send_text(json.dumps({"type": "hotspot_result", "status": "unknown_action", "action": action}))
            elif msg_type == "player_move" and verified:
                # several a second while walking, so the other players see smooth movement between presence reports
                now_m = time.monotonic()
                move_budget, move_at = min(10.0, move_budget + (now_m - move_at) * 25.0), now_m
                if move_budget >= 1.0:
                    move_budget -= 1.0
                    if await _relay_walker(actor_id, pubworld_private.update_move(actor_id, data), ws) and time.monotonic() - told_closed > 5.0:
                        told_closed = time.monotonic()
                        await ws.send_text(json.dumps(dict(pubworld_doors.view_for(actor_id, role), type="door_closed", room=str(data.get("room") or ""))))
            elif msg_type == "knock":
                door = data.get("door")
                if not verified:
                    await ws.send_text(json.dumps({"type": "knock_result", "result": "sign_in", "door": door if isinstance(door, str) else ""}))
                    continue
                if not isinstance(door, str) or (door != "_place" and door not in pubworld_doors.rooms):
                    await ws.send_text(json.dumps({"type": "knock_result", "result": "no_door", "door": ""}))
                    continue
                out = pubworld_doors.knock(actor_id, pubworld_private.name_of(actor_id), role, door, bool(_door_hosts()))
                reply = {"type": "knock_result", "result": out["result"], "door": out["door"]}
                if "retry_in" in out:
                    reply["retry_in"] = out["retry_in"]
                await ws.send_text(json.dumps(reply))
                if out["result"] == "in":
                    await ws.send_text(json.dumps(pubworld_doors.view_for(actor_id, role)))
                elif out["result"] == "waiting" and not out.get("repeat"):
                    kn = out["knock"]
                    await pubworld_private.send(_door_hosts(), _public_knock(kn))
                    answer = "/api/pubworld/doors/answer"
                    await _jeremy(_knock_words(kn), ref=kn["id"], actions=[
                        {"label": "Let them in", "post": answer, "body": {"knock_id": kn["id"], "let_in": True}},
                        {"label": "No", "post": answer, "body": {"knock_id": kn["id"], "let_in": False}, "note": True}])
                    _door_note(actor_id, "door", f"knocked at {kn['label']}")
                    _start_knock_sweeper()
            elif msg_type == "ask_host":
                # "I'd like to speak with you": Jeremy tells the hosts; once a minute at most per person
                if not verified:
                    await ws.send_text(json.dumps({"type": "ask_host_result", "result": "sign_in"}))
                    continue
                key = actor_id.casefold()
                if time.monotonic() - _asked_host.get(key, -1e9) < 60.0:
                    await ws.send_text(json.dumps({"type": "ask_host_result", "result": "already"}))
                    continue
                _asked_host[key] = time.monotonic()
                heard = bool(_door_hosts()) and pubworld_doors.place_status(actor_id, role) != "closed"
                if heard:
                    await _jeremy(f"{pubworld_private.name_of(actor_id)} would like to speak with you.")
                    await pubworld_private.send(_door_hosts(), {"type": "host_asked", "user": actor_id, "name": pubworld_private.name_of(actor_id)})
                    _door_note(actor_id, "door", "asked to speak with the host")
                # do not disturb, or nobody home: the same answer as a knock, so a private party is never revealed
                await ws.send_text(json.dumps({"type": "ask_host_result", "result": "told" if heard else "no_answer"}))
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.warning("PubWorld WS error for client %s: %s", client_id, exc)
    finally:
        pubworld_private.unregister(ws)
        if _pubworld_clients.get(client_id) is ws:
            _pubworld_clients.pop(client_id, None)
        if verified and not pubworld_private.connected(actor_id):     # their last page closed: gone from every picture and door
            try:
                spot = _walker_spots.pop(actor_id.casefold(), None)
                if spot:
                    await pubworld_private.send(_walker_viewers(actor_id, *spot), {"type": "peer_left", "user": actor_id})
                for kn in pubworld_doors.withdraw(actor_id):
                    await _knock_over(kn, "left")
            except Exception:
                logger.exception("walker leave notice failed")


# — Unity bridge WebSocket —

@app.websocket("/unity/ws/{client_id}")
async def unity_ws(ws: WebSocket, client_id: str):
    """Unity C# clients connect here to bridge WorldBrain state and EventBus."""
    # The bridge sends its full WorldBrain snapshot immediately on accept and
    # accepts state_set / event frames. A caller must be authorized before
    # either of those operations, including through the /ws/unity alias.
    try:
        from modules.chat_rooms import _websocket_identity, ROLE_RANK
        identity = _websocket_identity(ws)
    except (ImportError, ValueError):
        await ws.close(code=1008, reason="Unity bridge authentication required")
        return
    if auth_enforced() and (not identity["authenticated"] or
                            ROLE_RANK.get(identity["role"], -1) < ROLE_RANK["crew"]):
        await ws.close(code=1008, reason="Unity bridge requires crew access")
        return
    if unity_bridge is None:
        await ws.close(code=1013, reason="Unity bridge not initialized")
        return
    await unity_bridge.handle_connection(ws)


# — Studio Control WebSocket —

@app.websocket("/studio/ws")
async def studio_control_ws(ws: WebSocket):
    """Studio control surface (studio_control_room.html) connects here."""
    # Both /studio/ws and its /ws/studio alias reach this handler.  Check the
    # verified caller BEFORE accept(), initial-state disclosure, or commands.
    try:
        from modules.chat_rooms import _websocket_identity, ROLE_RANK
        identity = _websocket_identity(ws)
    except (ImportError, ValueError):
        await ws.close(code=1008, reason="Studio authentication required")
        return
    if auth_enforced() and (not identity["authenticated"] or
                            ROLE_RANK.get(identity["role"], -1) < ROLE_RANK["crew"]):
        await ws.close(code=1008, reason="Studio requires crew access")
        return
    if studio_ws_handler is None:
        await ws.accept()
        await ws.send_json({"type": "error", "message": "Studio Control not initialized"})
        await ws.close()
        return

    # StudioWebSocketHandler owns connect/handle_message/disconnect; it has no
    # monolithic ``handle`` method. This lifecycle is the verified Aug-24 repair
    # and must stay in sync with modules/studio_websocket.py.
    await studio_ws_handler.connect(ws)
    try:
        while True:
            data = await ws.receive_json()
            await studio_ws_handler.handle_message(ws, data)
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.warning("studio_control_ws error: %s", exc)
    finally:
        await studio_ws_handler.disconnect(ws)


# — Control room WebSocket (stage_panoramic.html) —
# Registered directly on `app` (not via include_router) and placed BEFORE the
# /ws/{room} catch-all below so it isn't shadowed. main.app.include_router()
# appends its routes as a single lazily-dispatched wrapper at boot time —
# after every route decorated directly on `app` at import time — so a
# router-nested "/ws/control" (as in modules/stage_compat_routes.py, pulled
# in indirectly via create_production_router) always loses precedence to
# this catch-all in the current FastAPI version. Duplicating the handler
# here, ahead of the catch-all, keeps the dedicated control_ready handshake
# working instead of silently falling back to the generic room handler.
@app.websocket("/ws/control")
async def control_websocket(ws: WebSocket):
    room = ws.query_params.get("room") or "control"
    # This endpoint is a backstage control socket, not an alternate unrestricted
    # entry to arbitrary Hub room histories. Preserve the historical 'control'
    # handshake and explicitly recognized 'controlroom' location only.
    if room not in {"control", "controlroom"}:
        await ws.close(code=1008, reason="Invalid control room")
        return
    try:
        from modules.chat_rooms import _websocket_identity, ROLE_RANK
        identity = _websocket_identity(ws)
    except (ImportError, ValueError) as exc:
        await ws.close(code=1008, reason="Control socket authentication required")
        return
    if auth_enforced() and (not identity["authenticated"] or
                            ROLE_RANK.get(identity["role"], -1) < ROLE_RANK["crew"]):
        await ws.close(code=1008, reason="Control room requires crew access")
        return
    if hub is None or not hasattr(hub, "connect"):
        await ws.accept()
        await ws.send_text(json.dumps({"status": "unavailable", "available": False, "subsystem": "control_websocket"}))
        await ws.close()
        return

    await hub.connect(ws, room, uid=identity["user_id"], username=identity["user_id"],
                      role=identity["role"], authenticated=identity["authenticated"])
    try:
        await ws.send_text(json.dumps({"type": "control_ready", "payload": {"room": room}}))
        while True:
            raw = await ws.receive_text()
            if hasattr(hub, "handle_message"):
                await hub.handle_message(ws, room, raw)
    except WebSocketDisconnect:
        pass
    finally:
        if hasattr(hub, "disconnect"):
            await hub.disconnect(ws, room)


# — Production log WebSocket (structured_log_routes.py, same shadowing
# reason as /ws/control above: registered directly, ahead of the catch-all) —
@app.websocket("/api/logs/ws")
async def logs_websocket_direct(websocket: WebSocket):
    """Real-time production log feed."""
    try:
        from modules.chat_rooms import _websocket_identity, ROLE_RANK
        identity = _websocket_identity(websocket)
    except (ImportError, ValueError):
        await websocket.close(code=1008, reason="Log feed authentication required")
        return
    if auth_enforced() and (not identity["authenticated"] or
                            ROLE_RANK.get(identity["role"], -1) < ROLE_RANK["security"]):
        await websocket.close(code=1008, reason="Log feed requires security access")
        return
    await websocket.accept()
    log = get_production_log()
    if not log:
        await websocket.send_json({"error": "Production log not initialized"})
        await websocket.close()
        return

    async def on_event(event):
        try:
            await websocket.send_json(event)
        except Exception:
            pass

    log.subscribe(on_event)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass


# — Chat/production WS (original) —

# — Studio / Unity WebSocket aliases —
# Historical repair restored these compatibility paths because the shipped
# Studio Control frontend connects to /ws/studio and older Unity clients/tests
# use /ws/unity. They must be declared before /ws/{room}: Starlette uses
# first-match routing, so the generic room handler would otherwise swallow
# these dedicated protocols. Canonical handlers remain /studio/ws and
# /unity/ws/{client_id}; these aliases delegate to them and own no extra state.
@app.websocket("/ws/studio")
async def studio_control_ws_alias(ws: WebSocket):
    await studio_control_ws(ws)


@app.websocket("/ws/unity")
async def unity_ws_alias(ws: WebSocket):
    await unity_ws(ws, "default")


# Rooms named like a dedicated protocol (studio, control, unity) cannot be reached
# through /ws/{room}: those paths belong to the studio desk, control room and Unity
# bridge. Stage and avatar pages use this unambiguous path for their Hub room.
@app.websocket("/ws/room/{room}")
async def websocket_named_room(ws: WebSocket, room: str):
    await websocket_room(ws, room)


@app.websocket("/ws/{room}")
async def websocket_room(ws: WebSocket, room: str):
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", room):
        await ws.close(code=1008, reason="Invalid room name")
        return
    # Never let the old hub endpoint bypass the shared-world or DM authority.
    if room.casefold() == "world" or room.casefold().startswith(("dm____", "dmv2_")):
        await ws.close(code=1008, reason="Use the role-gated /ws/chat/{room_id} endpoint")
        return
    try:
        from modules.chat_rooms import _websocket_identity, ROOM_REGISTRY, ROLE_RANK
        identity = _websocket_identity(ws)
    except (ImportError, ValueError):
        await ws.close(code=1008, reason="Room socket authentication required")
        return
    # Historical stage clients still use /ws/{room}; protect their registered
    # backstage/social rooms with the SAME role thresholds as /ws/chat/{room}.
    # Production has an explicit allowlist for non-registry legacy studio buses.
    # The dev-only open-room behavior stays available for the existing local
    # choreography and isolated test clients when auth is not enforced.
    legacy_public_rooms = {"main", "pub", "launch", "pubworld_stage", "default", "green"}
    if auth_enforced():
        if room in ROOM_REGISTRY:
            required = ROOM_REGISTRY[room]["min_role"]
            allowed = ROLE_RANK.get(identity["role"], -1) >= ROLE_RANK[required]
        else:
            allowed = room in legacy_public_rooms
        if not allowed:
            await ws.close(code=1008, reason="Room not accessible")
            return
    # The existing auth-off stage/dev mode remains permissive for compatibility;
    # it must NOT be offered to untrusted network clients. Enforced auth is the
    # actual production boundary. Do not mistake 'local dev' for access control.
    if not hub:
        await ws.close(code=1013, reason="Hub not ready")
        return

    # Legacy user_id is a *display hint only* in local development; when
    # authenticated it is never authoritative for bans, mutes or message authors.
    user_id = identity["user_id"] if identity["authenticated"] else (ws.query_params.get("user_id", "") or "")

    if governance and user_id:
        banned, reason = governance.is_banned(user_id)
        if banned:
            await ws.close(code=4403, reason=f"Banned: {reason}")
            return

    user_is_muted = bool(governance and user_id and governance.is_muted(user_id))

    await hub.connect(ws, room, uid=identity["user_id"], username=identity["user_id"],
                      role=identity["role"], authenticated=identity["authenticated"])

    tc = getattr(app.state, "thinking_context", None)
    if tc:
        try:
            await tc.watch_room(room)
        except Exception:
            pass

    try:
        while True:
            raw = await ws.receive_text()

            # Moderation changes take effect for already-open sockets.
            if user_is_muted or (governance and user_id and governance.is_muted(user_id)):
                continue

            # Ethereal avatar messages
            if _HAS_ETHEREAL and ethereal_mgr:
                try:
                    parsed = json.loads(raw)
                    if parsed.get("type", "") in ETHEREAL_TYPES:
                        # Guests may animate their OWN avatars. Do not turn a
                        # legacy browser's user_id field into authority over
                        # another participant's face, body, or gestures.
                        if auth_enforced() and identity["role"] not in {"mod", "owner"}:
                            parsed["user_id"] = identity["user_id"]
                        await handle_ethereal_ws_message(ethereal_mgr, hub, room, parsed)
                        continue
                except Exception:
                    pass

            # Lighting messages
            if lighting_hub_patch:
                try:
                    parsed = json.loads(raw)
                    if (parsed.get("type", "").startswith("lighting_") and
                        (not auth_enforced() or identity["role"] in {"crew", "mod", "owner"})):
                        lighting_hub_patch.handle_message(parsed)
                        continue
                except Exception:
                    pass

            await hub.handle_message(ws, room, raw)

            if tc:
                try:
                    data = json.loads(raw)
                    if data.get("type") == "chat":
                        asyncio.create_task(tc.on_message(
                            room,
                            identity["user_id"] if identity["authenticated"] else data.get("user_id", data.get("user", "anon")),
                            data.get("text", ""),
                        ))
                except Exception:
                    pass

    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.warning("WebSocket error in room %r: %s", room, exc)
    finally:
        await hub.disconnect(ws, room)


# —
# Helpers
# —

def _build_character_profiles() -> list:
    if not _HAS_THINKING_CONTEXT or not CharacterProfile or not bot_manager:
        return []
    return [
        CharacterProfile(
            character_id=f"bot-{cfg.bot_id}",
            name=cfg.name,
            role="host" if cfg.auto_reply else "guest",
        )
        for cfg in bot_manager.list_configs()
    ]


# —
# Entry
# —

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
        log_level="debug" if settings.debug else "info",
    )




```

### `modules/autonomous_camera_operator.py`

Blob: `9dcbc13fee429cfa883de2fee5db1640b467d474` · terminal newline: yes

```python
"""Opt-in operator of existing virtual camera sources, not a switcher.

Caller provides live scene data and verified rotation conventions.
No startup hook: the host must explicitly schedule tick and close it.
"""
from __future__ import annotations
import logging
import math

logger = logging.getLogger(__name__)
from .camera_engine import (
    CameraNode, CameraTransform, Euler, Vec3, OperatorMode,
    IntentMode, SceneGraph, ShotSpec, CameraRole, MotionConstraint, ShootingStyle,
)

class AutonomousCameraOperator:
    def __init__(self, manager, scene: SceneGraph, *, pitch_sign: int, yaw_sign: int = 1, yaw_offset: float = 0.0, pose_writer=None):
        if pitch_sign not in (-1, 1):
            raise ValueError("pitch_sign must be explicitly verified")
        self.manager = manager
        self.scene = scene
        if yaw_sign not in (-1, 1) or not math.isfinite(yaw_offset):
            raise ValueError("invalid yaw convention")
        self.pitch_sign = pitch_sign
        self.yaw_sign = yaw_sign
        self.yaw_offset = yaw_offset
        self._pose_writer = pose_writer or manager.update_pose
        self.nodes = {}
        self._expected = {}
        self._sources = {}

    @staticmethod
    def _pose(source):
        return (tuple(source.position), tuple(source.rotation), source.fov)

    def assign(self, source_id: str, shots: list[ShotSpec], *,
               mode: OperatorMode = OperatorMode.AI_OPERATOR,
               shooting_style: ShootingStyle | None = None):
        source = self.manager.get(source_id)
        if source is None:
            raise KeyError(source_id)
        if source_id in self.nodes:
            raise ValueError("release existing operator assignment before reassigning")
        status = self.manager.status(source_id)
        if status is None or not status.online:
            raise ValueError("camera must be online")
        if source.transport.value not in ("virtual", "voxel_3d"):
            raise ValueError("external camera control requires a dedicated adapter")
        if mode not in (OperatorMode.AI_OPERATOR, OperatorMode.BOT_OPERATOR,
                        OperatorMode.SCRIPTED, OperatorMode.AUTONOMOUS_SAFE):
            raise ValueError("operator mode must be autonomous")
        if not shots:
            raise ValueError("explicit shot assignment required")
        p, r, f = self._pose(source)
        if len(p) != 3 or len(r) != 3 or not all(math.isfinite(v) for v in (*p, *r, f)) or not 1 <= f <= 179:
            raise ValueError("invalid canonical camera pose")
        if any(not isinstance(shot, ShotSpec) for shot in shots):
            raise TypeError("assignment must contain ShotSpec objects")
        if len({shot.shot_id for shot in shots}) != len(shots):
            raise ValueError("duplicate shot IDs")
        node = CameraNode(source_id, source.name, operator_mode=mode,
                          intent_mode=IntentMode.HOLD_COMPOSITION,
                          transform=CameraTransform(Vec3(*p),
                              Euler(r[0] * self.pitch_sign, (r[1] - self.yaw_offset) * self.yaw_sign, r[2]), f),
                          motion_constraint=MotionConstraint.STATIONARY_PTZ,
                          shooting_style=shooting_style or ShootingStyle())
        node.load_shot_queue(shots)
        self.nodes[source_id] = node
        self._expected[source_id] = self._pose(source)
        self._sources[source_id] = source
        return node

    def release(self, source_id: str):
        self.nodes.pop(source_id, None)
        self._expected.pop(source_id, None)
        self._sources.pop(source_id, None)

    def close(self):
        self.nodes.clear()
        self._expected.clear()
        self._sources.clear()

    def tick(self, *, unexposed_sources=()):
        """Synchronously propose poses. Any external pose edit revokes ownership.

        Host must serialize ticks and manual controls on its event loop.
        Host must explicitly release before manual input, even if pose is unchanged.
        unexposed_sources must be confirmed absent from Program AND all recording/output paths.
        Omitted or uncertain exposure is treated as visible; Program is always protected.
        """
        frames = {}
        unexposed_sources = frozenset(unexposed_sources)
        for source_id, node in list(self.nodes.items()):
            try:
                if self.nodes.get(source_id) is not node:
                    continue
                source = self.manager.get(source_id)
                status = self.manager.status(source_id)
                if (source is None or source is not self._sources[source_id] or
                        source.transport.value not in ("virtual", "voxel_3d") or
                        status is None or not status.online or
                        self._pose(source) != self._expected[source_id]):
                    self.release(source_id)
                    continue
                # Read switching state for each camera, including synchronous callbacks.
                program = self.manager.get_program_source()
                preview = self.manager.get_preview_source()
                if program and program.source_id == source_id:
                    node.assign_role(CameraRole.PROGRAM)
                elif preview and preview.source_id == source_id:
                    node.assign_role(CameraRole.PREVIEW)
                else:
                    node.assign_role(CameraRole.STANDBY)
                frame = node.tick(self.scene, movement_visible=source_id not in unexposed_sources)
                t = frame.transform
                expected = (tuple(source.position),
                            (t.pitch * self.pitch_sign, t.yaw * self.yaw_sign + self.yaw_offset, source.rotation[2]), t.fov)
                if not all(math.isfinite(v) for v in (*expected[0], *expected[1], expected[2])) or not 1 <= t.fov <= 179:
                    raise ValueError("invalid operator output")
                # Recheck before any write: host callbacks may have reclaimed this source.
                if self.nodes.get(source_id) is not node:
                    continue
                if self.manager.get(source_id) is not source or self._pose(source) != self._expected[source_id]:
                    self.release(source_id)
                    continue
                if expected != self._expected[source_id]:
                    ok = self._pose_writer(source_id, rotation=expected[1], fov=t.fov)
                    if self.nodes.get(source_id) is not node:
                        continue
                    if not ok or self.manager.get(source_id) is not source or self._pose(source) != expected:
                        self.release(source_id)
                        continue
                    self._expected[source_id] = expected
                frames[source_id] = frame
            except Exception:
                if self.nodes.get(source_id) is node:
                    self.release(source_id)
                logger.exception("Camera operator released %s after failure", source_id)
        return frames
```

### `modules/camera_cadet_runtime.py`

Blob: `5404473fdff26c5574bf2ebea7c133c747c8e65f` · terminal newline: yes

```python
"""Parallel Camera Cadet runtime: explicit opt-in, authored virtual rehearsal marks only."""
from __future__ import annotations

import asyncio
import logging
import math
import os
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .autonomous_camera_operator import AutonomousCameraOperator
from .camera_engine import SceneGraph, SceneObject, Vec3, ShotSpec, TargetSpec, ShootingStyle, PanStyle
from .route_security import require_role

log = logging.getLogger(__name__)


class CadetAssignment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scene_id: str = Field(min_length=1, max_length=128)
    mark_id: str = Field(min_length=1, max_length=128)
    framing: Literal["close_up", "medium_shot", "full_shot", "wide_shot"] = "medium_shot"
    pan_style: Literal["deliberate", "smooth", "whip", "shaky"] = "smooth"
    visible_zoom: bool = False


class CameraCadetRuntime:
    """Uses the canonical manager, never constructs a second CameraEngine or switcher.

    The first mounted mode is an explicitly assigned stationary virtual rehearsal.
    Real participant tracking, ground/aerial execution, and automatic exposure
    decisions require separate authorization and renderer verification.
    """
    def __init__(self, cameras, stage, rust, *, enabled=None):
        self.cameras = cameras
        self.stage = stage
        self.rust = rust
        self.enabled = (os.getenv("PUBCAST_ENABLE_CAMERA_CADET_REHEARSAL") == "1"
                        if enabled is None else bool(enabled))
        self._origin = object()
        self._task = None
        self._sub = None
        self._assignments = {}
        self.operator = AutonomousCameraOperator(
            cameras, SceneGraph(), pitch_sign=-1, yaw_sign=-1, yaw_offset=180,
            pose_writer=self._write_pose)

    def _write_pose(self, source_id, **pose):
        return self.cameras.update_pose(source_id, _origin=self._origin, **pose)

    def _manual_intent(self, source_id, origin):
        if origin is not self._origin:
            self.release(source_id)

    def start(self):
        if self._task is not None and not self._task.done():
            return
        if not self.enabled:
            return
        if self._sub is None:
            self._sub = self.cameras.subscribe_pose_intent(self._manual_intent)
        self._task = asyncio.create_task(self._run())

    async def stop(self):
        task, self._task = self._task, None
        if task is not None:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        self.operator.close()
        self._assignments.clear()
        self.operator.scene = SceneGraph()
        if self._sub is not None:
            self.cameras.unsubscribe_pose_intent(self._sub)
            self._sub = None

    def release(self, source_id):
        self.operator.release(source_id)
        self._assignments.pop(source_id, None)

    def _mark(self, request):
        manifest = self.stage.scene
        if manifest is None or manifest.scene_id != request.scene_id:
            raise ValueError("Load the assigned rehearsal scene first")
        if manifest.scale_calibration.meters_per_unit != 1.0:
            raise ValueError("Rehearsal requires metre-calibrated scene coordinates")
        marks = [m for m in manifest.blocking_marks if m.mark_id == request.mark_id]
        if len(marks) != 1:
            raise ValueError("An unambiguous authored blocking mark is required")
        mark = marks[0]
        p = tuple(mark.position)
        if len(p) != 3 or not all(math.isfinite(v) and abs(v) <= 10000 for v in p):
            raise ValueError("Invalid blocking mark coordinates")
        return manifest, p

    def assign(self, source_id, request):
        if not self.enabled or self._task is None or self._task.done():
            raise RuntimeError("Camera Cadet rehearsal is disabled")
        if not self.rust.status()["connected"]:
            raise RuntimeError("Native renderer is not connected")
        source = self.cameras.get(source_id)
        if (source is None or source.is_private or source.transport.value != "voxel_3d"
                or source.endpoint != "rust://" + source_id or not source_id.startswith("rust_cam_")):
            raise ValueError("Select a public, canonical native Rust camera")
        if source_id in self._assignments:
            raise ValueError("Release existing assignment before reassigning")
        manifest, p = self._mark(request)
        # The native renderer uses +Z at yaw zero and positive pitch up;
        # the recovered operator uses -Z at yaw zero and positive pitch down.
        target = "mark:" + source_id
        self.operator.scene.register(SceneObject(target, request.mark_id, Vec3(*p), Vec3(.4, .9, .3)))
        self.operator.assign(source_id, [ShotSpec(target, request.scene_id,
            targets=[TargetSpec(target, framing_goal=request.framing, maintain_headroom=False)],
            framing_type=request.framing)], shooting_style=ShootingStyle(
                pan_style=PanStyle(request.pan_style), visible_zoom=request.visible_zoom))
        self._assignments[source_id] = (request, manifest, p)
        return self.status()

    def tick(self):
        if not self.rust.status()["connected"]:
            for source_id in tuple(self._assignments):
                self.release(source_id)
            return
        scene = SceneGraph()
        for source_id, (request, manifest, p) in tuple(self._assignments.items()):
            try:
                current, current_p = self._mark(request)
                source = self.cameras.get(source_id)
                if (current is not manifest or current_p != p or source is None
                        or source.is_private):
                    self.release(source_id)
                    continue
                scene.register(SceneObject("mark:" + source_id, request.mark_id,
                    Vec3(*p), Vec3(.4, .9, .3)))
            except (TypeError, ValueError, AttributeError):
                self.release(source_id)
        self.operator.scene = scene
        # Existing Rust bridge serializes requests. Do not pile up automatic
        # pose writes while earlier camera events await that bridge.
        if getattr(self.rust, "_tasks", None):
            return
        self.operator.tick()  # Unknown recording exposure is treated as visible.
        for source_id in tuple(self._assignments):
            if source_id not in self.operator.nodes:
                self.release(source_id)

    async def _run(self):
        try:
            while True:
                try:
                    if self._assignments:
                        self.tick()
                except Exception:
                    log.exception("Cadet rehearsal suspended")
                    for source_id in tuple(self._assignments):
                        self.release(source_id)
                await asyncio.sleep(.1)
        finally:
            self.operator.close()
            self._assignments.clear()

    def status(self):
        return {"enabled": self.enabled, "running": self._task is not None and not self._task.done(),
                "authority": "canonical_camera_manager", "mode": "stationary_ptz_rehearsal",
                "live_performer_tracking": False, "mobile_execution": False,
                "assignments": {sid: request.model_dump() for sid, (request, _, _) in self._assignments.items()}}


def create_camera_cadet_router(runtime):
    router = APIRouter(prefix="/api/camera-cadet", tags=["Camera Cadet"])
    @router.get("/status")
    async def status(identity=Depends(require_role("owner"))):
        return runtime.status()

    @router.post("/assign/{source_id}")
    async def assign(source_id: str, body: CadetAssignment, identity=Depends(require_role("owner"))):
        try:
            return runtime.assign(source_id, body)
        except (ValueError, KeyError) as exc:
            raise HTTPException(400, str(exc)) from None
        except RuntimeError as exc:
            raise HTTPException(409, str(exc)) from None

    @router.post("/release/{source_id}")
    async def release(source_id: str, identity=Depends(require_role("owner"))):
        runtime.release(source_id)
        return runtime.status()

    return router
```

### `modules/camera_engine.py`

Blob: `07d19dd4cf2e3da742a9e33c61e8a8fa67cbf440` · terminal newline: yes

```python
"""
modules/camera_engine.py  —  PubCast Unified Camera Engine  v2
════════════════════════════════════════════════════════════════════════════════

One engine.  Two internal layers.  One registry.  No seam.

Architecture:
  CameraEngine
    ├── SceneGraph          world truth — cameras query, never rebuild
    ├── ShotResolver        translates intent → concrete transform (the smart part)
    ├── CameraNode          per-camera: role, intent, transform, fallback
    │     └── TargetTracker smooth interpolation only, no intelligence
    ├── TickLoop            30fps asyncio background task (starts on boot)
    └── StudioEventBus      all cross-system communication goes here

Design rules enforced structurally:
  - A return shot is a VIEW EVENT, not a rebuild event.
  - Cameras are queries against a known world, not engines of reconstruction.
  - The tick loop runs; routes serve its last-known state. Nothing computes on request.
  - Fallback is PROACTIVE: ShotResolver flags degradation before the cut.
  - EVO subscribes to the bus. EVO never calls engine methods directly.

Coordinate convention:
  +X right, +Y up, camera at +Z looks toward -Z.
  Forward vector at yaw=0: (sin(0), 0, -cos(0)) = (0, 0, -1).

Rear View Foresight LLC — Feic Mo Chroí — 2026
"""
from __future__ import annotations

import asyncio
import logging
import copy
import math
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Tuple

logger = logging.getLogger("pubcast.camera")


# ══════════════════════════════════════════════════════════════════════════════
# Math  (maps 1:1 to glam in Rust)
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class Vec3:
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0

    def __add__(self, o: "Vec3") -> "Vec3":
        return Vec3(self.x + o.x, self.y + o.y, self.z + o.z)

    def __sub__(self, o: "Vec3") -> "Vec3":
        return Vec3(self.x - o.x, self.y - o.y, self.z - o.z)

    def __mul__(self, s: float) -> "Vec3":
        return Vec3(self.x * s, self.y * s, self.z * s)

    def length(self) -> float:
        return math.sqrt(self.x**2 + self.y**2 + self.z**2)

    def normalized(self) -> "Vec3":
        l = self.length()
        return Vec3(self.x / l, self.y / l, self.z / l) if l > 1e-9 else Vec3(0, 0, -1)

    def dot(self, o: "Vec3") -> float:
        return self.x * o.x + self.y * o.y + self.z * o.z

    def lerp(self, o: "Vec3", t: float) -> "Vec3":
        t = max(0.0, min(1.0, t))
        return Vec3(self.x + (o.x - self.x) * t,
                    self.y + (o.y - self.y) * t,
                    self.z + (o.z - self.z) * t)

    def to_dict(self) -> dict:
        return {"x": round(self.x, 4), "y": round(self.y, 4), "z": round(self.z, 4)}


@dataclass
class Euler:
    pitch: float = 0.0
    yaw:   float = 0.0
    roll:  float = 0.0

    def lerp(self, o: "Euler", t: float) -> "Euler":
        t = max(0.0, min(1.0, t))
        def _la(a: float, b: float) -> float:
            d = ((b - a) + 180) % 360 - 180
            return a + d * t
        return Euler(_la(self.pitch, o.pitch), _la(self.yaw, o.yaw), _la(self.roll, o.roll))

    def to_dict(self) -> dict:
        return {"pitch": round(self.pitch, 3),
                "yaw":   round(self.yaw,   3),
                "roll":  round(self.roll,  3)}


@dataclass
class CameraTransform:
    position: Vec3  = field(default_factory=lambda: Vec3(0, 1.7, 5))
    rotation: Euler = field(default_factory=Euler)
    fov:      float = 60.0

    def lerp_to(self, o: "CameraTransform", t: float) -> "CameraTransform":
        t = max(0.0, min(1.0, t))
        return CameraTransform(
            self.position.lerp(o.position, t),
            self.rotation.lerp(o.rotation, t),
            self.fov + (o.fov - self.fov) * t,
        )

    @property
    def yaw(self) -> float:
        return self.rotation.yaw

    @property
    def pitch(self) -> float:
        return self.rotation.pitch

    def to_dict(self) -> dict:
        return {"position": self.position.to_dict(),
                "rotation": self.rotation.to_dict(),
                "fov":      round(self.fov, 2)}


# ══════════════════════════════════════════════════════════════════════════════
# Scene graph
# ══════════════════════════════════════════════════════════════════════════════

class ObjectClass(str, Enum):
    STATIC          = "static"
    LAZY_UPDATE     = "lazy_update"
    DYNAMIC         = "dynamic"
    DESTRUCTIBLE    = "destructible"
    SAFETY_CRITICAL = "safety_critical"


@dataclass
class SceneObject:
    object_id:    str
    name:         str
    position:     Vec3
    bounds:       Vec3
    object_class: ObjectClass = ObjectClass.STATIC
    is_dirty:     bool = False
    cue_armed:    bool = False
    occupied:     bool = False
    priority:     int  = 5

    def to_dict(self) -> dict:
        return {"object_id": self.object_id, "name": self.name,
                "class": self.object_class.value, "position": self.position.to_dict(),
                "dirty": self.is_dirty, "cue_armed": self.cue_armed,
                "occupied": self.occupied, "priority": self.priority}


@dataclass(frozen=True)
class TrackPose:
    """Immutable authored pose on the authoritative performance clock (seconds)."""
    position: Tuple[float, float, float]
    rotation: Optional[Tuple[float, float, float]] = None


@dataclass(frozen=True)
class PerformanceTimeline:
    """Read-only sample interface; host supplies the real animation evaluator.

    sampler must return TrackPose or None outside the authored interval.
    A path without timing is not a performance timeline.
    """
    revision: str
    sampler: Callable[[float], Optional[TrackPose]]

    def sample(self, seconds: float) -> Optional[TrackPose]:
        if not math.isfinite(seconds):
            return None
        pose = self.sampler(seconds)
        if pose is None or not isinstance(pose, TrackPose):
            return None
        if len(pose.position) != 3 or not all(math.isfinite(v) for v in pose.position):
            return None
        if pose.rotation is not None and (len(pose.rotation) != 3 or
                not all(math.isfinite(v) for v in pose.rotation)):
            return None
        return pose


class SceneGraph:
    """
    The virtual world's source of truth.
    Cameras QUERY this. They do not UPDATE it.
    A return shot to the table is a VIEW EVENT, not a table reconstruction.
    """

    def __init__(self) -> None:
        self._objects: Dict[str, SceneObject] = {}
        self._performance_time: Optional[float] = None
        self._performance_tracks: Dict[str, PerformanceTimeline] = {}

    def set_performance_snapshot(self, seconds: Optional[float],
                                 tracks: Dict[str, PerformanceTimeline]) -> None:
        """Host publishes active take time and tracks together each tick.

        Pass None/empty tracks on pause, seek, free roam, or invalid clock.
        The camera cannot advance the performance clock or change choreography.
        """
        if seconds is not None and not math.isfinite(seconds):
            raise ValueError("performance time must be finite")
        self._performance_time = seconds
        self._performance_tracks = dict(tracks) if seconds is not None else {}

    def planned_pose(self, object_id: str, offset_seconds: float = 0.0) -> Optional[TrackPose]:
        track = self._performance_tracks.get(object_id)
        if track is None or self._performance_time is None:
            return None
        try:
            return track.sample(self._performance_time + offset_seconds)
        except Exception:
            logger.warning("Performance track unavailable for %s", object_id, exc_info=True)
            return None

    def clear_performance_snapshot(self) -> None:
        self.set_performance_snapshot(None, {})

    def register(self, obj: SceneObject) -> None:
        self._objects[obj.object_id] = obj

    def update(self, object_id: str, **kwargs: Any) -> bool:
        obj = self._objects.get(object_id)
        if not obj:
            return False
        for k, v in kwargs.items():
            if hasattr(obj, k):
                setattr(obj, k, v)
        return True

    def get(self, object_id: str) -> Optional[SceneObject]:
        return self._objects.get(object_id)

    def all_objects(self) -> List[SceneObject]:
        return list(self._objects.values())

    def query_frustum(self, transform: CameraTransform,
                      max_distance: float = 20.0) -> List[SceneObject]:
        """
        Objects visible from this transform.
        Convention: yaw=0 → forward = (0, 0, -1).
        """
        visible: List[SceneObject] = []
        half_fov = math.radians(transform.fov * 0.5) * 1.15
        yr       = math.radians(transform.yaw)
        pr       = math.radians(transform.pitch)
        fw       = Vec3(math.sin(yr) * math.cos(pr), -math.sin(pr),
                        -math.cos(yr) * math.cos(pr))

        for obj in self._objects.values():
            to_obj = obj.position - transform.position
            dist   = to_obj.length()
            if dist < 0.01 or dist > max_distance:
                continue
            dot   = fw.dot(to_obj.normalized())
            angle = math.acos(max(-1.0, min(1.0, dot)))
            if angle <= half_fov:
                visible.append(obj)

        visible.sort(key=lambda o: o.priority)
        return visible

    def to_dict(self) -> dict:
        return {oid: obj.to_dict() for oid, obj in self._objects.items()}


# ══════════════════════════════════════════════════════════════════════════════
# Enumerations
# ══════════════════════════════════════════════════════════════════════════════

class CameraRole(str, Enum):
    PROGRAM        = "program"
    PREVIEW        = "preview"
    STANDBY        = "standby"
    ANALYSIS       = "analysis"
    RECORDING_ONLY = "recording_only"


class CameraType(str, Enum):
    VIRTUAL_SCENE = "virtual_scene"
    EXTERNAL_FEED = "external_feed"


class CameraTransport(str, Enum):
    VIRTUAL = "virtual"
    NDI     = "ndi"
    RTMP    = "rtmp"
    SRT     = "srt"
    WEBCAM  = "webcam"
    FILE    = "file"
    RTSP    = "rtsp"
    VOXEL_3D = "voxel_3d"


class OperatorMode(str, Enum):
    MANUAL_HUMAN    = "manual_human"
    AI_OPERATOR     = "ai_operator"
    BOT_OPERATOR    = "bot_operator"
    SCRIPTED        = "scripted"
    LOCKED_OFF      = "locked_off"
    AUTONOMOUS_SAFE = "autonomous_safe"


class MotionConstraint(str, Enum):
    UNRESTRICTED = "unrestricted"
    STATIONARY_PTZ = "stationary_ptz"


class PanStyle(str, Enum):
    DELIBERATE = "deliberate"
    SMOOTH = "smooth"
    WHIP = "whip"
    SHAKY = "shaky"


class AcquisitionMode(str, Enum):
    RAPID = "rapid"
    STYLED = "styled"


@dataclass(frozen=True)
class ShootingStyle:
    """Camera defaults; a shot may override these without altering mount restraint."""
    framing_lock: Optional[str] = None
    pan_style: PanStyle = PanStyle.SMOOTH
    acquisition: AcquisitionMode = AcquisitionMode.RAPID
    visible_zoom: bool = False
    shake_degrees: float = 0.35

    def __post_init__(self):
        if self.framing_lock not in (None, "extreme_close_up", "close_up",
                "medium_close_up", "medium_shot", "full_shot", "wide_shot"):
            raise ValueError("unsupported framing lock")
        if not isinstance(self.visible_zoom, bool):
            raise ValueError("visible_zoom must be boolean")
        if not math.isfinite(self.shake_degrees) or not 0 <= self.shake_degrees <= 2:
            raise ValueError("shake_degrees must be between 0 and 2")
        object.__setattr__(self, "pan_style", PanStyle(self.pan_style))
        object.__setattr__(self, "acquisition", AcquisitionMode(self.acquisition))

    def to_dict(self) -> dict:
        return {"framing_lock": self.framing_lock, "pan_style": self.pan_style.value,
                "acquisition": self.acquisition.value, "visible_zoom": self.visible_zoom,
                "shake_degrees": self.shake_degrees}


class IntentMode(str, Enum):
    FOLLOW_SUBJECT    = "follow_subject"
    HOLD_COMPOSITION  = "hold_composition"
    WATCH_CUE_OBJECT  = "watch_cue_object"
    PREPARE_NEXT_SHOT = "prepare_next_shot"
    HOLD_WIDE         = "hold_wide"
    REACTION_COVERAGE = "reaction_coverage"


class FollowBehavior(str, Enum):
    LOCKED      = "locked"
    SOFT_FOLLOW = "soft_follow"
    ANTICIPATE  = "anticipate"
    DRIFT       = "drift"


class TrackingMode(str, Enum):
    AUTO = "auto"
    REACTIVE = "reactive"
    PREDICTIVE = "predictive"
    CHOREOGRAPHED = "choreographed"


class ShotStatus(str, Enum):
    QUEUED     = "queued"
    PREHEATING = "preheating"
    READY      = "ready"
    LIVE       = "live"
    COMPLETED  = "completed"
    BLOCKED    = "blocked"
    FALLBACK   = "fallback"


_FALLBACK_ORDER = ["none", "preserve_intent", "simplified_continuation",
                   "coverage_preservation", "neutral_hold"]


class FallbackLevel(str, Enum):
    NONE                    = "none"
    PRESERVE_INTENT         = "preserve_intent"
    SIMPLIFIED_CONTINUATION = "simplified_continuation"
    COVERAGE_PRESERVATION   = "coverage_preservation"
    NEUTRAL_HOLD            = "neutral_hold"

    def worse_than(self, other: "FallbackLevel") -> bool:
        return _FALLBACK_ORDER.index(self.value) > _FALLBACK_ORDER.index(other.value)


# ══════════════════════════════════════════════════════════════════════════════
# Shot spec & queue
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class TargetSpec:
    target_id:         str
    framing_goal:      str            = "medium_shot"
    follow_behavior:   FollowBehavior = FollowBehavior.SOFT_FOLLOW
    maintain_headroom: bool           = True
    preserve_eyeline:  bool           = True
    priority:          int            = 1
    dead_zone_degrees: float          = 0.75
    anticipation_seconds: float       = 0.35
    tracking_mode:     TrackingMode   = TrackingMode.AUTO
    track_tolerance_m: float          = 0.10


@dataclass
class ShotSpec:
    shot_id:           str
    scene_id:          str
    priority:          int              = 10
    targets:           List[TargetSpec] = field(default_factory=list)
    framing_type:      str              = "medium_shot"
    fov_override:      Optional[float]  = None
    cue_conditions:    List[str]        = field(default_factory=list)
    fallback_shot_ids: List[str]        = field(default_factory=list)
    status:            ShotStatus       = ShotStatus.QUEUED
    shooting_style:    Optional[ShootingStyle] = None


class ShotQueue:
    def __init__(self) -> None:
        self._shots: List[ShotSpec] = []

    def load(self, shots: List[ShotSpec]) -> None:
        self._shots = sorted(copy.deepcopy(shots), key=lambda s: s.priority)

    def current(self) -> Optional[ShotSpec]:
        for s in self._shots:
            if s.status in (ShotStatus.QUEUED, ShotStatus.PREHEATING,
                            ShotStatus.READY, ShotStatus.LIVE):
                return s
        return None

    def peek_next(self) -> Optional[ShotSpec]:
        found = False
        for s in self._shots:
            if found and s.status == ShotStatus.QUEUED:
                return s
            if s.status in (ShotStatus.LIVE, ShotStatus.PREHEATING, ShotStatus.READY):
                found = True
        return None

    def clear(self) -> None:
        self._shots.clear()

    def __len__(self) -> int:
        return len(self._shots)


# ══════════════════════════════════════════════════════════════════════════════
# Shot evaluation
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class ShotEvaluation:
    composition_score: float = 1.0
    visibility_score:  float = 1.0
    continuity_score:  float = 1.0
    stability_score:   float = 1.0
    overall:           float = 1.0
    quality:           str   = "excellent"
    notes:             List[str] = field(default_factory=list)

    def compute(self) -> None:
        self.overall = (self.composition_score * 0.35 +
                        self.visibility_score  * 0.35 +
                        self.continuity_score  * 0.15 +
                        self.stability_score   * 0.15)
        if   self.overall >= 0.85: self.quality = "excellent"
        elif self.overall >= 0.70: self.quality = "good"
        elif self.overall >= 0.50: self.quality = "acceptable"
        elif self.overall >= 0.30: self.quality = "degraded"
        else:                      self.quality = "unusable"

    def to_dict(self) -> dict:
        return {"composition": round(self.composition_score, 3),
                "visibility":  round(self.visibility_score,  3),
                "continuity":  round(self.continuity_score,  3),
                "stability":   round(self.stability_score,   3),
                "overall":     round(self.overall,           3),
                "quality":     self.quality,
                "notes":       self.notes}


# ══════════════════════════════════════════════════════════════════════════════
# Shot resolver  —  THE intelligence layer
# Cameras are not smart. The resolver is smart.
# ══════════════════════════════════════════════════════════════════════════════

class ShotResolver:
    """
    Given a camera's current intent and the scene graph, produce:
      - A desired CameraTransform to interpolate toward
      - A ShotEvaluation scoring achievability
      - A recommended FallbackLevel if the shot is compromised

    This is the correct place for:
      - Headroom calculation
      - Anticipation leading
      - Pre-shot feasibility detection
      - 180-degree line checking (stub for next sprint)

    Bots and AI operators set intent on the camera.
    The resolver translates that intent into transform every tick.
    The camera applies it. Intelligence and motion are decoupled.
    """

    HEADROOM_OFFSET    = 0.28
    ANTICIPATION_LEAD  = 0.35
    RECOVERY_THRESHOLD = 0.82

    def __init__(self) -> None:
        self._velocity_cache: Dict[str, Vec3] = {}
        self._last_positions: Dict[str, Vec3] = {}

    def reset_tracking(self) -> None:
        self._velocity_cache.clear()
        self._last_positions.clear()

    def resolve(
        self,
        current: CameraTransform,
        target:  Optional[TargetSpec],
        intent:  IntentMode,
        scene:   SceneGraph,
        dt:      float,
        fov_override: Optional[float] = None,
    ) -> Tuple[CameraTransform, ShotEvaluation, FallbackLevel]:
        eval_    = ShotEvaluation()
        fallback = FallbackLevel.NONE

        if intent in (IntentMode.HOLD_COMPOSITION, IntentMode.HOLD_WIDE):
            eval_.compute()
            return current, eval_, fallback
        if target is None:
            eval_.visibility_score = 0.0
            eval_.composition_score = 0.0
            eval_.notes.append("no_target_assigned")
            eval_.compute()
            return current, eval_, FallbackLevel.PRESERVE_INTENT

        obj = scene.get(target.target_id)
        if obj is None:
            eval_.visibility_score = 0.0
            eval_.composition_score = 0.0
            eval_.notes.append("target_not_in_scene")
            eval_.compute()
            return current, eval_, FallbackLevel.PRESERVE_INTENT

        # Target position with headroom
        look_at = Vec3(
            obj.position.x,
            obj.position.y + (self.HEADROOM_OFFSET if target.maintain_headroom else 0.0),
            obj.position.z,
        )

        # Velocity estimate for anticipation
        last = self._last_positions.get(target.target_id)
        vel  = self._velocity_cache.get(target.target_id, Vec3())
        if last is not None and dt > 0:
            raw = (obj.position - last) * (1.0 / dt)
            vel = vel.lerp(raw, 0.25)
        self._velocity_cache[target.target_id] = vel
        self._last_positions[target.target_id] = Vec3(
            obj.position.x, obj.position.y, obj.position.z)

        mode = TrackingMode(target.tracking_mode)
        lead = max(0.0, min(1.0, target.anticipation_seconds))
        planned_now = planned_next = None
        if mode in (TrackingMode.AUTO, TrackingMode.CHOREOGRAPHED):
            planned_now = scene.planned_pose(target.target_id)
            planned_next = scene.planned_pose(target.target_id, lead)
        # Verify the authored track still matches observed world truth. Never aim at
        # stale choreography after an interruption or performer deviation.
        tolerance = max(0.0, min(1.0, target.track_tolerance_m))
        if (planned_now is not None and planned_next is not None and
                (Vec3(*planned_now.position) - obj.position).length() <= tolerance):
            look_at = look_at + (Vec3(*planned_next.position) - Vec3(*planned_now.position))
            eval_.notes.append("tracking:choreographed")
        elif mode == TrackingMode.PREDICTIVE or (mode in (TrackingMode.AUTO, TrackingMode.CHOREOGRAPHED)
                and target.follow_behavior == FollowBehavior.ANTICIPATE):
            # Bound extrapolation to avoid chasing mocap spikes or teleports.
            offset = vel * lead
            if offset.length() > 1.5:
                offset = offset.normalized() * 1.5
            look_at = look_at + offset
            eval_.notes.append("tracking:predictive")
        else:
            eval_.notes.append("tracking:reactive")
        if mode == TrackingMode.CHOREOGRAPHED and "tracking:choreographed" not in eval_.notes:
            eval_.notes.append("authored_track_unavailable_or_diverged")

        # Desired yaw and pitch
        dx   = look_at.x - current.position.x
        dy   = look_at.y - current.position.y
        dz   = look_at.z - current.position.z
        dist = math.sqrt(dx**2 + dy**2 + dz**2)

        horiz = math.hypot(dx, dz)
        # Overhead/underneath: preserve heading when yaw is undefined.
        if dist < 0.01:
            eval_.visibility_score = 0.0
            eval_.composition_score = 0.0
            eval_.notes.append("target_at_camera")
            eval_.compute()
            return current, eval_, FallbackLevel.PRESERVE_INTENT
        desired_yaw = math.degrees(math.atan2(dx, -dz)) if horiz > 1e-6 else current.yaw
        desired_pitch = -math.degrees(math.atan2(dy, horiz))

        # Conservative lens-only framing: preserve the operator's mount position.
        fractions = {"extreme_close_up": 0.28, "close_up": 0.50,
                     "medium_close_up": 0.75, "medium_shot": 1.0,
                     "full_shot": 1.5, "wide_shot": 2.2, "wide": 2.2}
        fraction = fractions.get(target.framing_goal.lower())
        fov = current.fov
        if fraction is not None and dist > 0.01:
            extent = max(abs(obj.bounds.y), abs(obj.bounds.x), 0.05)
            fov = max(12.0, min(100.0, math.degrees(2 * math.atan2(extent * fraction, dist))))
        if fov_override is not None and math.isfinite(fov_override) and 1 <= fov_override <= 179:
            fov = fov_override
        # Small performer movements should not make a camera hunt constantly.
        dead_zone = max(0.0, min(5.0, target.dead_zone_degrees))
        yaw_delta = abs((desired_yaw - current.yaw + 180) % 360 - 180)
        if yaw_delta <= dead_zone:
            desired_yaw = current.yaw
        if abs(desired_pitch - current.pitch) <= dead_zone:
            desired_pitch = current.pitch
        if abs(fov - current.fov) < 0.5:
            fov = current.fov
        desired_tf = CameraTransform(
            position=current.position,
            rotation=Euler(pitch=desired_pitch, yaw=desired_yaw, roll=current.rotation.roll),
            fov=fov,
        )

        # Evaluation
        yaw_err = abs(((desired_yaw - current.yaw) + 180) % 360 - 180)
        pitch_err = abs(desired_pitch - current.pitch)
        angular_err = math.hypot(yaw_err, pitch_err)
        eval_.visibility_score  = (1.0 if dist < 10.0
                                   else max(0.0, 1.0 - (dist - 10.0) / 8.0))
        eval_.composition_score = max(0.0, 1.0 - angular_err / 45.0)
        eval_.continuity_score  = 1.0
        eval_.stability_score   = 0.8 if target.follow_behavior == FollowBehavior.DRIFT else 1.0
        eval_.compute()

        if   eval_.quality == "unusable": fallback = FallbackLevel.COVERAGE_PRESERVATION
        elif eval_.quality == "degraded": fallback = FallbackLevel.PRESERVE_INTENT

        return desired_tf, eval_, fallback

    def can_recover(self, confidence: float) -> bool:
        return confidence >= self.RECOVERY_THRESHOLD


# ══════════════════════════════════════════════════════════════════════════════
# Target tracker  —  smooth interpolation only, no intelligence
# ══════════════════════════════════════════════════════════════════════════════

class TargetTracker:
    _SPEEDS: Dict[str, float] = {
        "locked":      0.25,
        "soft_follow": 0.055,
        "anticipate":  0.07,
        "drift":       0.018,
    }

    def step(self, current: CameraTransform, desired: CameraTransform,
             behavior: FollowBehavior, dt: float = 1.0 / 30.0) -> CameraTransform:
        speed = self._SPEEDS.get(behavior.value, 0.055)
        alpha = 1.0 - (1.0 - speed) ** (max(0.0, min(dt, 0.1)) * 30.0)
        return current.lerp_to(desired, alpha)

    def styled_step(self, current: CameraTransform, desired: CameraTransform,
                    style: ShootingStyle, dt: float, *, rapid: bool = False) -> CameraTransform:
        dt = max(0.0, min(dt, 0.1))
        # Exponential approach plus a speed cap; same time base for both axes and lens.
        # Rapid acquisition is for explicitly unexposed virtual cameras only.
        tau, angular_rate, zoom_rate = {
            PanStyle.DELIBERATE: (1.1, 22.0, 9.0),
            PanStyle.SMOOTH: (0.38, 75.0, 35.0),
            PanStyle.WHIP: (0.08, 500.0, 60.0),
            PanStyle.SHAKY: (0.30, 100.0, 35.0),
        }[style.pan_style]
        if rapid:
            tau, angular_rate, zoom_rate = 0.035, 900.0, 900.0
        alpha = -math.expm1(-dt / tau)
        def delta(a, b):
            return (b-a+180) % 360 - 180
        # Share progress across pan, tilt and lens for choreographed moves.
        # Independent speed limits must not let one axis finish substantially early.
        if not rapid and style.pan_style in (PanStyle.DELIBERATE, PanStyle.SMOOTH):
            for distance, rate in (
                (abs(delta(current.pitch, desired.pitch)), angular_rate),
                (abs(delta(current.yaw, desired.yaw)), angular_rate),
                (abs(delta(current.rotation.roll, desired.rotation.roll)), angular_rate),
                (abs(desired.fov-current.fov), zoom_rate),
            ):
                if distance > 1e-9:
                    alpha = min(alpha, rate*dt/distance)
        def step(a, b, rate, angular=False):
            change = delta(a, b) if angular else b-a
            return a + max(-rate*dt, min(rate*dt, change*alpha))
        return CameraTransform(current.position.lerp(desired.position, alpha),
            Euler(step(current.pitch, desired.pitch, angular_rate, True),
                  step(current.yaw, desired.yaw, angular_rate, True),
                  step(current.rotation.roll, desired.rotation.roll, angular_rate, True)),
            step(current.fov, desired.fov, zoom_rate))


# ══════════════════════════════════════════════════════════════════════════════
# Camera frame  —  one tick of output
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class CameraFrame:
    camera_id:       str
    role:            CameraRole
    transform:       CameraTransform
    visible_objects: List[str]
    cue_flags:       List[str]
    evaluation:      ShotEvaluation
    fallback_level:  FallbackLevel
    intent_mode:     IntentMode
    operator_mode:   OperatorMode
    parallax:        dict
    timestamp:       float = field(default_factory=time.time)
    shooting_style:  Optional[ShootingStyle] = None
    movement_visible: bool = True

    def to_dict(self) -> dict:
        return {
            "shooting_style": self.shooting_style.to_dict() if self.shooting_style else None,
            "movement_visible": self.movement_visible,
            "camera_id":       self.camera_id,
            "role":            self.role.value,
            "transform":       self.transform.to_dict(),
            "visible_objects": self.visible_objects,
            "cue_flags":       self.cue_flags,
            "evaluation":      self.evaluation.to_dict(),
            "fallback_level":  self.fallback_level.value,
            "intent_mode":     self.intent_mode.value,
            "operator_mode":   self.operator_mode.value,
            "parallax":        self.parallax,
            "timestamp":       round(self.timestamp, 3),
        }


# ══════════════════════════════════════════════════════════════════════════════
# Camera node
# ══════════════════════════════════════════════════════════════════════════════

class CameraNode:
    """
    One camera in the PubCast studio.

    State lives here. Intelligence lives in ShotResolver.
    The camera applies the resolver's output through the tracker.
    """

    COVERAGE_FOV = 68.0

    def __init__(
        self,
        camera_id:     str,
        name:          str,
        camera_type:   CameraType    = CameraType.VIRTUAL_SCENE,
        role:          CameraRole    = CameraRole.STANDBY,
        operator_mode: OperatorMode  = OperatorMode.AUTONOMOUS_SAFE,
        intent_mode:   IntentMode    = IntentMode.HOLD_WIDE,
        transform:     Optional[CameraTransform] = None,
        transport:     CameraTransport = CameraTransport.VIRTUAL,
        endpoint:      str           = "",
        *, motion_constraint: MotionConstraint = MotionConstraint.UNRESTRICTED,
        shooting_style: Optional[ShootingStyle] = None,
    ) -> None:
        self.camera_id     = camera_id
        self.name          = name
        self.camera_type   = camera_type
        self.role          = role
        self.operator_mode = operator_mode
        self.intent_mode   = intent_mode
        self.transport     = transport
        self.endpoint      = endpoint

        self.transform:    CameraTransform = transform or CameraTransform()
        self.set_motion_constraint(motion_constraint)
        self.shooting_style = shooting_style
        self._shake_phase = 0.0
        self._coverage_tf: CameraTransform = CameraTransform(
            Vec3(0, 2.2, 5.5), Euler(pitch=-5), self.COVERAGE_FOV)

        self.shot_queue:  ShotQueue       = ShotQueue()
        self.targets:     List[TargetSpec] = []
        self.fallback:    FallbackLevel    = FallbackLevel.NONE

        self._resolver:  ShotResolver   = ShotResolver()
        self._tracker:   TargetTracker  = TargetTracker()
        self._last_tick: float          = time.monotonic()
        self._eval:      ShotEvaluation = ShotEvaluation()
        self._visible:   List[str]      = []
        self._cue_flags: List[str]      = []
        self._online:    bool           = True

    def assign_role(self, role: CameraRole) -> None:
        self.role = role

    def set_motion_constraint(self, constraint: MotionConstraint) -> None:
        """Explicitly set/re-anchor a mount restraint at the current pose.

        Only a director/host command should call this, never a shot or fallback.
        """
        self.motion_constraint = MotionConstraint(constraint)
        p = self.transform.position
        self._mount_position = (p.x, p.y, p.z)
        self._mount_roll = self.transform.rotation.roll

    def _constrain_transform(self, transform: CameraTransform) -> CameraTransform:
        if self.motion_constraint != MotionConstraint.STATIONARY_PTZ:
            return transform
        return CameraTransform(Vec3(*self._mount_position),
            Euler(transform.pitch, transform.yaw, self._mount_roll), transform.fov)

    def set_shooting_style(self, style: ShootingStyle) -> None:
        self.shooting_style = style
        self._shake_phase = 0.0

    def set_operator_mode(self, mode: OperatorMode) -> None:
        self.operator_mode = mode
        self._resolver.reset_tracking()
        self._last_tick = time.monotonic()
        self.fallback = FallbackLevel.NONE

    def can_operate(self) -> bool:
        return (self.camera_type == CameraType.VIRTUAL_SCENE and
                self.operator_mode not in (OperatorMode.MANUAL_HUMAN, OperatorMode.LOCKED_OFF))

    def set_target(self, object_id: Optional[str],
                   behavior: FollowBehavior = FollowBehavior.SOFT_FOLLOW,
                   framing: str = "medium_shot") -> None:
        self._resolver.reset_tracking()
        if object_id is None:
            self.targets = []
            self.intent_mode = IntentMode.HOLD_COMPOSITION
            return
        self.targets    = [TargetSpec(object_id, framing, behavior)]
        self.intent_mode = IntentMode.FOLLOW_SUBJECT

    def load_shot_queue(self, shots: List[ShotSpec]) -> None:
        self.shot_queue.load(shots)
        self._resolver.reset_tracking()
        self.targets = []
        self.intent_mode = IntentMode.HOLD_COMPOSITION
        self.fallback = FallbackLevel.NONE

    def prepare_next_shot(self) -> None:
        shot = self.shot_queue.current()
        if shot and shot.status == ShotStatus.QUEUED:
            shot.status = ShotStatus.PREHEATING
            self._resolver.reset_tracking()
            self.targets = copy.deepcopy(shot.targets)
            self.intent_mode = (IntentMode.PREPARE_NEXT_SHOT if self.targets
                                else IntentMode.HOLD_COMPOSITION)
            if self.targets and shot.framing_type != "medium_shot":
                self.targets[0].framing_goal = shot.framing_type

    def mark_shot_ready(self) -> None:
        shot = self.shot_queue.current()
        if shot and shot.status == ShotStatus.PREHEATING:
            shot.status = ShotStatus.READY

    def go_live(self) -> None:
        shot = self.shot_queue.current()
        if shot and shot.status == ShotStatus.READY:
            shot.status = ShotStatus.LIVE

    def complete_shot(self) -> None:
        shot = self.shot_queue.current()
        if shot and shot.status == ShotStatus.LIVE:
            shot.status = ShotStatus.COMPLETED
            self.targets = []
            self.intent_mode = IntentMode.HOLD_COMPOSITION
            self._resolver.reset_tracking()

    # ── Tick — called by TickLoop at 30fps ────────────────────────────────────

    def tick(self, scene: SceneGraph, *, movement_visible: bool = True) -> CameraFrame:
        now = time.monotonic()
        dt  = max(0.0, min(now - self._last_tick, 0.1))
        self._last_tick = now

        # Program/recording-only are always protected. Unknown recording exposure is visible.
        movement_visible = movement_visible or self.role in (CameraRole.PROGRAM, CameraRole.RECORDING_ONLY)
        style = self.shooting_style
        output_transform = self.transform
        if self.can_operate():
            self.transform = self._constrain_transform(self.transform)
            self.prepare_next_shot()
            primary = self.targets[0] if self.targets else None
            shot = self.shot_queue.current()
            style = shot.shooting_style if shot and shot.shooting_style is not None else self.shooting_style
            if primary and style and style.framing_lock:
                primary = copy.copy(primary)
                primary.framing_goal = style.framing_lock
            desired, self._eval, recommended = self._resolver.resolve(
                self.transform, primary, self.intent_mode, scene, dt,
                shot.fov_override if shot and not (style and style.framing_lock) else None)
            self._update_fallback(recommended)
            behavior = primary.follow_behavior if primary else FollowBehavior.SOFT_FOLLOW
            # Missing targets never cause an unplanned dolly move. Keep original intent.
            if self.fallback != FallbackLevel.NONE:
                desired = copy.deepcopy(desired)
                desired.fov = max(desired.fov, self.COVERAGE_FOV)
            desired = self._constrain_transform(desired)
            requested_fov = desired.fov
            rapid = bool(style and not movement_visible and style.acquisition == AcquisitionMode.RAPID
                         and (shot is None or shot.status in (ShotStatus.QUEUED, ShotStatus.PREHEATING)))
            if style and movement_visible and not style.visible_zoom:
                desired = copy.deepcopy(desired)
                if abs(requested_fov - self.transform.fov) > 2.0:
                    self._eval.notes.append("visible_zoom_disabled_reframe_off_air")
                desired.fov = self.transform.fov
            if style:
                self.transform = self._constrain_transform(
                    self._tracker.styled_step(self.transform, desired, style, dt, rapid=rapid))
            else:
                self.transform = self._constrain_transform(
                    self._tracker.step(self.transform, desired, behavior, dt))
            yaw_error = abs((desired.yaw - self.transform.yaw + 180) % 360 - 180)
            if (self.fallback == FallbackLevel.NONE and self._eval.overall >= 0.85
                    and yaw_error <= 2.0 and abs(desired.pitch - self.transform.pitch) <= 2.0
                    and abs(requested_fov - self.transform.fov) <= 2.0):
                self.mark_shot_ready()
            elif shot and shot.status == ShotStatus.READY:
                shot.status = ShotStatus.PREHEATING
            output_transform = self.transform
            if style and style.pan_style == PanStyle.SHAKY and not rapid:
                # Bounded deterministic handheld motion, never fed back into the tracker.
                self._shake_phase = (self._shake_phase + dt) % 1000.0
                t = self._shake_phase
                a = style.shake_degrees
                output_transform = self._constrain_transform(CameraTransform(
                    copy.deepcopy(self.transform.position),
                    Euler(self.transform.pitch + a * math.sin(t * 11.0),
                          self.transform.yaw + a * math.sin(t * 7.0 + 0.7),
                          self.transform.rotation.roll), self.transform.fov))

        self._visible   = [o.object_id for o in scene.query_frustum(output_transform)]
        self._cue_flags = [oid for oid in self._visible
                           if (scene.get(oid) and scene.get(oid).cue_armed)]

        return CameraFrame(
            camera_id      = self.camera_id,
            role           = self.role,
            transform      = CameraTransform(
                Vec3(output_transform.position.x,
                     output_transform.position.y,
                     output_transform.position.z),
                Euler(output_transform.pitch, output_transform.yaw, output_transform.rotation.roll),
                output_transform.fov,
            ),
            visible_objects = list(self._visible),
            cue_flags       = list(self._cue_flags),
            evaluation      = self._eval,
            fallback_level  = self.fallback,
            intent_mode     = self.intent_mode,
            operator_mode   = self.operator_mode,
            parallax        = self._parallax(output_transform),
            shooting_style  = style,
            movement_visible = movement_visible,
        )

    def _update_fallback(self, recommended: FallbackLevel) -> None:
        if recommended == FallbackLevel.NONE:
            if (self.fallback != FallbackLevel.NONE and
                    self._resolver.can_recover(self._eval.overall)):
                self.fallback    = FallbackLevel.NONE
        elif recommended != FallbackLevel.NONE:
            self.fallback = recommended

    def _parallax(self, transform: Optional[CameraTransform] = None) -> dict:
        t = transform or self.transform
        return {
            "ox":    round(-t.yaw   / 45.0 * 0.2, 4),
            "oy":    round( t.pitch / 30.0 * 0.1, 4),
            "scale": round(60.0 / max(t.fov, 20.0), 4),
            "yaw":   round(t.yaw,   2),
            "pitch": round(t.pitch, 2),
            "fov":   round(t.fov,   2),
        }

    @property
    def location(self) -> str:
        if self.camera_type == CameraType.VIRTUAL_SCENE:
            return "studio"
        proto = self.endpoint.split("://")[0].lower() if "://" in self.endpoint else ""
        return "studio" if proto in ("ndi", "virtual") else "remote"

    @property
    def source_id(self) -> str:
        """Legacy alias used by older recording/camera callers."""
        return self.camera_id

    def is_online(self) -> bool:
        return self._online

    def to_dict(self) -> dict:
        shot = self.shot_queue.current()
        return {
            "camera_id":    self.camera_id,
            "name":         self.name,
            "type":         self.camera_type.value,
            "role":         self.role.value,
            "operator":     self.operator_mode.value,
            "intent":       self.intent_mode.value,
            "motion_constraint": self.motion_constraint.value,
            "shooting_style": self.shooting_style.to_dict() if self.shooting_style else None,
            "fallback":     self.fallback.value,
            "online":       self._online,
            "current_shot": shot.shot_id if shot else None,
            "shot_count":   len(self.shot_queue),
            "targets":      [t.target_id for t in self.targets],
            "evaluation":   self._eval.to_dict(),
            "transform":    self.transform.to_dict(),
            "parallax":     self._parallax(),
            "transport":    self.transport.value,
            "endpoint":     self.endpoint,
        }


# ══════════════════════════════════════════════════════════════════════════════
# Studio event bus
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class StudioEvent:
    event_type:  str
    timestamp:   float = field(default_factory=time.time)
    scene_id:    Optional[str] = None
    take_number: Optional[int] = None
    camera_id:   Optional[str] = None
    payload:     Dict[str, Any] = field(default_factory=dict)


class StudioEventBus:
    """
    Async pub/sub. All inter-system communication goes here.
    No module calls another module's methods directly at runtime.
    """

    def __init__(self) -> None:
        self._subs: Dict[str, List[Callable]] = {}

    def subscribe(self, event_type: str, handler: Callable) -> None:
        self._subs.setdefault(event_type, []).append(handler)

    def subscribe_all(self, handler: Callable) -> None:
        self.subscribe("*", handler)

    async def publish(self, event: StudioEvent) -> None:
        handlers = self._subs.get(event.event_type, []) + self._subs.get("*", [])
        for h in handlers:
            try:
                r = h(event)
                if asyncio.iscoroutine(r):
                    await r
            except Exception as exc:
                logger.error("Bus handler error (%s): %s", event.event_type, exc)


# ══════════════════════════════════════════════════════════════════════════════
# Tick loop  —  30fps heartbeat.  Starts on boot.  Routes read its output.
# ══════════════════════════════════════════════════════════════════════════════

class TickLoop:
    """
    asyncio background task at 30fps.
    Calls tick() on every camera. Writes to shared frame buffer.
    Routes and WebSocket handlers read from that buffer.
    Nothing computes on request. This is the correct architecture.
    """

    TARGET_FPS = 30.0

    def __init__(self, cameras: Dict[str, CameraNode],
                 scene: SceneGraph, bus: StudioEventBus) -> None:
        self._cameras     = cameras
        self._scene       = scene
        self._bus         = bus
        self._running     = False
        self._task:       Optional[asyncio.Task] = None
        self._frame_count = 0
        self._last_frames: Dict[str, CameraFrame] = {}
        self._publish_task: Optional[asyncio.Task] = None

    async def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._task    = asyncio.create_task(self._run(), name="camera_tick_loop")
        logger.info("TickLoop started at %dfps", self.TARGET_FPS)

    async def stop(self) -> None:
        self._running = False
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        if self._publish_task is not None:
            self._publish_task.cancel()
            try:
                await self._publish_task
            except asyncio.CancelledError:
                pass
            self._publish_task = None
        self._task = None
        logger.info("TickLoop stopped after %d frames", self._frame_count)

    async def _run(self) -> None:
        interval = 1.0 / self.TARGET_FPS
        while self._running:
            t0 = time.perf_counter()
            self._tick()
            elapsed = time.perf_counter() - t0
            await asyncio.sleep(max(0.0, interval - elapsed))

    def _tick(self) -> None:
        self._frame_count += 1
        frames: Dict[str, CameraFrame] = {}
        for cam_id, cam in list(self._cameras.items()):
            if not cam.is_online():
                continue
            try:
                frames[cam_id] = cam.tick(self._scene)
            except Exception as exc:
                logger.error("TickLoop camera %s: %s", cam_id, exc)
        self._last_frames = frames

        # Publish bus event every 10 frames (3fps for downstream consumers)
        if (self._frame_count % 10 == 0 and
                (self._publish_task is None or self._publish_task.done())):
            pgm_id = next(
                (cid for cid, c in self._cameras.items()
                 if c.role == CameraRole.PROGRAM), None)
            self._publish_task = asyncio.create_task(self._bus.publish(StudioEvent(
                event_type = "tick:cameras",
                payload    = {
                    "frame":   self._frame_count,
                    "program": pgm_id,
                    "cameras": {cid: f.parallax for cid, f in frames.items()},
                },
            )))

    def last_frame(self, camera_id: str) -> Optional[CameraFrame]:
        return self._last_frames.get(camera_id)

    def all_frames(self) -> Dict[str, CameraFrame]:
        return dict(self._last_frames)

    def program_frame(self) -> Optional[CameraFrame]:
        pgm = next((c for c in self._cameras.values()
                    if c.role == CameraRole.PROGRAM), None)
        return self._last_frames.get(pgm.camera_id) if pgm else None

    def parallax_state(self) -> dict:
        return {cid: f.parallax for cid, f in self._last_frames.items()}

    @property
    def frame_count(self) -> int:
        return self._frame_count

    @property
    def running(self) -> bool:
        return self._running


# ══════════════════════════════════════════════════════════════════════════════
# Camera Engine  —  the single public interface
# ══════════════════════════════════════════════════════════════════════════════

class CameraEngine:
    """
    The unified camera system. One engine. One registry. One tick loop.
    Call await engine.start() after registering all cameras.
    Call await engine.stop() on shutdown.
    """

    def __init__(self, scene: Optional[SceneGraph] = None) -> None:
        self.scene        = scene or SceneGraph()
        self.bus          = StudioEventBus()
        self._cameras:    Dict[str, CameraNode] = {}
        self._program_id: Optional[str]         = None
        self._preview_id: Optional[str]         = None
        self.tick_loop    = TickLoop(self._cameras, self.scene, self.bus)

    async def start(self) -> None:
        await self.tick_loop.start()

    async def stop(self) -> None:
        await self.tick_loop.stop()

    def register(self, camera: CameraNode) -> None:
        if camera.camera_id in self._cameras:
            self.deregister(camera.camera_id)
        self._cameras[camera.camera_id] = camera

    def deregister(self, camera_id: str) -> None:
        self._cameras.pop(camera_id, None)
        self.tick_loop._last_frames.pop(camera_id, None)
        if self._program_id == camera_id:
            self._program_id = None
        if self._preview_id == camera_id:
            self._preview_id = None

    def get(self, camera_id: str) -> Optional[CameraNode]:
        return self._cameras.get(camera_id)

    def all_cameras(self) -> List[CameraNode]:
        return list(self._cameras.values())

    def set_program(self, camera_id: str) -> bool:
        if camera_id not in self._cameras:
            return False
        if self._program_id and self._program_id in self._cameras:
            self._cameras[self._program_id].assign_role(CameraRole.STANDBY)
        self._cameras[camera_id].assign_role(CameraRole.PROGRAM)
        self._program_id = camera_id
        if self._preview_id == camera_id:
            self._preview_id = None
        return True

    def set_preview(self, camera_id: str) -> bool:
        if camera_id not in self._cameras or camera_id == self._program_id:
            return False
        if (self._preview_id and self._preview_id in self._cameras
                and self._preview_id != camera_id):
            cam = self._cameras[self._preview_id]
            if cam.role == CameraRole.PREVIEW:
                cam.assign_role(CameraRole.STANDBY)
        self._cameras[camera_id].assign_role(CameraRole.PREVIEW)
        self._preview_id = camera_id
        return True

    def take(self) -> bool:
        if (not self._preview_id or self._preview_id not in self._cameras
                or not self._cameras[self._preview_id].is_online()
                or self._preview_id == self._program_id):
            return False
        if self._program_id and self._program_id in self._cameras:
            self._cameras[self._program_id].assign_role(CameraRole.STANDBY)
            self._cameras[self._program_id].complete_shot()
        self._cameras[self._preview_id].assign_role(CameraRole.PROGRAM)
        self._cameras[self._preview_id].go_live()
        self._program_id = self._preview_id
        self._preview_id = None
        return True

    def program_camera(self) -> Optional[CameraNode]:
        return self._cameras.get(self._program_id) if self._program_id else None

    def preview_camera(self) -> Optional[CameraNode]:
        return self._cameras.get(self._preview_id) if self._preview_id else None

    def assign_scene(self, scene_id: str, take_number: int,
                     assignments: Dict[str, List[ShotSpec]]) -> List[str]:
        assigned: List[str] = []
        for cam_id, shots in assignments.items():
            cam = self._cameras.get(cam_id)
            if cam:
                cam.load_shot_queue(shots)
                assigned.append(cam_id)
        return assigned

    def update_scene_object(self, object_id: str, **kwargs: Any) -> bool:
        return self.scene.update(object_id, **kwargs)

    def status_dict(self) -> dict:
        pgm = self.program_camera()
        pvw = self.preview_camera()
        return {
            "program":      pgm.camera_id if pgm else None,
            "preview":      pvw.camera_id if pvw else None,
            "tick_count":   self.tick_loop.frame_count,
            "tick_running": self.tick_loop.running,
            "cameras":      {cid: cam.to_dict() for cid, cam in self._cameras.items()},
        }

    # ── Legacy shims ───────────────────────────────────────────────────────────
    def list_sources(self) -> List[dict]:
        return [c.to_dict() for c in self._cameras.values()]

    def list_status(self) -> List[dict]:
        return [{"camera_id": c.camera_id, "online": c.is_online(),
                 "role": c.role.value, "evaluation": c._eval.to_dict()}
                for c in self._cameras.values()]

    def get_program_source(self) -> Optional[dict]:
        c = self.program_camera(); return c.to_dict() if c else None

    def get_preview_source(self) -> Optional[dict]:
        c = self.preview_camera(); return c.to_dict() if c else None

    def set_program_source(self, camera_id: str) -> bool:
        return self.set_program(camera_id)

    def set_preview_source(self, camera_id: str) -> bool:
        return self.set_preview(camera_id)

    def register_source(self, **kwargs: Any) -> None:
        cam_id = kwargs.get("camera_id") or kwargs.get("source_id", "unknown")
        pos    = kwargs.get("position", [0.0, 1.7, 5.0])
        self.register(CameraNode(
            camera_id   = cam_id,
            name        = kwargs.get("name", cam_id),
            camera_type = (CameraType.VIRTUAL_SCENE
                           if kwargs.get("transport", "virtual") in ("virtual", "voxel_3d")
                           else CameraType.EXTERNAL_FEED),
            transport   = CameraTransport(kwargs.get("transport", "virtual")),
            endpoint    = kwargs.get("endpoint", ""),
            transform   = CameraTransform(
                Vec3(pos[0], pos[1], pos[2]), fov=kwargs.get("fov", 60.0)),
        ))


# ══════════════════════════════════════════════════════════════════════════════
# Default scene
# ══════════════════════════════════════════════════════════════════════════════

def _build_default_scene() -> SceneGraph:
    scene = SceneGraph()
    scene.register(SceneObject("studio_floor",   "Studio Floor",
                               Vec3(0,0,0),      Vec3(8,.1,8),   ObjectClass.STATIC))
    scene.register(SceneObject("broadcast_desk", "Broadcast Desk",
                               Vec3(0,.8,-1),    Vec3(2,.5,.6),  ObjectClass.LAZY_UPDATE, priority=4))
    scene.register(SceneObject("back_wall",      "Back Wall",
                               Vec3(0,2,-4),     Vec3(6,2.5,.2), ObjectClass.STATIC, priority=9))
    scene.register(SceneObject("slot_pete",      "Pete",
                               Vec3(-1.8,1.5,.5),Vec3(.4,.9,.3), ObjectClass.DYNAMIC, priority=1))
    scene.register(SceneObject("slot_host",      "Host",
                               Vec3(0,1.5,.2),   Vec3(.4,.9,.3), ObjectClass.DYNAMIC, priority=1))
    scene.register(SceneObject("slot_purfluous", "Sir Purfluous",
                               Vec3(1.8,1.5,.5), Vec3(.5,.95,.3),ObjectClass.DYNAMIC, priority=1))
    return scene


# ══════════════════════════════════════════════════════════════════════════════
# Factory
# ══════════════════════════════════════════════════════════════════════════════

def create_camera_engine() -> CameraEngine:
    """
    Build the default PubCast camera engine.
    Remember: await engine.start() after this.
    """
    engine = CameraEngine(scene=_build_default_scene())

    engine.register(CameraNode("wide_shot",    "Wide Shot",
        CameraType.VIRTUAL_SCENE, CameraRole.PROGRAM, OperatorMode.AI_OPERATOR,
        IntentMode.HOLD_WIDE,
        CameraTransform(Vec3(0,2,6),    Euler(-8,0),   72), CameraTransport.VIRTUAL, "virtual://wide_shot"))
    engine.register(CameraNode("medium_shot",  "Medium Shot",
        CameraType.VIRTUAL_SCENE, CameraRole.PREVIEW, OperatorMode.AI_OPERATOR,
        IntentMode.FOLLOW_SUBJECT,
        CameraTransform(Vec3(1.8,1.6,3.2), Euler(-3,-18), 50), CameraTransport.VIRTUAL, "virtual://medium_shot"))
    engine.register(CameraNode("close_up",     "Close Up",
        CameraType.VIRTUAL_SCENE, CameraRole.STANDBY, OperatorMode.AI_OPERATOR,
        IntentMode.FOLLOW_SUBJECT,
        CameraTransform(Vec3(.8,1.5,1.8), Euler(-2,-8),  34), CameraTransport.VIRTUAL, "virtual://close_up"))
    engine.register(CameraNode("overhead",     "Overhead",
        CameraType.VIRTUAL_SCENE, CameraRole.STANDBY, OperatorMode.AI_OPERATOR,
        IntentMode.HOLD_COMPOSITION,
        CameraTransform(Vec3(0,5.5,1),  Euler(75,0),   85), CameraTransport.VIRTUAL, "virtual://overhead"))
    engine.register(CameraNode("reaction_shot","Reaction Shot",
        CameraType.VIRTUAL_SCENE, CameraRole.STANDBY, OperatorMode.AI_OPERATOR,
        IntentMode.REACTION_COVERAGE,
        CameraTransform(Vec3(-2.2,1.6,3), Euler(-3,20), 50), CameraTransport.VIRTUAL, "virtual://reaction_shot"))
    engine.register(CameraNode("cam1_ndi",  "Camera 1 NDI",
        CameraType.EXTERNAL_FEED, CameraRole.STANDBY, OperatorMode.MANUAL_HUMAN,
        transport=CameraTransport.NDI, endpoint="ndi://camera-1"))
    engine.register(CameraNode("cam2_rtmp", "Camera 2 RTMP",
        CameraType.EXTERNAL_FEED, CameraRole.STANDBY, OperatorMode.MANUAL_HUMAN,
        transport=CameraTransport.RTMP, endpoint="rtmp://streaming-server/cam2"))

    engine.set_program("wide_shot")
    engine.set_preview("medium_shot")

    engine.get("medium_shot").set_target("slot_pete",       FollowBehavior.SOFT_FOLLOW)
    engine.get("close_up").set_target(   "slot_pete",       FollowBehavior.SOFT_FOLLOW)
    engine.get("reaction_shot").set_target("slot_purfluous", FollowBehavior.SOFT_FOLLOW)
    engine.get("reaction_shot").intent_mode = IntentMode.REACTION_COVERAGE
    # Wide safety camera remains locked on its configured composition.

    return engine


# Legacy aliases
StudioCameraEngine     = CameraEngine
create_studio_cameras  = create_camera_engine
create_default_cameras = create_camera_engine
```

### `modules/cameras.py`

Blob: `36c7d04bad0cc5ef3ff33943f48348dc4be25777` · terminal newline: yes

```python
# PubCast AI — cameras.py
# Copyright © 2024–2026 Josie Curtsey Cobbley (Joshua Cobbley)
# Rearview Foresight LLC — All Rights Reserved
# Feic Mo Chroí — See My Heart
"""
Camera Management System for PubCast AI

Professional camera source management supporting NDI, RTMP, SRT, virtual cameras,
and future integration with Rust rendering core for 3D voxel cameras.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Union


class CameraTransport(str, Enum):
    """Delivery mechanism for a camera feed."""
    NDI = "ndi"
    RTMP = "rtmp"
    SRT = "srt"
    RTSP = "rtsp"      # IP cameras
    WEBCAM = "webcam"  # a camera attached to the host (/dev/videoN, avfoundation:N, or a DirectShow name)
    FILE = "file"
    VIRTUAL = "virtual"
    VOXEL_3D = "voxel_3d"  # For future Rust renderer integration


@dataclass
class CameraSource:
    """Describes a physical or virtual camera feed that can be recorded."""
    
    source_id: str
    name: str
    location: str
    description: str
    transport: CameraTransport
    endpoint: str
    audio_channels: int = 2
    video_enabled: bool = True
    audio_enabled: bool = True
    tags: List[str] = field(default_factory=list)
    is_private: bool = False
    
    # 3D positioning for voxel cameras (future Rust integration)
    position: List[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    rotation: List[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    fov: float = 60.0
    focus: float = 5.0          # metres to the sharp plane; set with update_pose (rotation is [tilt, pan, roll] in degrees, position in metres, y up)


@dataclass(frozen=True)
class CameraSwitchEvent:
    destination: str
    source_id: str
    previous_source_id: Optional[str]
    timestamp: float = field(default_factory=time.time)
    # How Program changed: None for a plain cut, else {"type": "dissolve", "duration_ms": n}.
    # Carried on the event itself so show data, the stage pages and reconstruction all see the
    # same transition the switcher performed (it used to live only inside the switcher).
    transition: Optional[Dict[str, Any]] = None


@dataclass(frozen=True)
class CameraPoseEvent:
    source_id: str
    position: List[float]
    rotation: List[float]
    fov: float
    timestamp: float = field(default_factory=time.time)
    focus: float = 5.0


CameraEvent = Union[CameraSwitchEvent, CameraPoseEvent]


@dataclass
class CameraStatus:
    """Represents the health of a camera feed."""
    
    source_id: str
    online: bool
    last_check: float = field(default_factory=time.time)
    latency_ms: Optional[float] = None
    frame_rate: Optional[float] = None
    notes: Optional[str] = None


def _transition(value: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """A copy of a dissolve description, or None for a cut. Anything else is refused before Program moves."""
    if value is None or value.get("type", "cut") == "cut":
        return None
    if value.get("type") != "dissolve":
        raise ValueError("unsupported transition")
    duration = value.get("duration_ms")
    if isinstance(duration, bool) or not isinstance(duration, int) or not 0 <= duration <= 4000:
        raise ValueError("transition duration must be 0 to 4000 ms")
    return {"type": "dissolve", "duration_ms": duration} if duration else None


class CameraManager:
    """
    Keeps track of all camera feeds and their latest health information.
    Designed for integration with Rust rendering core for high-performance 3D cameras.
    """

    def __init__(self) -> None:
        self._sources: Dict[str, CameraSource] = {}
        self._status: Dict[str, CameraStatus] = {}
        
        # Program/Preview switching (professional broadcast workflow)
        self._program_source: Optional[str] = None
        self._preview_source: Optional[str] = None
        self._listeners: Dict[int, Callable[[CameraEvent], None]] = {}
        self._next_listener_id = 1
        self._pose_intent_listeners: Dict[int, Callable[[str, Any], None]] = {}

    # Registration and lookup
    def register(self, source: CameraSource) -> None:
        """Register a camera source."""
        self._sources[source.source_id] = source
        if source.source_id not in self._status:
            self._status[source.source_id] = CameraStatus(
                source_id=source.source_id,
                online=True,
                notes="Registered",
            )

    def remove(self, source_id: str) -> None:
        """Remove a camera source.

        A removed camera can no longer be Program or Preview. Leaving its id
        behind made ``take()`` swap in a source that no longer exists and emit
        switch events for it.
        """
        self._sources.pop(source_id, None)
        self._status.pop(source_id, None)
        if self._program_source == source_id:
            self._program_source = None
        if self._preview_source == source_id:
            self._preview_source = None

    def list_sources(self) -> List[CameraSource]:
        """Get all registered camera sources."""
        return list(self._sources.values())

    def get(self, source_id: str) -> Optional[CameraSource]:
        """Get specific camera source by ID."""
        return self._sources.get(source_id)

    # Canonical camera events / Program-Preview switching
    def subscribe(self, callback: Callable[[CameraEvent], None]) -> int:
        token = self._next_listener_id
        self._next_listener_id += 1
        self._listeners[token] = callback
        return token

    def unsubscribe(self, token: int) -> bool:
        return self._listeners.pop(token, None) is not None

    def _emit(self, event: CameraEvent) -> None:
        for callback in list(self._listeners.values()):
            try:
                callback(event)
            except Exception:
                # Camera state is authoritative; diagnostics may not roll it back.
                pass

    def set_program_source(self, source_id: str, *, transition: Optional[Dict[str, Any]] = None) -> bool:
        """Set Program. Invalid/idempotent changes do not emit an event.

        ``transition`` describes how Program changed ({"type": "dissolve", "duration_ms": 600});
        None, or type "cut", is a plain cut. It travels on the switch event.
        """
        how = _transition(transition)        # checked before anything moves
        if source_id not in self._sources:
            return False
        previous = self._program_source
        if previous == source_id:
            return True
        self._program_source = source_id
        self._emit(CameraSwitchEvent("program", source_id, previous, transition=how))
        return True

    def set_preview_source(self, source_id: str) -> bool:
        """Set Preview. Invalid/idempotent changes do not emit an event."""
        if source_id not in self._sources:
            return False
        previous = self._preview_source
        if previous == source_id:
            return True
        self._preview_source = source_id
        self._emit(CameraSwitchEvent("preview", source_id, previous))
        return True

    def subscribe_pose_intent(self, callback: Callable[[str, Any], None]) -> int:
        """Observe a pose command before it writes, including idempotent manual input."""
        token = self._next_listener_id
        self._next_listener_id += 1
        self._pose_intent_listeners[token] = callback
        return token

    def unsubscribe_pose_intent(self, token: int) -> None:
        self._pose_intent_listeners.pop(token, None)

    def update_pose(self, source_id: str, *, position=None, rotation=None, fov=None, focus=None, _origin=None) -> bool:
        source = self._sources.get(source_id)
        if source is None:
            return False
        if any(value is not None for value in (position, rotation, fov, focus)):
            for callback in tuple(self._pose_intent_listeners.values()):
                callback(source_id, _origin)
        changed = False
        if position is not None:
            pos = [float(v) for v in position]
            if len(pos) != 3:
                raise ValueError("position must contain x,y,z")
            if not all(math.isfinite(v) for v in pos):
                raise ValueError("position must be finite numbers")
            if pos != source.position:
                source.position = pos; changed = True
        if rotation is not None:
            rot = [float(v) for v in rotation]
            if len(rot) != 3:
                raise ValueError("rotation must contain x,y,z")
            if not all(math.isfinite(v) for v in rot):
                raise ValueError("rotation must be finite numbers")
            if rot != source.rotation:
                source.rotation = rot; changed = True
        if fov is not None:
            new_fov = float(fov)
            if not 1.0 <= new_fov <= 179.0:
                raise ValueError("fov must be between 1 and 179 degrees")
            if new_fov != source.fov:
                source.fov = new_fov; changed = True
        if focus is not None:
            new_focus = float(focus)
            if not 0.3 <= new_focus <= 200.0:
                raise ValueError("focus must be between 0.3 and 200 metres")
            if new_focus != source.focus:
                source.focus = new_focus; changed = True
        if changed:
            self._emit(CameraPoseEvent(source_id, list(source.position), list(source.rotation), source.fov, focus=source.focus))
        return True

    def take(self, *, transition: Optional[Dict[str, Any]] = None) -> bool:
        """Atomically exchange Program and Preview, then emit the resulting changes."""
        how = _transition(transition)        # checked before anything moves
        if not self._program_source or not self._preview_source:
            return False
        old_program, old_preview = self._program_source, self._preview_source
        if old_program == old_preview:
            return True
        self._program_source, self._preview_source = old_preview, old_program
        now = time.time()
        self._emit(CameraSwitchEvent("program", self._program_source, old_program, now, transition=how))
        self._emit(CameraSwitchEvent("preview", self._preview_source, old_preview, now))
        return True

    def get_program_source(self) -> Optional[CameraSource]:
        """Get current program source."""
        if self._program_source:
            return self._sources.get(self._program_source)
        return None

    def get_preview_source(self) -> Optional[CameraSource]:
        """Get current preview source."""  
        if self._preview_source:
            return self._sources.get(self._preview_source)
        return None

    # Status management
    def set_status(
        self,
        source_id: str,
        *,
        online: Optional[bool] = None,
        latency_ms: Optional[float] = None,
        frame_rate: Optional[float] = None,
        notes: Optional[str] = None,
    ) -> None:
        """Update camera status metrics."""
        if source_id not in self._sources:
            raise KeyError(f"Unknown camera '{source_id}'")
            
        entry = self._status.setdefault(
            source_id,
            CameraStatus(source_id=source_id, online=True),
        )
        
        if online is not None:
            entry.online = online
        if latency_ms is not None:
            entry.latency_ms = latency_ms
        if frame_rate is not None:
            entry.frame_rate = frame_rate
        if notes is not None:
            entry.notes = notes
        entry.last_check = time.time()

    def status(self, source_id: str) -> Optional[CameraStatus]:
        """Get status for specific camera."""
        return self._status.get(source_id)

    def list_status(self) -> List[CameraStatus]:
        """Get status for all cameras."""
        return list(self._status.values())


# Factory function for default camera setup
def create_default_cameras() -> CameraManager:
    """Create camera manager with default virtual camera setup."""
    
    manager = CameraManager()
    
    # Virtual cameras for immediate use
    manager.register(
        CameraSource(
            source_id="wide_shot",
            name="Wide Shot",
            description="Wide angle view of the scene",
            location="virtual",
            transport=CameraTransport.VIRTUAL,
            endpoint="virtual://wide_shot",
            position=[0.0, 2.0, 5.0],
            rotation=[0.0, 0.0, 0.0],
            fov=75.0,
            tags=["virtual", "wide", "establishing"]
        )
    )
    
    manager.register(
        CameraSource(
            source_id="medium_shot", 
            name="Medium Shot",
            description="Medium framing for dialogue",
            location="virtual",
            transport=CameraTransport.VIRTUAL,
            endpoint="virtual://medium_shot",
            position=[2.0, 1.5, 3.0],
            rotation=[0.0, -15.0, 0.0],
            fov=50.0,
            tags=["virtual", "medium", "dialogue"]
        )
    )
    
    manager.register(
        CameraSource(
            source_id="close_up",
            name="Close Up",
            description="Close framing for emotion",
            location="virtual", 
            transport=CameraTransport.VIRTUAL,
            endpoint="virtual://close_up",
            position=[1.0, 1.0, 1.5],
            rotation=[0.0, 0.0, 0.0],
            fov=35.0,
            tags=["virtual", "close", "emotion"]
        )
    )
    
    manager.register(
        CameraSource(
            source_id="overhead",
            name="Overhead Shot", 
            description="Top-down view",
            location="virtual",
            transport=CameraTransport.VIRTUAL,
            endpoint="virtual://overhead",
            position=[0.0, 5.0, 0.0],
            rotation=[90.0, 0.0, 0.0],
            fov=90.0,
            tags=["virtual", "overhead", "establishing"]
        )
    )
    
    # Physical camera examples (NDI sources)
    manager.register(
        CameraSource(
            source_id="cam1_ndi",
            name="Camera 1 NDI",
            description="Physical NDI camera #1",
            location="studio",
            transport=CameraTransport.NDI,
            endpoint="ndi://camera-1",
            tags=["physical", "ndi", "studio"]
        )
    )
    
    manager.register(
        CameraSource(
            source_id="cam2_rtmp",
            name="Camera 2 RTMP", 
            description="RTMP stream camera #2",
            location="remote",
            transport=CameraTransport.RTMP,
            endpoint="rtmp://streaming-server/cam2",
            tags=["physical", "rtmp", "remote"]
        )
    )
    
    # Set default program/preview
    manager.set_program_source("wide_shot")
    manager.set_preview_source("medium_shot")
    
    return manager
```

### `modules/drone_planning.py`

Blob: `6961c69db26d31783af31b04d2d004ca1aaff20a` · terminal newline: yes

```python
"""Virtual-set planning primitives. No real aircraft, no camera writes.

Point-path/straight-segment validation only. Renderer visibility, rig swept
volume, permission evaluation, speed/acceleration and approval are separate
integration gates. A clean result is PROVISIONAL, never flight authorization.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import math

EPS = 1e-9


def _finite(values):
    return all(math.isfinite(v) for v in values)


def _xyz(p):
    p = tuple(p)
    if len(p) != 3 or not _finite(p):
        raise ValueError("expected finite XYZ")
    return p


def _cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def _sub(a, b):
    return tuple(x-y for x, y in zip(a, b))


def _lerp(a, b, u):
    return tuple(x+(y-x)*u for x, y in zip(a, b))


def _on_edge(p, a, b):
    return (abs(_cross(_sub(b, a), _sub(p, a))) <= EPS and
            all(min(x, y)-EPS <= z <= max(x, y)+EPS
                for x, y, z in zip(a, b, p)))


@dataclass(frozen=True)
class Polygon:
    """Closed XZ polygon; square-grid selections are rectangular polygons.

    Concavity supported. Holes/multipolygons require separate region support.
    Caller must supply a simple, non-self-intersecting boundary.
    """
    points: tuple

    def __post_init__(self):
        points = tuple(tuple(p) for p in self.points)
        if (len(points) < 3 or len(set(points)) != len(points) or
                any(len(p) != 2 or not _finite(p) for p in points)):
            raise ValueError("invalid polygon")
        edges = tuple(zip(points, points[1:]+points[:1]))
        if abs(sum(_cross(a, b) for a, b in edges)) <= EPS:
            raise ValueError("degenerate polygon")
        for i, (a, b) in enumerate(edges):
            for j, (c, d) in enumerate(edges):
                if j <= i+1 or (i == 0 and j == len(edges)-1):
                    continue
                u, v = _sub(b, a), _sub(d, c)
                det = _cross(u, v)
                if abs(det) <= EPS:
                    if any(_on_edge(p, q, r) for p, q, r in
                           ((a,c,d),(b,c,d),(c,a,b),(d,a,b))):
                        raise ValueError("self-intersecting polygon")
                else:
                    t = _cross(_sub(c,a),v)/det
                    s = _cross(_sub(c,a),u)/det
                    if -EPS <= t <= 1+EPS and -EPS <= s <= 1+EPS:
                        raise ValueError("self-intersecting polygon")
        object.__setattr__(self, "points", points)

    def contains(self, p):
        x, z = p
        inside = False
        for a, b in zip(self.points, self.points[1:]+self.points[:1]):
            if _on_edge(p, a, b):
                return True
            if (a[1] > z) != (b[1] > z):
                if x < a[0]+(z-a[1])*(b[0]-a[0])/(b[1]-a[1]):
                    inside = not inside
        return inside

    def cuts(self, a, b):
        direction = _sub(b, a)
        for p, q in zip(self.points, self.points[1:]+self.points[:1]):
            edge = _sub(q, p)
            denom = _cross(direction, edge)
            if abs(denom) > EPS:
                yield _cross(_sub(p, a), edge)/denom
            else:
                # Collinear edge endpoints are relevant, including tangencies.
                length2 = sum(v*v for v in direction)
                if length2 > EPS:
                    for v in (p, q):
                        yield sum(x*y for x,y in zip(_sub(v,a),direction))/length2


@dataclass(frozen=True)
class Sector:
    """XZ annular wedge. Bearing zero = -Z, increasing toward +X."""
    center: tuple
    start: float
    sweep: float
    outer: float
    inner: float = 0.0

    def __post_init__(self):
        center = tuple(self.center)
        if (len(center) != 2 or not _finite((*center, self.start, self.sweep,
                self.inner, self.outer)) or not 0 < self.sweep <= 360 or
                not 0 <= self.inner < self.outer):
            raise ValueError("invalid sector")
        object.__setattr__(self, "center", center)

    def contains(self, p):
        x, z = _sub(p, self.center)
        radius = math.hypot(x, z)
        if radius < self.inner-EPS or radius > self.outer+EPS:
            return False
        if radius <= EPS or self.sweep == 360:
            return True
        delta = (math.degrees(math.atan2(x,-z))-self.start) % 360
        return delta <= self.sweep+EPS or delta >= 360-EPS

    def cuts(self, a, b):
        a = _sub(a, self.center)
        d = _sub(_sub(b, self.center), a)
        aa = sum(v*v for v in d)
        if aa <= EPS:
            return
        bb = 2*sum(x*y for x,y in zip(a,d))
        for radius in (self.inner, self.outer):
            cc = sum(v*v for v in a)-radius*radius
            disc = bb*bb-4*aa*cc
            if disc >= -EPS:
                root = math.sqrt(max(0,disc))
                yield (-bb-root)/(2*aa)
                yield (-bb+root)/(2*aa)
        for angle in (self.start, self.start+self.sweep):
            rad = math.radians(angle)
            ray = (math.sin(rad), -math.cos(rad))
            denom = _cross(d, ray)
            if abs(denom) > EPS:
                yield -_cross(a, ray)/denom


class Rule(str, Enum):
    NO_ENTRY = "no_entry"
    NO_OPERATE = "no_operate"
    NO_SHOOT_FROM = "no_shoot_from"
    NO_SHOOT_IN = "no_shoot_in"
    NO_VISIBILITY = "no_visibility"


@dataclass(frozen=True)
class Region:
    region_id: str
    shape: Polygon | Sector
    rules: frozenset
    height: tuple | None = None
    active: tuple | None = None
    camera_ids: frozenset = frozenset()

    def __post_init__(self):
        if not self.region_id or not isinstance(self.shape, (Polygon, Sector)):
            raise ValueError("invalid region")
        rules = frozenset(Rule(r) for r in self.rules)
        if not rules:
            raise ValueError("region needs a rule")
        object.__setattr__(self, "rules", rules)
        object.__setattr__(self, "camera_ids", frozenset(self.camera_ids))
        for name in ("height", "active"):
            bounds = getattr(self, name)
            if bounds is not None:
                bounds = tuple(bounds)
                if len(bounds) != 2 or not _finite(bounds) or bounds[0] > bounds[1]:
                    raise ValueError("invalid "+name)
                object.__setattr__(self, name, bounds)

    def hits(self, segment):
        """Test the continuous centerline including boundaries, time and height."""
        if self.camera_ids and segment.camera_id not in self.camera_ids:
            return False
        a,b = segment.start,segment.end
        cuts = [0.0,1.0,*self.shape.cuts((a[0],a[2]),(b[0],b[2]))]
        for bounds, start, end in ((self.height,a[1],b[1]),
                                   (self.active,segment.t0,segment.t1)):
            if bounds is not None and end != start:
                cuts.extend((v-start)/(end-start) for v in bounds)
        cuts = sorted({max(0,min(1,u)) for u in cuts if -EPS <= u <= 1+EPS})
        probes = cuts+[(x+y)/2 for x,y in zip(cuts,cuts[1:])]
        for u in probes:
            x,y,z = _lerp(a,b,u)
            t = segment.t0+(segment.t1-segment.t0)*u
            if self.height and not self.height[0]-EPS <= y <= self.height[1]+EPS:
                continue
            if self.active and not self.active[0]-EPS <= t <= self.active[1]+EPS:
                continue
            if self.shape.contains((x,z)):
                return True
        return False


@dataclass(frozen=True)
class Segment:
    camera_id: str
    t0: float
    t1: float
    start: tuple
    end: tuple
    operating: bool = True
    exposed: bool = True

    def __post_init__(self):
        if not self.camera_id or not _finite((self.t0,self.t1)) or self.t1 <= self.t0:
            raise ValueError("invalid segment identity/time")
        if type(self.operating) is not bool or type(self.exposed) is not bool:
            raise ValueError("explicit operating/exposure flags required")
        object.__setattr__(self,"start",_xyz(self.start))
        object.__setattr__(self,"end",_xyz(self.end))

    def at(self,t):
        return _lerp(self.start,self.end,(t-self.t0)/(self.t1-self.t0))


def closest_distance(a,b):
    """Exact simultaneous centerline separation for two linear segments."""
    lo,hi = max(a.t0,b.t0), min(a.t1,b.t1)
    if hi < lo:
        return None
    p = _sub(a.at(lo),b.at(lo))
    q = _sub(a.at(hi),b.at(hi))
    d = _sub(q,p)
    den = sum(v*v for v in d)
    u = max(0,min(1,-sum(x*y for x,y in zip(p,d))/den)) if den > EPS else 0
    return math.sqrt(sum(v*v for v in _lerp(p,q,u)))


@dataclass(frozen=True)
class CandidateReview:
    policy_revision: str
    crew_revision: str
    distance: float
    violations: tuple
    unresolved: tuple

    @property
    def status(self):
        return "blocked" if self.violations else "provisional"


def review_candidate(segments, regions, crew_segments, *,
                     policy_revision, crew_revision, clearance):
    """Review supplied virtual path; never authorize or execute it."""
    segments, regions, crew_segments = tuple(segments), tuple(regions), tuple(crew_segments)
    if (not segments or not policy_revision or not crew_revision or
            not math.isfinite(clearance) or clearance <= 0):
        raise ValueError("missing path/revisions/positive clearance")
    camera = segments[0].camera_id
    violations = []
    unresolved = {"renderer_visibility", "swept_rig_volume", "set_geometry",
                  "motion_limits", "filming_permissions", "director_approval",
                  "coverage_and_continuity", "positive_operating_zones"}
    distance = 0.0
    for i, s in enumerate(segments):
        if s.camera_id != camera:
            raise ValueError("candidate must describe one camera")
        if i and (abs(segments[i-1].t1-s.t0)>EPS or
                  math.dist(segments[i-1].end,s.start)>EPS):
            violations.append("discontinuous_path:"+str(i))
        distance += math.dist(s.start,s.end)
        for region in regions:
            if region.camera_ids and camera not in region.camera_ids:
                continue
            # View/target restrictions require renderer and subject geometry.
            if region.rules & {Rule.NO_SHOOT_IN, Rule.NO_VISIBILITY}:
                unresolved.add("view_policy:"+region.region_id)
            if not region.hits(s):
                continue
            for rule in (Rule.NO_ENTRY, Rule.NO_OPERATE, Rule.NO_SHOOT_FROM):
                applies = (rule == Rule.NO_ENTRY or
                           rule == Rule.NO_OPERATE and s.operating or
                           rule == Rule.NO_SHOOT_FROM and s.exposed)
                if applies and rule in region.rules:
                    violations.append(f"{i}:{region.region_id}:{rule.value}")
        for other in crew_segments:
            if other.camera_id == camera:
                continue
            sep = closest_distance(s,other)
            if sep is not None and sep <= clearance:
                violations.append(f"{i}:crew_clearance:{other.camera_id}")
    return CandidateReview(policy_revision,crew_revision,distance,
                           tuple(violations),tuple(sorted(unresolved)))


def offset_follow_candidate(camera_id, samples, offset):
    """Generate an unapproved straight-segment candidate from authored XYZ samples.

    Offset is world-relative, not actor-facing. No extrapolation or obstacle
    detours. Endpoint interpolation is only a candidate, not the actor's true
    between-sample trajectory or a smooth flight solution.
    """
    offset = _xyz(offset)
    points = [(t,tuple(x+y for x,y in zip(_xyz(p),offset))) for t,p in samples]
    if len(points)<2:
        raise ValueError("at least two authored samples required")
    return tuple(Segment(camera_id,t,u,p,q) for (t,p),(u,q) in zip(points,points[1:]))
```

### `tests/test_autonomous_camera_operator_hardening.py`

Blob: `cdfa2ae9c1e1025b1032adae2fac49143ddb0575` · terminal newline: yes

```python
"""Focused regressions for recovered operator and canonical pose boundary."""
import math
import unittest
from types import SimpleNamespace
from modules.camera_engine import (
    CameraNode, CameraEngine, CameraTransform, CameraType, Euler, Vec3,
    OperatorMode, IntentMode, SceneGraph, SceneObject, TargetSpec, ShotSpec,
    ShotResolver, ShotStatus, FollowBehavior, TargetTracker, FallbackLevel,
    MotionConstraint, ShotEvaluation, ShootingStyle, PanStyle, AcquisitionMode, CameraRole,
    TrackingMode, TrackPose, PerformanceTimeline,
)
from modules.autonomous_camera_operator import AutonomousCameraOperator

def scene():
    world = SceneGraph()
    world.register(SceneObject("actor", "Actor", Vec3(2, 1, 0), Vec3(.4, .9, .3)))
    return world

class OperatorTests(unittest.TestCase):
    def test_manual_locked_and_external_cameras_do_not_move(self):
        for mode, kind in [(OperatorMode.MANUAL_HUMAN, CameraType.VIRTUAL_SCENE),
                           (OperatorMode.LOCKED_OFF, CameraType.VIRTUAL_SCENE),
                           (OperatorMode.AI_OPERATOR, CameraType.EXTERNAL_FEED)]:
            c = CameraNode("a", "a", camera_type=kind, operator_mode=mode)
            c.set_target("actor")
            before = c.transform.to_dict()
            c._last_tick -= .05
            c.tick(scene())
            self.assertEqual(c.transform.to_dict(), before)

    def test_stationary_ptz_rejects_translation_and_roll(self):
        c = CameraNode("ptz", "ptz",
            transform=CameraTransform(Vec3(1, 2, 3), Euler(0, 0, 7), 60),
            motion_constraint=MotionConstraint.STATIONARY_PTZ)
        c.set_target("actor")
        # Even a future resolver that proposes a dolly move cannot move this mount.
        c._resolver.resolve = lambda *args: (
            CameraTransform(Vec3(50, 60, 70), Euler(20, 40, 90), 30),
            ShotEvaluation(), FallbackLevel.NONE)
        for _ in range(100):
            c._last_tick -= 1/30
            c.tick(scene())
        self.assertEqual(c.transform.position, Vec3(1, 2, 3))
        self.assertEqual(c.transform.rotation.roll, 7)
        self.assertGreater(c.transform.yaw, 0)
        self.assertGreater(c.transform.pitch, 0)
        self.assertLess(c.transform.fov, 60)

    def test_stationary_ptz_fallback_retains_mount(self):
        c = CameraNode("ptz", "ptz",
            transform=CameraTransform(Vec3(1, 2, 3), Euler(0, 0, 7), 30),
            motion_constraint=MotionConstraint.STATIONARY_PTZ)
        c.set_target("absent")
        c._last_tick -= 1/30
        c.tick(SceneGraph())
        self.assertEqual(c.transform.position, Vec3(1, 2, 3))
        self.assertEqual(c.transform.rotation.roll, 7)
        self.assertGreater(c.transform.fov, 30)

    def test_rapid_acquisition_vs_deliberate_pan(self):
        tracker = TargetTracker()
        a = CameraTransform()
        b = CameraTransform(rotation=Euler(yaw=90), fov=25)
        style = ShootingStyle(pan_style=PanStyle.DELIBERATE)
        slow = tracker.styled_step(a, b, style, .033)
        rapid = tracker.styled_step(a, b, style, .033, rapid=True)
        self.assertGreater(rapid.yaw, slow.yaw)
        self.assertLess(rapid.fov, slow.fov)

    def test_deliberate_pan_and_zoom_share_progress(self):
        a = CameraTransform()
        b = CameraTransform(rotation=Euler(yaw=90, pitch=20), fov=25)
        step = TargetTracker().styled_step(a, b,
            ShootingStyle(pan_style=PanStyle.DELIBERATE), .033)
        self.assertAlmostEqual(step.yaw / 90, step.pitch / 20)
        self.assertAlmostEqual(step.yaw / 90, (60-step.fov) / 35)

    def test_visible_zoom_off_and_program_protection(self):
        c = CameraNode("a", "a", role=CameraRole.PROGRAM,
            shooting_style=ShootingStyle(framing_lock="close_up", visible_zoom=False))
        c.set_target("actor")
        c._last_tick -= .05
        frame = c.tick(scene(), movement_visible=False)
        self.assertTrue(frame.movement_visible)
        self.assertEqual(frame.transform.fov, 60)
        c.assign_role(CameraRole.STANDBY)
        c._last_tick -= .05
        frame = c.tick(scene(), movement_visible=False)
        self.assertLess(frame.transform.fov, 60)

    def test_visible_zoom_enabled(self):
        c = CameraNode("a", "a", role=CameraRole.PROGRAM,
            shooting_style=ShootingStyle(framing_lock="close_up",
                pan_style=PanStyle.DELIBERATE, visible_zoom=True))
        c.set_target("actor")
        c._last_tick -= .05
        self.assertLess(c.tick(scene()).transform.fov, 60)

    def test_shaky_cam_is_bounded_and_does_not_drift_mount(self):
        c = CameraNode("a", "a", intent_mode=IntentMode.HOLD_COMPOSITION,
            motion_constraint=MotionConstraint.STATIONARY_PTZ,
            shooting_style=ShootingStyle(pan_style=PanStyle.SHAKY, shake_degrees=.5))
        base = c.transform.to_dict()
        for _ in range(60):
            c._last_tick -= 1/30
            frame = c.tick(scene())
            self.assertLessEqual(abs(frame.transform.yaw), .5)
            self.assertLessEqual(abs(frame.transform.pitch), .5)
            self.assertEqual(frame.transform.position.to_dict(), base["position"])
        self.assertEqual(c.transform.to_dict(), base)

    def test_framing_lock_overrides_shot_override(self):
        c = CameraNode("a", "a", shooting_style=ShootingStyle(framing_lock="close_up"))
        c.load_shot_queue([ShotSpec("s", "scene", targets=[TargetSpec("actor")],
            fov_override=100)])
        c._last_tick -= .05
        frame = c.tick(scene(), movement_visible=False)
        self.assertLess(frame.transform.fov, 60)

    def test_authored_lookahead_without_prior_motion(self):
        world = scene()
        world.set_performance_snapshot(2.0, {"actor": PerformanceTimeline(
            "take1", lambda t: TrackPose((2 + (t-2)*4, 1, 0), (0, 45, 0)))})
        t = CameraTransform()
        reactive = ShotResolver().resolve(t, TargetSpec("actor",
            tracking_mode=TrackingMode.REACTIVE), IntentMode.FOLLOW_SUBJECT, world, .03)
        authored = ShotResolver().resolve(t, TargetSpec("actor",
            tracking_mode=TrackingMode.CHOREOGRAPHED), IntentMode.FOLLOW_SUBJECT, world, .03)
        self.assertGreater(authored[0].yaw, reactive[0].yaw)
        self.assertIn("tracking:choreographed", authored[1].notes)
        self.assertEqual(world.planned_pose("actor").rotation, (0, 45, 0))

    def test_diverged_or_cleared_track_falls_back(self):
        world = scene()
        world.set_performance_snapshot(2.0, {"actor": PerformanceTimeline(
            "old-take", lambda t: TrackPose((100+t, 1, 0)))})
        target = TargetSpec("actor", tracking_mode=TrackingMode.CHOREOGRAPHED)
        t = CameraTransform()
        for _ in range(2):
            result = ShotResolver().resolve(t, target, IntentMode.FOLLOW_SUBJECT, world, .03)
            self.assertIn("tracking:reactive", result[1].notes)
            self.assertIn("authored_track_unavailable_or_diverged", result[1].notes)
            world.clear_performance_snapshot()

    def test_track_end_never_extrapolates_authored_pose(self):
        world = scene()
        world.set_performance_snapshot(2.0, {"actor": PerformanceTimeline(
            "take1", lambda t: TrackPose((2, 1, 0)) if t <= 2 else None)})
        self.assertIsNone(world.planned_pose("actor", .35))
        result = ShotResolver().resolve(CameraTransform(), TargetSpec("actor"),
            IntentMode.FOLLOW_SUBJECT, world, .03)
        self.assertIn("tracking:reactive", result[1].notes)

    def test_close_up_is_tighter(self):
        resolver = ShotResolver()
        t = CameraTransform()
        world = scene()
        medium = resolver.resolve(t, TargetSpec("actor"), IntentMode.FOLLOW_SUBJECT, world, .03)[0]
        close = resolver.resolve(t, TargetSpec("actor", "close_up"), IntentMode.FOLLOW_SUBJECT, world, .03)[0]
        self.assertLess(close.fov, medium.fov)

    def test_exact_overhead_aim_preserves_heading(self):
        world = SceneGraph()
        world.register(SceneObject("actor", "Actor", Vec3(0, 0, 0), Vec3(.4, .9, .3)))
        desired, _, _ = ShotResolver().resolve(
            CameraTransform(Vec3(0, 5, 0), Euler(yaw=37)), TargetSpec("actor"),
            IntentMode.FOLLOW_SUBJECT, world, .03)
        self.assertAlmostEqual(desired.pitch, 90)
        self.assertAlmostEqual(desired.yaw, 37)

    def test_same_source_cannot_be_preview_and_program(self):
        e = CameraEngine()
        e.register(CameraNode("a", "a"))
        e.set_program("a")
        self.assertFalse(e.set_preview("a"))
        self.assertEqual(e.program_camera().role, CameraRole.PROGRAM)

    def test_reassignment_clears_old_target(self):
        c = CameraNode("a", "a")
        c.set_target("actor")
        c.load_shot_queue([ShotSpec("new", "scene")])
        self.assertFalse(c.targets)
        self.assertEqual(c.intent_mode, IntentMode.HOLD_COMPOSITION)

    def test_pitch_visibility_and_roll_snapshot(self):
        world = SceneGraph()
        world.register(SceneObject("floor", "floor", Vec3(), Vec3(1, .1, 1)))
        t = CameraTransform(Vec3(0, 5, 0), Euler(90, 0, 12), 60)
        self.assertIn("floor", [o.object_id for o in world.query_frustum(t)])
        c = CameraNode("a", "a", operator_mode=OperatorMode.LOCKED_OFF, transform=t)
        self.assertEqual(c.tick(world).transform.rotation.roll, 12)

    def test_queue_is_copied_and_preserves_target_settings(self):
        shot = ShotSpec("shot", "scene", targets=[TargetSpec("actor", maintain_headroom=False)])
        c = CameraNode("a", "a")
        c.load_shot_queue([shot])
        c.prepare_next_shot()
        self.assertEqual(shot.status, ShotStatus.QUEUED)
        self.assertFalse(c.targets[0].maintain_headroom)

    def test_missing_target_retains_intent_and_recovers(self):
        c = CameraNode("a", "a")
        c.set_target("actor")
        c._last_tick -= .05
        c.tick(SceneGraph())
        self.assertNotEqual(c.fallback, FallbackLevel.NONE)
        self.assertEqual(c.intent_mode, IntentMode.FOLLOW_SUBJECT)
        world = scene()
        for _ in range(180):
            c._last_tick -= 1/30
            c.tick(world)
        self.assertEqual(c.fallback, FallbackLevel.NONE)

    def test_removed_preview_cannot_be_taken(self):
        e = CameraEngine()
        e.register(CameraNode("a", "a"))
        e.set_preview("a")
        e.deregister("a")
        self.assertFalse(e.take())

    def test_smoothing_time_consistency(self):
        tracker = TargetTracker()
        a = CameraTransform()
        b = CameraTransform(rotation=Euler(yaw=90))
        one = tracker.step(a, b, FollowBehavior.SOFT_FOLLOW, 1/30)
        two = tracker.step(tracker.step(a, b, FollowBehavior.SOFT_FOLLOW, 1/60),
                           b, FollowBehavior.SOFT_FOLLOW, 1/60)
        self.assertAlmostEqual(one.yaw, two.yaw)

class FakeManager:
    def __init__(self):
        self.source = SimpleNamespace(source_id="a", name="a", position=[0, 1, 5],
            rotation=[0, 0, 0], fov=60, transport=SimpleNamespace(value="virtual"))
        self.writes = 0
    def get(self, sid):
        return self.source if sid == "a" else None
    def status(self, sid):
        return SimpleNamespace(online=True)
    def get_program_source(self):
        return self.source
    def get_preview_source(self):
        return None
    def update_pose(self, sid, *, rotation, fov):
        self.source.rotation = list(rotation)
        self.source.fov = fov
        self.writes += 1
        return True

class BoundaryTests(unittest.TestCase):
    def test_manual_edit_revokes_operator(self):
        m = FakeManager()
        op = AutonomousCameraOperator(m, scene(), pitch_sign=1)
        c = op.assign("a", [ShotSpec("s", "scene", targets=[TargetSpec("actor")])])
        c._last_tick -= .05
        op.tick()
        self.assertGreater(m.writes, 0)
        before = m.writes
        m.source.rotation = [10, 20, 0]
        op.tick()
        self.assertNotIn("a", op.nodes)
        self.assertEqual(m.writes, before)

    def test_duplicate_assignment_rejected(self):
        m = FakeManager()
        op = AutonomousCameraOperator(m, scene(), pitch_sign=1)
        shot = ShotSpec("s", "scene", targets=[TargetSpec("actor")])
        original = op.assign("a", [shot])
        with self.assertRaises(ValueError):
            op.assign("a", [shot])
        self.assertIs(op.nodes["a"], original)

    def test_status_exception_releases_camera(self):
        m = FakeManager()
        op = AutonomousCameraOperator(m, scene(), pitch_sign=1)
        op.assign("a", [ShotSpec("s", "scene")])
        def broken(sid):
            raise RuntimeError("status unavailable")
        m.status = broken
        self.assertEqual(op.tick(), {})
        self.assertNotIn("a", op.nodes)

    def test_external_camera_rejected(self):
        m = FakeManager()
        m.source.transport.value = "ndi"
        op = AutonomousCameraOperator(m, scene(), pitch_sign=1)
        with self.assertRaises(ValueError):
            op.assign("a", [ShotSpec("s", "scene")])

if __name__ == "__main__":
    unittest.main()
```

### `tests/test_camera_cadet_canonical_manager.py`

Blob: `fa209c84697c0b1d6c6c65a9d9386a481926b97f` · terminal newline: yes

```python
"""Exercise the recovered Camera Cadet against December's actual CameraManager."""
import unittest

from modules.cameras import CameraManager, CameraSource, CameraTransport, CameraPoseEvent, CameraSwitchEvent
from modules.autonomous_camera_operator import AutonomousCameraOperator
from modules.camera_engine import SceneGraph, SceneObject, Vec3, ShotSpec, TargetSpec


class CanonicalCameraCadetTests(unittest.TestCase):
    def setUp(self):
        self.manager = CameraManager()
        for sid, transport in (("human", CameraTransport.VIRTUAL),
                               ("cadet", CameraTransport.VOXEL_3D),
                               ("external", CameraTransport.NDI)):
            self.manager.register(CameraSource(sid, sid, "set", "test", transport, "",
                position=[0, 1, 5], rotation=[0, 0, 7]))
        self.manager.set_program_source("human")
        self.manager.set_preview_source("cadet")
        self.events = []
        self.manager.subscribe(self.events.append)
        self.scene = SceneGraph()
        self.scene.register(SceneObject("actor", "Actor", Vec3(2, 1, 0), Vec3(.4, .9, .3)))
        # Synthetic coordinate sign only. Renderer convention is a separate gate.
        self.operator = AutonomousCameraOperator(self.manager, self.scene, pitch_sign=1)
        self.shot = ShotSpec("shot", "scene", targets=[TargetSpec("actor")])

    def tearDown(self):
        self.operator.close()

    def tick(self, node, count=10):
        for _ in range(count):
            node._last_tick -= 1/30
            self.operator.tick()

    def test_parallel_operation_preserves_program_preview_and_manual_camera(self):
        node = self.operator.assign("cadet", [self.shot])
        human = self.manager.get("human")
        self.manager.update_pose("human", rotation=[3, 11, 7])
        self.events.clear()
        self.tick(node)
        self.assertEqual(self.manager.get_program_source().source_id, "human")
        self.assertEqual(self.manager.get_preview_source().source_id, "cadet")
        self.assertEqual(human.rotation, [3, 11, 7])
        self.assertEqual(self.manager.get("cadet").position, [0, 1, 5])
        self.assertEqual(self.manager.get("cadet").rotation[2], 7)
        self.assertTrue(any(isinstance(e, CameraPoseEvent) and e.source_id == "cadet" for e in self.events))
        self.assertFalse(any(isinstance(e, CameraSwitchEvent) for e in self.events))
        self.assertEqual(len(self.manager.list_sources()), 3)

    def test_human_take_and_manual_release_are_authoritative(self):
        node = self.operator.assign("cadet", [self.shot])
        self.tick(node)
        self.assertTrue(self.manager.take())
        self.assertEqual(self.manager.get_program_source().source_id, "cadet")
        self.tick(node)
        self.assertEqual(self.manager.get_program_source().source_id, "cadet")
        self.operator.release("cadet")
        self.manager.update_pose("cadet", rotation=[10, 20, 7])
        self.tick(node)
        self.assertEqual(self.manager.get("cadet").rotation, [10, 20, 7])

    def test_external_edit_releases_assignment_and_external_feed_cannot_be_assigned(self):
        node = self.operator.assign("cadet", [self.shot])
        self.tick(node)
        self.manager.update_pose("cadet", rotation=[12, 40, 7])
        self.tick(node)
        self.assertNotIn("cadet", self.operator.nodes)
        self.assertEqual(self.manager.get("cadet").rotation, [12, 40, 7])
        with self.assertRaises(ValueError):
            self.operator.assign("external", [self.shot])

    def test_removed_source_does_not_get_recreated(self):
        node = self.operator.assign("cadet", [self.shot])
        self.manager.remove("cadet")
        self.tick(node)
        self.assertIsNone(self.manager.get("cadet"))
        self.assertNotIn("cadet", self.operator.nodes)


if __name__ == "__main__":
    unittest.main()
```

### `tests/test_camera_cadet_runtime.py`

Blob: `589db349f26e9ce76026f6c711df22bed00a7929` · terminal newline: yes

```python
"""Mounted rehearsal runtime: one canonical camera registry and manual takeover."""
import unittest
from types import SimpleNamespace

from modules.cameras import CameraManager, CameraSource, CameraTransport
from modules.camera_cadet_runtime import CameraCadetRuntime, CadetAssignment


class CameraCadetRuntimeTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.manager = CameraManager()
        for sid, transport, endpoint in (
            ("human", CameraTransport.VIRTUAL, ""),
            ("rust_cam_1", CameraTransport.VOXEL_3D, "rust://rust_cam_1"),
        ):
            self.manager.register(CameraSource(sid, sid, "set", "", transport, endpoint,
                position=[0, 1, 5], rotation=[0, 180, 7]))
        self.manager.set_program_source("human")
        self.manager.set_preview_source("rust_cam_1")
        self.manifest = SimpleNamespace(scene_id="set1",
            scale_calibration=SimpleNamespace(meters_per_unit=1.0),
            blocking_marks=[SimpleNamespace(mark_id="mark1", position=[2, 2, 0])])
        self.stage = SimpleNamespace(scene=self.manifest)
        self.rust = SimpleNamespace(status=lambda: {"connected": True}, _tasks=set())
        self.runtime = CameraCadetRuntime(self.manager, self.stage, self.rust, enabled=True)
        self.runtime.start()
        self.request = CadetAssignment(scene_id="set1", mark_id="mark1")

    async def asyncTearDown(self):
        await self.runtime.stop()

    def tick(self, count=10):
        for _ in range(count):
            for node in self.runtime.operator.nodes.values():
                node._last_tick -= 1/30
            self.runtime.tick()

    async def test_parallel_rehearsal_and_native_axes(self):
        self.runtime.assign("rust_cam_1", self.request)
        self.tick(20)
        src = self.manager.get("rust_cam_1")
        self.assertEqual(src.position, [0, 1, 5])
        self.assertEqual(src.rotation[2], 7)
        self.assertGreater(src.rotation[0], 0)  # Target is above camera.
        self.assertLess(src.rotation[1], 180)  # Native +X target, -Z forward.
        self.assertEqual(self.manager.get_program_source().source_id, "human")
        self.assertEqual(self.manager.get_preview_source().source_id, "rust_cam_1")

    async def test_idempotent_manual_command_releases(self):
        self.runtime.assign("rust_cam_1", self.request)
        self.tick()
        source = self.manager.get("rust_cam_1")
        old = list(source.rotation)
        self.manager.update_pose(source.source_id, rotation=old)
        self.assertFalse(self.runtime.status()["assignments"])
        self.tick()
        self.assertEqual(source.rotation, old)

    async def test_scene_reload_revokes_assignment(self):
        self.runtime.assign("rust_cam_1", self.request)
        self.stage.scene = None
        self.tick()
        self.assertFalse(self.runtime.status()["assignments"])

    async def test_disconnected_and_private_sources_are_refused(self):
        self.manager.get("rust_cam_1").is_private = True
        with self.assertRaises(ValueError):
            self.runtime.assign("rust_cam_1", self.request)
        self.rust.status = lambda: {"connected": False}
        with self.assertRaises(RuntimeError):
            self.runtime.assign("rust_cam_1", self.request)

    async def test_disabled_runtime_cannot_assign(self):
        await self.runtime.stop()
        with self.assertRaises(RuntimeError):
            self.runtime.assign("rust_cam_1", self.request)
```

### `tests/test_drone_planning.py`

Blob: `d9da414e20aaf4e28f774a801b3c2094aec3d711` · terminal newline: yes

```python
import math
import unittest
from modules.drone_planning import (
    Polygon, Sector, Rule, Region, Segment, closest_distance,
    review_candidate, offset_follow_candidate,
)


def box(x0=-1,x1=1,z0=-1,z1=1):
    return Polygon(((x0,z0),(x1,z0),(x1,z1),(x0,z1)))


def review(path, regions=(), crew=()):
    return review_candidate(path, regions, crew, policy_revision="set-v1",
                            crew_revision="crew-v1", clearance=.25)


class GeometryTests(unittest.TestCase):
    def test_crossing_between_outside_endpoints(self):
        r = Region("crew",box(),{Rule.NO_ENTRY})
        s = Segment("drone",0,2,(-2,0,0),(2,0,0),False,False)
        self.assertTrue(r.hits(s))
        self.assertEqual(review([s],[r]).status,"blocked")

    def test_altitude_and_time(self):
        r = Region("crew",box(),{Rule.NO_ENTRY},height=(0,2),active=(4,6))
        self.assertFalse(r.hits(Segment("drone",4,6,(-2,3,0),(2,3,0))))
        self.assertFalse(r.hits(Segment("drone",0,2,(-2,1,0),(2,1,0))))
        self.assertTrue(r.hits(Segment("drone",4,6,(-2,1,0),(2,1,0))))

    def test_wraparound_wedge(self):
        s = Sector((0,0),340,40,5)
        self.assertTrue(s.contains((0,-3)))
        self.assertFalse(s.contains((0,3)))
        r = Region("wedge",s,{Rule.NO_ENTRY})
        self.assertTrue(r.hits(Segment("drone",0,1,(-2,0,-3),(2,0,-3))))

    def test_annular_hole_and_tangent(self):
        r = Region("ring",Sector((0,0),0,360,5,3),{Rule.NO_ENTRY})
        self.assertFalse(r.hits(Segment("drone",0,1,(-1,0,0),(1,0,0))))
        self.assertTrue(r.hits(Segment("drone",0,1,(-7,0,5),(7,0,5))))

    def test_concave_polygon(self):
        p = Polygon(((0,0),(4,0),(4,1),(1,1),(1,4),(0,4)))
        self.assertTrue(p.contains((.5,3)))
        self.assertFalse(p.contains((2,2)))

    def test_self_intersection_rejected(self):
        with self.assertRaises(ValueError):
            Polygon(((0,0),(3,2),(0,3),(2,0)))

    def test_boundary_is_restricted(self):
        r = Region("crew",box(),{Rule.NO_ENTRY})
        self.assertTrue(r.hits(Segment("drone",0,2,(-2,0,1),(2,0,1))))

    def test_scope(self):
        r = Region("crew",box(),{Rule.NO_ENTRY},camera_ids={"other"})
        self.assertFalse(r.hits(Segment("drone",0,2,(-2,0,0),(2,0,0))))


class PlanningTests(unittest.TestCase):
    def test_transit_vs_shooting(self):
        r = Region("crew",box(),{Rule.NO_OPERATE,Rule.NO_SHOOT_FROM})
        transit = Segment("drone",0,2,(-2,0,0),(2,0,0),False,False)
        self.assertEqual(review([transit],[r]).status,"provisional")
        shooting = Segment("drone",0,2,(-2,0,0),(2,0,0))
        self.assertEqual(len(review([shooting],[r]).violations),2)

    def test_simultaneous_crossing(self):
        a = Segment("drone",0,2,(-2,0,0),(2,0,0))
        b = Segment("other",0,2,(0,0,-2),(0,0,2))
        later = Segment("other",3,5,(0,0,-2),(0,0,2))
        self.assertAlmostEqual(closest_distance(a,b),0)
        self.assertIsNone(closest_distance(a,later))
        self.assertEqual(review([a],crew=[b]).status,"blocked")
        self.assertEqual(review([a],crew=[later]).status,"provisional")

    def test_protected_view_is_unresolved_not_approved(self):
        r = Region("protected",box(),{Rule.NO_VISIBILITY})
        s = Segment("drone",0,1,(-5,0,0),(-4,0,0))
        result = review([s],[r])
        self.assertEqual(result.status,"provisional")
        self.assertIn("view_policy:protected",result.unresolved)
        self.assertIn("director_approval",result.unresolved)

    def test_offset_candidate_distance_and_continuity(self):
        path = offset_follow_candidate("drone",[(0,(0,0,0)),(2,(3,0,4)),
                                                 (3,(3,0,5))],(0,2,1))
        self.assertEqual(path[0].start,(0,2,1))
        self.assertEqual(path[0].end,path[1].start)
        self.assertAlmostEqual(review(path).distance,6)

    def test_gap_is_blocked(self):
        a = Segment("drone",0,1,(0,0,0),(1,0,0))
        b = Segment("drone",2,3,(1,0,0),(2,0,0))
        self.assertEqual(review([a,b]).status,"blocked")

    def test_invalid_time_and_nonfinite(self):
        with self.assertRaises(ValueError):
            Segment("drone",1,1,(0,0,0),(1,0,0))
        with self.assertRaises(ValueError):
            Segment("drone",0,1,(math.nan,0,0),(1,0,0))
        with self.assertRaises(ValueError):
            Sector((0,0),0,0,1)


if __name__ == "__main__":
    unittest.main()
```

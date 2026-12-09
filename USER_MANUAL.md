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
- **All four** can also send the two system warnings and freeze or unfreeze someone.
- **All four** can also send someone to the waiting room and bring them back, and ban for a day once the warnings allow it.
- **Holding a talking-to** is for the owner, a host or a director, and anyone one of them appoints. A moderator or security manager can send someone, but holds the talk only if appointed.
- **Mute** now covers chat and the microphone.
- **Ban someone from chat** belongs to no position, like banning for good. Only the owner has it, until the owner gives it with **Also give them…**.
- **Ban someone for good** belongs to no position. Only the owner has it, until the owner gives it to someone with **Also give them…**. A moderator or admin account does not get it automatically.
- Password requests belong to no position. The owner can add them with **Also give them…**.

**If something goes wrong**

- **Someone cannot do something:** check their position above, that the session is still open, or add the single ability.

**Checked:** Tested by automated tests that call the program directly; the button itself was not pressed in a test.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: banning for good was taken out of every preset. Code: branch claude/cricket-network-2026-12-04, commit 722c6d1b. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: added the waiting room and the day ban to all four positions. Code: branch claude/cricket-network-2026-12-04, commit f107245d. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: added who holds a talking-to. Code: branch claude/cricket-network-2026-12-04, commit bcaae483. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: all four positions can warn and freeze. Code: branch claude/cricket-network-2026-12-04, commit e1994fb9. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 6, 2026: mute covers the microphone, and the chat ban is the owner's to give. Code: branch claude/cricket-network-2026-12-04, commit 473d3200. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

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

- Turn on the **Muted** switch. Their studio chat messages are refused, and their microphone is not passed on to the production mix, until you turn it off.
- A muted person can still use their private Cricket.
- If the owner muted them, the switch reads **Muted by the owner**. You cannot turn it off, and you cannot mute them again over it.

**If something goes wrong**

- **The muted person sees “You are muted in chat, so this was not sent.”:** that is expected.
- **The person is not listed:** only people with the walking studio open are shown.
- **They can chat again after a restart:** mutes are not kept when PubCast restarts. Mute again.
- **The switch reads Muted by the owner and will not change:** only the owner can lift it. Use **Ask the owner** in your Cricket.
- **Their voice is not on the recording:** that is the mute. It stops what reaches the production mix; turning the switch off lets it through again from the next moment.

**Checked:** On a real running PubCast with sign-in required: a muted person's chat was refused and their microphone frames were read but not passed to the mixer, and passed again after unmuting; staff could not lift or replace the owner's mute; the switch was pressed in a real browser (Chromium). Not tried on Windows, a real phone, or a real microphone.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 6, 2026: the switch is now called Muted and also silences the microphone; the owner's mute is the owner's to lift. Code: branch claude/cricket-network-2026-12-04, commit 473d3200. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## Booting and banning

**How to reach it**

Open your Cricket, then **People here**.

**How to use it**

- **Warnings come first.** In the Cricket, Boot stays greyed out until the person has had both warnings today; on the host panel, Boot answers “Not yet”. See **Warnings from the system**. The owner, and anyone given **Ban someone for good**, need none.
- Type a reason if you like. It is kept in the security log, and the person removed sees it. The rest of the room is not told it.
- **Boot** puts them out until PubCast restarts. **Ban** puts them out for good, until someone lets them back in.
- **Only the owner can ban for good**, unless the owner has given that to someone. Everyone else is not shown **Ban**. The host panel’s **Ban for good** button follows the same rule.
- Each needs a second press within four seconds.
- Both remove the person from this whole copy of PubCast, not from one session.
- On the walking studio the person sees “Removed from the server.”

**If something goes wrong**

- **No Boot or Ban button:** your position does not include it. No position includes Ban; ask the owner.
- **“Only the owner can ban someone for good, unless the owner has given you that.”:** you tried a ban with no end, or longer than 24 hours.
- **A ban for a day:** see **Banning for a day** below. Boot is different: it can last longer than a day if PubCast stays running.
- **Where the host panel is:** the owner and moderator accounts also have the host panel on the walking page.
- **“Not yet. They need both system warnings today…”:** send the warnings, and make sure both reached them.
- **“Only the owner can do that to this person.”:** they are the owner, or you act through a position and they are a moderator or hold a position.
- **“mod role or a position that allows this is required”:** your position was taken back or never included it.

**Checked:** Boot was pressed in a simulated browser. Ban was tested without pressing its button. Who is refused a lasting ban was tested by automated tests. The host panel’s Ban for good was checked as shown or hidden in a simulated browser, not pressed.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: banning for good is the owner’s unless the owner gives it to someone. Code: branch claude/cricket-network-2026-12-04, commit 722c6d1b. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: pointed to the new day ban. Code: branch claude/cricket-network-2026-12-04, commit f107245d. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: Boot now needs both system warnings first. Code: branch claude/cricket-network-2026-12-04, commit e1994fb9. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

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
- The same goes for the owner’s mute and the owner’s ban from chat. Staff cannot lift them, or mute again over them.
- The same two rules cover the waiting room: staff cannot send the owner, and cannot undo or replace the owner’s own send.
- Someone who has been booted cannot use a position they hold.

**If something goes wrong**

- **A refusal mentions the owner:** use **Ask the owner** in your Cricket.

**Checked:** Tested by automated tests that call the program directly; the button itself was not pressed in a test.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: added the waiting room. Code: branch claude/cricket-network-2026-12-04, commit f107245d. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 6, 2026: added the owner's mute and chat ban. Code: branch claude/cricket-network-2026-12-04, commit 473d3200. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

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
- Including studio door knocks, the line to get in, taking control in a position.
- Muting or banning from chat, from the Cricket, someone who is only in studio chat and not on the walking page. The owner can lift a chat ban for them under **Banned from chat**, but cannot yet start one.
- Silencing chat or microphones for someone in the waiting room or frozen.
- Warnings read out loud, or delivered to someone who is only in studio chat.
- Freezing anywhere other than the walking page.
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

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: freezing is now part of positions; listed what it does not do. Code: branch claude/cricket-network-2026-12-04, commit e1994fb9. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 6, 2026: muting for yourself, the room-wide mute and the chat ban now exist; listed what is still missing. Code: branch claude/cricket-network-2026-12-04, commit 473d3200. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## The waiting room for someone already inside

**How to reach it**

Open your Cricket, then **People here**. The owner and moderator accounts also have it on the host panel of the walking page, under **Control**.

**How to use it**

- **Warnings come first** for a time-out or a talking-to: both system warnings, the same day. A tune-up needs none. The owner, and anyone given **Ban someone for good**, need none.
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

- **“Not yet. They need both system warnings today…”:** see **Warnings from the system**.
- **The person was frozen:** sending them here ends the freeze.
- **The person is not under People here:** they are not on the walking page, and cannot be sent from the Cricket.
- **“Only the owner can do that to this person.” or “The owner made that decision.”:** ask the owner.
- **“You can’t use the waiting room from here.”:** your position was taken back.
- **“They are waiting for a talking-to. Let them in or let them go first.”:** that talk has to be decided before anything else.
- **They can still be heard:** the waiting room does not silence chat or microphones yet. Use **Muted** for chat and the microphone.
- **PubCast was restarted:** time-outs and tune-ups end, and a time-out cut short that way does not count as sat out. A talking-to is still waiting.

**Checked:** Send and Bring back in the Cricket were pressed in a simulated browser, and the host panel’s Send to waiting room by older automated tests (Linux). Not tried on Windows or a real phone.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit f107245d. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: tune-up and talking-to now work differently from a time-out. Code: branch claude/cricket-network-2026-12-04, commit bcaae483. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: a time-out or talking-to now needs both system warnings first. Code: branch claude/cricket-network-2026-12-04, commit e1994fb9. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 6, 2026: the mute switch is now called Muted. Code: branch claude/cricket-network-2026-12-04, commit 473d3200. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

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
- The line under the person says where they stand, such as **Waiting-room warnings today: 1. Cool-down sat out.**
- These are not the two system warnings. Those come first, before the person can be sent to the waiting room at all.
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

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: renamed the count to Waiting-room warnings today. The ban stays 24 hours. Code: branch claude/cricket-network-2026-12-04, commit e1994fb9. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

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

---

## Warnings from the system

**How to reach it**

Open your Cricket, then **People here**, then the person. The owner and moderator accounts also have it on the host panel of the walking page, under **Control**.

**How to use it**

- Press **Send first warning**. On their walking page they see **A message from the system**: “You are misbehaving.”
- If it goes on, press **Send second warning**. They see “This can't continue.”
- They press **OK** to close each one.
- The line under the person counts them, such as **Warnings from the system today: 1 of 2.**
- A warning counts only once their walking page has received it. If they are away, they get it when they come back.
- Only after both can staff freeze them, send them to the waiting room for a time-out or a talking-to, or boot them. If it persists after that, see **Banning for a day**.
- The owner, and anyone given **Ban someone for good**, can act without them. A tune-up never needs them.
- The count starts again each day, by the clock of the computer running PubCast.

**If something goes wrong**

- **“The last warning hasn't reached them yet.”:** they are not connected. Wait until they return.
- **Both warnings sent is greyed out:** there is no third. Freeze them or use the waiting room.
- **The button is briefly greyed out:** it waits three seconds so a double press is not both warnings.
- **“You can't warn yourself.” or “Only the owner can do that to this person.”:** ask the owner.

**Checked:** Both warnings were sent from the Cricket in a simulated browser and seen on the other person's page; the first was also sent from the host panel. Delivery to someone away was tested by automated tests. Crossing midnight, Windows and real phones were not tested.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit e1994fb9. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## Freezing someone

**How to reach it**

Open your Cricket, then **People here**: the **Frozen** switch. The owner and moderator accounts also have **Freeze** and **Unfreeze** on the host panel, under **Control**.

**How to use it**

- Turn **Frozen** on after both warnings. The person sees **You are frozen**.
- They can still see and hear. They cannot walk or use doors, and others see them where they stood.
- Turn it off to let them move. There is no timer.
- Sending them to the waiting room ends the freeze.
- Chat is not silenced. Use **Muted** for that.
- If the owner froze them, only the owner can undo it.

**If something goes wrong**

- **The switch is greyed out:** they have not had both warnings today.
- **“The host is controlling their avatar…”:** release them first.
- **“You can't unfreeze yourself.”:** ask someone else on staff.
- **They are free after a restart:** a freeze is not kept when PubCast restarts. Freeze them again.
- **They are not frozen elsewhere:** the freeze is on the walking page only.

**Checked:** The switch was used in a simulated browser: walking and doors were blocked, reloading kept the freeze, and turning it off let them walk. The host panel's Freeze and Unfreeze were pressed too. Not tried on Windows or a real phone.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit e1994fb9. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 6, 2026: the mute switch is now called Muted. Code: branch claude/cricket-network-2026-12-04, commit 473d3200. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## Pausing a take

**How to reach it**

Two places, once a take is recording:

- **Control Room:** open the **RECORDING** station. **PAUSE** sits next to **STOP**.
- **Director Switcher:** **PAUSE** is in the row with **REC**, **CUT** and **MARK**.

**How to use it**

- Press **PAUSE**. Each camera closes the file it was writing, and the button turns to **RESUME**. The Control Room's badge shows **PAUSED**.
- Press **RESUME** to carry on. Each camera starts a new piece of the same take.
- Press **STOP** when you're done. The pieces are joined into one file per camera, with the paused time left out.
- The pieces are deleted only after the joined file has been checked. If PubCast can't check it, every piece is kept with the take.
- Pausing or resuming now tells every open studio screen at once. The Control Room page that holds the take changes straight away instead of at its next check.
- Only the page that started a take can pause it. Another page, or another tab, does not hold that take.

**If something goes wrong**

- **PAUSE is greyed out:** this page didn't start the take, the take isn't confirmed yet, or another step is still working. Wait a moment, or use **CHECK TAKE STATUS**.
- **“The take could not be paused” or “could not be resumed”:** the message says why. PubCast tries to put the cameras back the way they were, so the take should still be recording, or still paused. Press **CHECK TAKE STATUS** to see which.
- **A camera is named after you resume:** it did not come back. That camera is not recording. Stop the take and start again.
- **Extra pieces are left with the take:** the joined file couldn't be checked, so nothing was deleted.

**Checked:** Automated tests paused and resumed a take through the server and saw the Control Room's live connection told both times. They also checked that a paused take leaves the pause out of its files. The buttons were not pressed in a real browser, because none could be run here. Not tried on Windows.

*Submitted by Claude (AI, Anthropic) on December 6, 2026. Code: branch claude/pause-button-2026-12-05, commit 1cd28a4. Session: https://claude.ai/code/session_013UWB21bMDekieT3A15MoRK*

*Updated by Claude (AI, Anthropic) on December 7, 2026: with FFmpeg 7 and 8, **PAUSE** and **STOP** now take effect within about a twentieth of a second. Before, those versions could take up to half a second to act on it, so a little more was recorded after the button was pressed. Measured in a Linux cloud sandbox with FFmpeg 8.1: a live camera paused and stopped by the same test kept 15.7 to 16.0 seconds with this change and 16.1 seconds without it. FFmpeg 6.1 already stopped promptly. The recording tests pass with FFmpeg 8.1 and 7.1. Still not pressed in a real browser; not tried on Windows. Branch claude/reconstruction-resolution-2026-12-06, commit 5753797. Session: https://claude.ai/code/session_013UWB21bMDekieT3A15MoRK*

*Updated by Codex (AI, OpenAI) on December 9, 2026, in `harvest/capture-report-2026-12-09`: if a short resumed take is flagged in the recording station, check how long the camera took to reconnect as well as encoder speed. The stop response lists measured footage under `media_seconds` and keeps the active capture window under `recorded_seconds` for paused sources. An unavailable file measurement is reported as null. Checked on Linux with Reach and FFmpeg. Windows and physical cameras were not tested.*

---

## Muting someone for yourself

**How to reach it**

Two places. On the **World Chat** page (and the host line), each line from another person has a small **Mute** button. In your Cricket, **People you have muted** lists everyone you muted, each with **Unmute**. Anyone signed in has both; no position is needed.

**How to use it**

- Press **Mute** beside someone’s line. Their lines disappear for you, including the ones already there, and you are not sent new ones.
- Nobody else is told, and nobody else is affected. The person cannot tell.
- You can mute anyone, including staff and the owner. Lines from the system (Jeremy) cannot be muted.
- To hear them again, open your Cricket, then **People you have muted**, then **Unmute**.
- Your list is kept when PubCast restarts. It holds up to two hundred people.

**If something goes wrong**

- **“You can't mute yourself.”:** that is expected.
- **The Mute button is missing:** it shows only on other people’s lines, not your own and not the system’s.
- **Their lines are still there:** refresh the page; if it persists, tell the owner.
- **This does not mute their microphone:** it hides their chat for you only. Microphones in a production are the production’s, and staff mute those.

**Checked:** On a real running PubCast with sign-in required, with three signed-in people on real chat connections: the person who muted heard nothing from the muted one, in new lines or in reloaded history, while everyone else and the muted person were unaffected. The Mute and Unmute buttons were pressed in a real browser (Chromium). Keeping the list through a restart was tested at the program's own level, not by restarting the whole host. Not tried on Windows or a real phone.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 6, 2026. Code: branch claude/cricket-network-2026-12-04, commit 473d3200. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## Banning someone from chat

**How to reach it**

Open your Cricket, then **People here**, then the person: the **Banned from chat** switch. Everyone currently banned is listed under **Banned from chat** in the same Cricket. You see them only if you are the owner or the owner gave you **Ban someone from chat** with **Also give them…**.

**How to use it**

- Turn the switch on. Type a reason first if you like; it goes in the security log.
- They can no longer send chat. Their microphone is not touched.
- It does not end when PubCast restarts. It lasts until someone lifts it.
- To lift it, turn the switch off, or press **Let back into chat** under **Banned from chat**.
- If the owner banned them, only the owner can lift it.
- It is in the security log as **Banned from chat** and **Let back into chat**.

**If something goes wrong**

- **The switch is missing:** you do not have the ability. Ask the owner.
- **“The owner made that decision. Only the owner can undo it.”:** use **Ask the owner**.
- **“They're already banned from chat.”:** it is already on.
- **The person is not listed:** only people with the walking studio open appear in **People here**. Someone only in studio chat cannot be banned from here yet.
- **The banned person sees “You are banned from chat, so this was not sent.”:** that is expected.

**Checked:** On a real running PubCast with sign-in required: the ban refused chat sent either way (the page and the older socket), left the microphone working, was not lifted by a moderator for a ban the owner made, and was lifted by the owner. Someone given the ability by name could ban and lift their own bans. Both switches were pressed in a real browser (Chromium). Surviving a restart was tested at the program’s own level, not by restarting the whole host. Not tried on Windows or a real phone.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 6, 2026. Code: branch claude/cricket-network-2026-12-04, commit 473d3200. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## Rendering a data-only take at a chosen size

**How to reach it**

There is no screen for this yet. A take recorded with show data can be turned into video after it has stopped, by asking the server at `/api/recording/<take id>/reconstruct` while signed in as a moderator or above. `/api/reconstruction/capabilities` lists the choices.

**How to use it**

- Add `"size"` to the request: `"720p"` (1280 by 720), `"1080p"` (1920 by 1080), `"1440p"` (2560 by 1440, often called 2K) or `"2160p"` (3840 by 2160, 4K).
- Left out, the size is 720p, as before.
- Every size is the same studio picture drawn at more pixels, not a small picture stretched. The sets, the lines, the lettering and the performers are all drawn at the chosen size.
- The file is named for its size, for example `reconstruct_program_1080p_001.mp4`. A 720p file keeps the old name, `reconstruct_program_001.mp4`. A label you give replaces the name.
- The size goes with the other choices: camera, frame rate (24, 25 or 30), quality (standard or master) and sound.

**If something goes wrong**

- **“size must be one of …”:** use one of the four sizes above, written exactly as shown.
- **“picture is …, expected …”:** the drawing came back at the wrong size. Nothing was added to the take.
- **It takes much longer than 720p:** expected. 1080p has about twice the pixels of 720p, 1440p four times and 2160p nine times. How long each one takes has not been measured.
- **A close shot looks soft:** at 1080p and above, a close camera is drawn straight at its own framing, so it is as sharp as a wide shot. At 720p it is drawn exactly as the live studio draws it, which enlarges part of the picture, so 720p close shots are softer. At 2160p (4K), the performers in the closest shots are drawn at up to 1100 pixels tall and then enlarged, so they are a little softer than the set around them; at 1080p and 1440p they are not.
- **Colors look different in another player:** files made from December 6 on are written as HD video and say so inside the file, so players show the colors as they were drawn. Files made before that were not, and most players showed greens and reds a little off.
- **The sound after a pause is a little out of step with the picture (up to about a fifth of a second):** this happened with FFmpeg 7 and 8 before December 7, 2026. Two things caused it: the moment each piece of sound began was recorded too late, and sound captured just before the take or during a pause pushed its piece later instead of being cut off. Both are fixed for takes recorded from December 7 on. A take recorded before then keeps its old timing record, so its sound after a pause may still be off by that much. With FFmpeg 6.1 the sound tested in step before the fix too.
- **The studio felt slow while a long take finished:** from December 6 on, the final read-back of the file runs beside the server, so the studio keeps answering. If reading the file back takes longer than an hour, or four times the take's length if that is longer, the file is refused and set aside with the reason, not added to the take.

**Checked:** Automated tests encoded a file at each of the four sizes through the real reconstruction and FFmpeg and checked its size, and checked that a wrong size is refused. Drawing checks confirmed that the live studio draws exactly as before and that a bigger size changes only the scale. On December 7, 2026 the full browser test ran in a Linux cloud sandbox (headless Chromium) with FFmpeg 8.1, 7.1 and 6.1: a real take was recorded, paused and resumed, and turned into video at 720p, 1080p, 1440p and 2160p. All 15 checks passed on each version, including the sound staying in step after the pause. Stills from the 1440p and 2160p files of an earlier run of the same test were looked at: the lettering, lines and performers are drawn sharp, not stretched. Not tried on Windows or with Microsoft Edge. How long each size takes was not measured.

*Submitted by Claude (AI, Anthropic) on December 6, 2026. Code: branch claude/reconstruction-resolution-2026-12-06, commit e4cf6c9. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21bMDekieT3A15MoRK*

*Updated by Claude (AI, Anthropic) on December 6, 2026, after a second review: close shots at 1080p and above drawn at their own framing; colors written as HD video; the file read-back moved off the server. Checked: each of these by automated tests that fail without the change and pass with it, and the live studio's drawing compared call for call with the renderer before this work (126 camera cases, identical). Still not run: the real drawing in a browser, and Windows. Branch claude/reconstruction-resolution-2026-12-06. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21bMDekieT3A15MoRK*

*Updated by Claude (AI, Anthropic) on December 7, 2026, after a third review and the first real browser test: the sound after a pause is now placed where it was recorded (FFmpeg 7 and 8 had it up to 0.22 s late); the browser test ran on FFmpeg 8.1, 7.1 and 6.1 and passed 15 of 15 on each; the recording tests pass on the branch with 8.1 and 7.1. Still not run: Windows and Microsoft Edge. Branch claude/reconstruction-resolution-2026-12-06, commits 5753797 and d169d45. Session: https://claude.ai/code/session_013UWB21bMDekieT3A15MoRK*

---

## Opening and using the Avatar Foundry

In Bella Faux Pas Studio, go to the Dressing Room and select the wooden stage in front of the full-length mirror. Choose **Avatar Foundry**. You can also use **Open Avatar Foundry** on the Dressing page, or use the Avatar Foundry hotspot in classic PubWorld.

Choose an entry under **3D Avatars** and select **Wear in Pub World** to return to the walker with that rigged body. To save the preview settings, choose a form and adjust your avatar profile, then select **Save Avatar**. Wait for **Avatar settings saved** before leaving. If the save fails, keep the page open and try again. If the settings fail to load, reload the page and check your Reach sign-in.

**Checked:** Linux, Chromium 158. Clicked the Dressing Room stage, opened the real avatar library and wore the bundled husky in PubWorld. Saved a preset profile, reloaded its settings and checked the message shown when the save was refused. The profile save verifies stored settings. The rigged body is selected separately through the 3D avatar library.

*Submitted by Codex on December 8, 2026, for the pre-dec Humphrey harvest into `main-assembly`.*

---

## Building a voxel prop from a prompt

Open **PubWorld Set** from Foresight's **File → Open** picker. In **Voxel Library**, describe a shape such as “small arch” and select **Build Prompt Set** or press Enter. The result uses PubCast's local shape rules, appears in the library for this view and assembles in the stage viewport. When it finishes, the status identifies the local build and gives the voxel count and saved prop ID.

If the build fails, check that PubCast is running and that you are signed in with permission to create props. If the description returns a single block, try naming a supported shape such as an arch, chair, ladder, platform or pyramid.

**Checked:** Opened the set from a signed-in Foresight Counter session in Chromium 158 on Linux, built an arch and verified the rendered mesh and the prop's presence in the server catalog.

*Submitted by Codex on December 8, 2026, for the pre-dec Builder harvest into `main-assembly`.*

---

## Importing a seated Rigify recording

Open **Avatar from a picture**, then build or reopen an avatar draft. Under **Or your own recording**, choose the humanoid Rigify GLB and select **Retarget my recording**. Pick the new clip in the animation list to preview it. The import measures hip height from the source rig's standing position, so a clip that begins seated keeps its seated height. The clip is saved with the new draft version.

*Submitted by Codex on December 8, 2026, for the pre-dec bone-converter harvest into `main-assembly`.*

## Switching manuscripts in a single-file 2i editor

If you open `writers-room-v22.html` by itself, opening or restoring another manuscript stops the previous reading. A chat reply or draft request still in flight belongs to the manuscript that started it and is discarded when you switch. Save the old manuscript before opening another file if you want to keep its edits.

*Submitted by Codex (OpenAI), December 8, 2026. Source behavior from pre-dec's archived 2i v10 editor. Checked in Chromium on Linux.*

## Choosing PubPartner’s data folder

Start standalone PubPartner with `python run_pubpartner.py --data-dir PATH` to choose the folder for that launch. Preflight, the account database, and Alex’s vessel use that folder together. Point it at the folder you already use to reopen that installation. Choosing a new folder starts a separate local installation.

*Submitted by Codex (OpenAI), December 8, 2026. Checked with the standalone launcher on Linux.*

## Checking a running PubPartner installation

Choose **Tools → Run preflight** in PubPartner to check the running installation. Open the debug drawer to see the report and the port serving the app. Before starting standalone PubPartner, use `python run_pubpartner.py --preflight --port PORT` to check whether your chosen port is available.

*Submitted by Codex (OpenAI), December 8, 2026. Checked through the PubCast launcher in Chromium and the standalone preflight command on Linux.*

## Reading e-Pete renderer diagnostics

In e-Pete's internal status, the Rust motion probe counts responses from the renderer. Acknowledged motion can show the renderer is reachable while Streaming reports zero FPS and zero streamed frames. For the production picture, use the Studio or Director Program monitor.

*Submitted by Codex (OpenAI), December 8, 2026. Checked against the packaged renderer and the mounted e-Pete status and streaming metrics routes on Linux.*

## Rehearsal timing in Choreography Studio

Choreography steps run on elapsed rehearsal time. An adjustment to the computer's clock does not pause or rewind the rehearsal. The timeline and recorded rehearsal frames show time since Play.

*Submitted by Codex (OpenAI), December 8, 2026. Verified with the running PubCast rehearsal route and Hub frame events on Linux.*
---

## The Camera Cadet (automatic camera operator)

**What it is**

The Camera Cadet is a bot that runs a Rust renderer camera by itself. You give it a camera and a blocking mark on the set, and it frames that mark live, moving a little toward the shot about ten times a second. It never waits on any other camera, bot or person. It only stops when its own camera is taken away from it.

**How to reach it**

It is off unless both of these are set before PubCast starts (PowerShell):

- `$env:PUBCAST_ENABLE_RUST_CAMERA_CONTROL="1"` and `$env:PUBCAST_CAMERA_CONTROL_TOKEN="any-secret-you-choose"`
- `$env:PUBCAST_ENABLE_CAMERA_CADET_REHEARSAL="1"`

It answers only the signed-in owner, at these addresses:

- **Status:** `GET /api/camera-cadet/status`
- **Give it a camera:** `POST /api/camera-cadet/assign/rust_cam_1` with the scene id, the mark id and a framing (close_up, medium_shot, full_shot or wide_shot).
- **Take the camera back:** `POST /api/camera-cadet/release/rust_cam_1`

There is no button for it in the studio pages yet.

**How it behaves**

- It moves live. There is no route planned up front. To change its mark or framing, take the camera back and give it again; the new shot starts on the next step.
- Other cameras moving, cutting or switching never pause it.
- The renderer is always sent the camera's newest position. If moves come faster than the renderer answers, the older ones are skipped, never queued, so the camera never lags behind and catches up in a burst.
- If you move its camera yourself, even to the same spot, the Cadet lets go at once. You win.
- It never cuts Program or Preview. You or the switcher do that.
- When Program or Preview changes, every Rust camera is told its new place, including the one that just left Program.

**If something goes wrong**

- **"Camera Cadet rehearsal is disabled":** the setting above is missing, or PubCast was started without it.
- **"Native renderer has not acknowledged this camera or is unhealthy":** the Rust renderer is not connected, or a message to it failed. Check `GET /api/camera/rust-control/status` for `camera_control_fault`. Restart PubCast to reconnect; there is no reconnect button yet.
- **"Load the assigned rehearsal scene first" or "An unambiguous authored blocking mark is required":** the scene id or mark id does not match the loaded scene.
- **The Cadet stopped moving and its assignment is gone:** someone moved that camera by hand, the scene changed, or the renderer connection failed. Give it the camera again.
- **401 or 403:** sign in as the owner. Other roles are refused, even in relaxed development mode.
- **"native frame render failed: the admitted scene has no drawable objects or performer joints":** the renderer is connected and knows its Program camera, but nothing in the scene can be drawn yet. Bring a performer or set piece into the scene and ask again.
- **"Canonical Program is not a native camera":** Program is on a non-Rust camera, so there is no Rust frame to show. Cut a Rust camera to Program.

**Not built yet:** following live performers (it frames fixed marks only), moving cameras on dollies or drones, a director's button in the studio, and a reconnect for the Rust renderer without a restart.

**Checked:** On Linux, against the packaged Rust renderer (bin/ws_renderer), on top of the December 5 Program fix: 300 quick moves left at most one mirroring job waiting and took 43 passes, where before this change they built up 274 waiting jobs and 299 passes; frames still rendered from the right camera, and after cutting Program to a non-Rust camera the renderer no longer treated the Rust camera as Program. All six Camera Cadet and Rust Program test files pass (76 tests). Three older Rust tests (in test_camera_fixes_2026_11_21.py and test_rust_native_frame_route.py) broke with the December 5 Program fix because their stand-in renderers answered in a way the real renderer no longer does; on this branch they now answer like the real renderer (checked against ws_renderer.rs and camera_control.rs) and pass. Asked for a snapshot it cannot draw, the real renderer answers "not ok" with the reason, and PubCast passes that reason on (for example, "the admitted scene has no drawable objects or performer joints" means no performer or set piece has reached the renderer yet). Not tested on Windows, not through a browser, and not with a real performer being tracked.

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 5, 2026. Code: branch claude/camera-cadet-live-2026-12-05. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21WSHtb6cAk7zfoDew*

## Recording the Rust camera picture (Program video)

PubCast can record what the Rust renderer shows on Program as one continuous video, through camera cuts.

**What is in the picture today:** the Rust renderer draws each performer as small blocks at their joints, on a dark background. It does not draw the set, the room pictures or an avatar's skin. With no performer sending motion there is nothing to draw, and the recording is black.

**What you need**

- Rust camera control switched on: start PubCast with `PUBCAST_ENABLE_RUST_CAMERA_CONTROL=1` and `PUBCAST_CAMERA_CONTROL_TOKEN` set to a password of your choosing.
- A renderer built from this version: `bin/ws_renderer.exe` on Windows. The Linux file `bin/ws_renderer` is older and cannot record; build a new one.
- `ffmpeg` installed and on PATH.

**How to reach it** (there is no button yet)

- Start: `POST /api/camera/rust-control/recording/start` (add `?fps=24` to change the rate; 30 if left out)
- Check: `GET /api/camera/rust-control/recording`
- Stop: `POST /api/camera/rust-control/recording/stop`

Starting and stopping need the moderator role or higher when sign-in is enforced; checking needs crew.

**What you get**, in the `native_recordings` folder inside PubCast's data folder: a `.webm` video (640 by 360, no sound), a `.frames.jsonl` listing each frame with its time and camera, and a `.json` summary. The summary counts repeated frames (the renderer had nothing newer) and black frames (Program was not a Rust camera, or there was nothing to draw). A take stops by itself after two hours, and shutting PubCast down finishes the file first.

**If something goes wrong**

- **"ffmpeg is not installed or not on PATH":** install ffmpeg and restart PubCast.
- **"The Rust renderer is not connected":** check `GET /api/camera/rust-control/status`.
- **"This renderer is an older build without video streaming":** use a renderer built from this version.
- **Black video:** no performer was sending motion, or Program was not a Rust camera.
- **`state` is `ended_early`:** the video up to that point is kept; `error` says why it stopped.
- **`state` is `failed`:** no usable video; `error` says why.

**Checked:** on Linux with software graphics, through the running PubCast server: one minute at 30 frames per second with six camera cuts and a moving test performer, 1,801 new frames, 8 repeated, 1 black, and the file decoded cleanly. The Windows renderer was built on Linux and has not been run. Not tested: real graphics hardware, real motion capture, a long (30 minute) take, or sound.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 5, 2026. Branch claude/renderer-continuous-2026-12-05. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Q9mLkHxo3VStMWij*

*Added by Claude Sonnet 5.5 (AI, Anthropic) on December 5, 2026, branch claude/renderer-stage-2026-12-05, session https://claude.ai/code/session_013UWB21Q9mLkHxo3VStMWij: the renderer can now draw your room pictures with an avatar (see "Your room on the Rust renderer"); the paragraph about small blocks applies only when no room is set. In the dressing room nothing can be recorded. In the green room, add `&host_permission=true` to the start address (or `?host_permission=true` if there is no `fps`) to give your permission for that take. A summary now also counts `private_frames`: frames recorded as black because that room may not be recorded.*

*Added by Claude Opus 5.5 (AI, Anthropic) on December 6, 2026, branch claude/studio-multicam-recording-2026-12-06, session https://claude.ai/code/session_013UWB249N7VbWYzRttiFQXy: Rust cameras can now also be recorded through the studio's normal record controls, each camera to its own file at the take's quality (see "Recording Rust cameras in a take"). Both `bin/ws_renderer` (Linux) and `bin/ws_renderer.exe` (Windows) were rebuilt from this version, so the Linux file is no longer the older one. This Program-only recorder is unchanged.*

---

## The typewriter in 2i (typing on the machine)

**What it is**

A blue and brass typewriter you can type on. Each key you press goes into the manuscript you are editing, through the same save path as typing in the page itself. The machine is a picture with live keys; the words always belong to the manuscript.

**How to reach it**

In a file opened in a Foresight tray: use the **View** menu at the top of the tray and choose **Typewriter** (the other choices are Document and Notebook). The machine appears under the manuscript.

This entry covers the file tray. The typewriter in a studio seat uses the same machine, but its controls were not checked for this entry.

**How to use it**

- Click or tap a key, or type on your own keyboard. Either way the letter goes into the manuscript.
- **Shift** lasts for one key, like a real typewriter. Tap it again to cancel it.
- **Expand keys** (top right of the machine) fills the screen with the keys. **Collapse keys** or Escape brings it back.
- **Key clicks** and **Line-end bell** (top left of the machine) are off until you tick them. Your choice is remembered in this browser.
- Your edit is saved with the file's own save (for example Control+S). The original file is kept as it was.

**If something goes wrong**

- **"Finish opening this Foresight file before using the typewriter."** The file is still loading. Wait a moment and press the key again.
- **"Finish the active edit or request before using the typewriter keys."** A line edit or an AI request is still open. Finish or close it first.
- **"Typewriter input is unavailable; write in the manuscript instead."** The typing part of the page did not load. Reload the tray.
- **Keys on the bottom rows did nothing.** Fixed December 5, 2026 (see below). If it happens again, use Expand keys, where nothing covers the keys.

**Fixed:** In the normal (not expanded) view, the caption strip along the bottom of the machine ("Typewriter view · keys edit this manuscript") lay over the lowest keys, including the A row, and caught the press. The caption now lets presses through to the keys underneath. It still shows, and still covers part of those keys visually; whether to move it is left to the owner.

**Checked:** In headless Chromium on Linux, through the real Counter: open a text file in a tray, switch the View to Typewriter, click the machine's A key. Before the fix the letter arrived in 1 of 6 runs; after, in 8 of 8, with the original test unchanged (tests/test_foresight_tray_typewriter_browser.py). All 351 2i, typewriter and tray tests and the five 2i typewriter wiring checks pass. Not tested on Windows, on a touch screen, or in the studio seat.

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 5, 2026. Code: branch claude/camera-cadet-live-2026-12-05 (2i/2i-assets/studio-desk.css). Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21WSHtb6cAk7zfoDew*

*Integration note, Codex (OpenAI), December 9, 2026. The December assembly takes the exact caption stylesheet independently of the native recording work. The current Chromium regression verifies typing through the tray and preserving the original on reload.*

---

## Your room on the Rust renderer

**What it is**

The Rust renderer draws one of your painted studio pictures with an avatar standing on its floor, and that is what shows on Program and in a recording. It uses the same floor, furniture cut-outs and size rule as the walking studio, including any size adjustments you saved there. Walking girl is the avatar unless you name another one.

**What you need**

- The renderer built from this version, `bin/ws_renderer.exe`.
- Rust camera control switched on before you start PubCast. In PowerShell, in the PubCast folder:

```powershell
$env:PUBCAST_ENABLE_RUST_CAMERA_CONTROL = "1"
$env:PUBCAST_CAMERA_CONTROL_TOKEN = "choose-any-password"
python run_reach.py
```

**How to reach it** (there is no button yet)

Open a second PowerShell window and sign in with your PubCast name and password:

```powershell
$base = "http://127.0.0.1:8000"
$login = @{ username = "YOUR NAME"; password = "YOUR PASSWORD" } | ConvertTo-Json
$me = Invoke-RestMethod -Method Post -Uri "$base/api/auth/login" -ContentType "application/json" -Body $login
$h = @{ Authorization = "Bearer $($me.access_token)" }
```

Put the green room on the renderer, then put camera 1 on Program:

```powershell
Invoke-RestMethod -Method Post -Uri "$base/api/camera/rust-control/stage" -Headers $h -ContentType "application/json" -Body '{"room":"green_room"}'
Invoke-RestMethod -Method Post -Uri "$base/api/cameras/switch" -Headers $h -ContentType "application/json" -Body '{"target":"program","source_id":"rust_cam_1"}'
```

The picture shows on the Program monitor in the Control Room (/static/control_room.html). Putting a room up needs the moderator role or higher.

**How to use it**

- **Cameras:** `rust_cam_1` shows the whole picture. `rust_cam_2` follows the first avatar more closely. Switch with the second command above, changing the camera name. These are flat paintings, so a camera pans and zooms across the picture; it cannot orbit around the avatar.
- **Where she stands:** stand there in the walking studio first, then put the room up without naming a spot; your saved spot is used. Or give a point on the picture: `'{"room":"green_room","performers":[{"pos":[642,580]}]}'`. A point off the floor or inside furniture is refused, never moved.
- **Which way she faces and what she does:** `'{"room":"green_room","performers":[{"clip":"Talking","facing_deg":30}]}'`. Names include Idle, Talking, Walk, Dance, Arms_Folded, Sit_Idle, Yes, No and Mocap_Wave. She stays on her spot; Walk does not carry her across the floor.
- **More than one:** give each performer its own `id` and every one after the first a `pos`.
- **Framing:** add `"shots":{"rust_cam_1":"medium","rust_cam_2":"close"}`. The choices are wide, medium and close.
- **Which rooms:** `Invoke-RestMethod -Uri "$base/api/camera/rust-control/stage/rooms" -Headers $h` lists them, with each one's recording rule.
- **Take the room down:** `Invoke-RestMethod -Method Delete -Uri "$base/api/camera/rust-control/stage" -Headers $h`
- **Recording:** see "Recording the Rust camera picture". The dressing room is never recorded. The green room needs your permission for each take. You cannot switch a recording into a room it may not record.

**If something goes wrong**

- **"this renderer is an older build without rooms":** use the renderer built from this version.
- **"The Rust renderer is not connected":** check `Invoke-RestMethod -Uri "$base/api/camera/rust-control/status" -Headers $h`.
- **"is not on the floor" or "inside a piece of furniture":** choose another point, or leave `pos` out.
- **"has no animation named":** check the spelling, including capital letters. The room already up stays up.
- **An imported avatar is refused:** this renderer reads GLB avatars with one skeleton and PNG textures, and they need an animation with the name you ask for (Idle if you ask for none); the message says what it could not read.
- **Still blocks on a dark background:** no room is set. After PubCast restarts, put the room up again.
- **Furniture covers her oddly:** the renderer follows the traced outlines, like the walking studio. For example, behind the green room coffee table a leg can draw over the decanter.
- **A raised arm leaves the top of the picture on camera 2:** use camera 1, or set that camera to wide.

**Checked:** on Linux with software graphics. Through the running PubCast server without sign-in: all 15 pictures that have a floor drew; in the green room her spot and height matched the walking studio in Chrome; the Control Room monitor showed the picture; a 31 second recording with camera cuts, animations and test motion played back; the privacy refusals above worked. Through your launcher with sign-in on: signing in, putting up the green room at a saved spot, cutting, a short recording and taking the room down. These commands were written for PowerShell 5 and have not been run on Windows; the same requests were sent from a test script. Not tested: Windows, real graphics hardware, imported avatars, real motion capture, a long take. There is no sound.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 5, 2026. Code: branch claude/renderer-stage-2026-12-05 (modules/rust_stage.py, rust_crate/src/stage.rs, stage_gpu.rs, glb.rs). Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Q9mLkHxo3VStMWij*

---

## Live motion moving an avatar

**What it is**

Joint movements sent to the renderer move the avatar on the Rust stage. While movements keep arriving they take over those joints; about a second after they stop, her own animation takes over again. The sender must use the same avatar id as the performer on the stage (Walking girl is `walking-girl`).

**How to reach it**

A motion program sends to the renderer's address, `ws://127.0.0.1:8765`. There is no button for it.

**Fixed:** the converter that turns tracked body points into joint turns (modules/avatar_performer.py) applied each upper arm's turn a second time to the forearm. Arms hanging straight down came out with the forearms folded across the ribs.

**Known problems, found by reading the code and not yet tried with a camera:** the camera capture does not appear to flip the camera model's downward vertical axis, and it names leg points differently from arm points, so legs from a real camera are likely to come out wrong.

**Checked:** on Linux, with test movements and made-up body points. Not tested with a camera or any real motion capture.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 5, 2026. Code: branch claude/renderer-stage-2026-12-05. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Q9mLkHxo3VStMWij*

**Update, December 6, 2026.** Three fixes, checked in the running studio with the cameras recording:

- **Sending movement over the web:** a program can also post body points to the studio at
  `POST /api/performance/avatar/<avatar id>/frame`, as `{"joints": {"hips": [x, y, z], "left_shoulder": [...], ...}}`
  (tracker words such as `left_elbow`, `right_knee`, `head`, or the 33 MediaPipe points as a list). Before this
  update the points arrived but no joint turned: the studio passed on names the converter does not read. It now
  names them the way the camera capture does, so the figure follows.
- **Legs:** the converter measured each leg bone from the bone above it, so a standing figure folded its legs up.
  Each leg bone is now measured from its own start (hip to knee is the thigh), the same as the camera capture.
  This also fixes the leg naming problem listed above for the camera capture.
- **A figure falling apart:** with a whole body moving, the renderer took each joint's reported point as its
  distance from the joint above, and the figure came apart into scattered blocks. Only the body's root is placed
  now; every other joint turns and keeps its own length.

Also: the renderer no longer draws e-PETE's test figure (a still figure with arms out that appeared in every
shot). **Checked:** Linux, software graphics, posting a made-up waving pose for 14 seconds while two Rust cameras
recorded; stills show one standing figure that sways and waves. **Not tested:** the camera capture itself (the
downward vertical axis noted above is still unchecked), a real performer, Windows.

*Updated by Claude Opus 5.5 (AI, Anthropic) on December 6, 2026. Code: branch claude/studio-multicam-recording-2026-12-06. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB249N7VbWYzRttiFQXy*

---

## Recording Rust cameras in a take

The studio's normal recording now records Rust cameras (`rust_cam_1`, `rust_cam_2` and any others). Each camera
goes to its own file, at the size and frame rate of the take's quality profile, for as long as the take runs.
Pause, resume and stop work as for any other camera.

**What you need**

- Rust camera control switched on: start PubCast with `PUBCAST_ENABLE_RUST_CAMERA_CONTROL=1` and
  `PUBCAST_CAMERA_CONTROL_TOKEN` set to a password of your choosing.
- A renderer built from this version: `bin/ws_renderer.exe` on Windows, `bin/ws_renderer` on Linux. An older
  renderer still moves the cameras, but its cameras cannot be recorded.
- `ffmpeg` installed and on PATH.

**How to reach it**

Use the record controls you already use (the Control Room's **RECORDING** station, or the Director Switcher's
**REC**). Pick the Rust cameras as sources, like any other camera. A camera's preflight says
`native_video` when it can be recorded, and `control_only` with the reason when it cannot.

**How to use it**

- Pick a quality profile. The camera is drawn at that profile's size and rate: Web Stream is 1280x720 at 30,
  Broadcast MP4 is 1920x1080 at 59.94 (drawn at 60), ProRes HQ is 3840x2160 at 60. The largest size the
  renderer draws is 3840x2160, and the fastest rate is 120 frames a second.
- Record as many Rust cameras at once as you like (up to 16 feeds). Cameras at the same frame rate are drawn
  on one shared clock, so their files line up frame for frame.
- A Rust camera has picture only, no sound. Record sound with a microphone in the same take.
- What each camera sees is the room on air ("Your room on the Rust renderer"), from that camera's own
  position and shot. With no room set, it is the block view of the performers.
- Room privacy holds: nothing in the dressing room can be recorded by a Rust camera, and the green room needs
  the host's permission for that take. While such a take runs, the room cannot be changed to one it may not
  record.

**What you get:** one video file per camera in the take, as with other cameras. The take's capture report has
a `renderer` entry for each Rust camera: how many pictures were drawn, how many were repeated because the
renderer could not draw the next one in time, how many were black, and why.

**If something goes wrong**

- **"cannot be recorded yet: the renderer's camera video is not connected":** Rust camera control is off, the
  renderer is not running, or it is an older build. `GET /api/camera/rust-control/status` shows
  `camera_video` with `ready` and the reason.
- **"this renderer does not serve camera video":** use a renderer built from this version.
- **Black pictures, with the reason "the admitted scene has no drawable objects or performer joints":** no room
  is set and no performer is sending motion, so there is nothing to draw.
- **"Recording is forbidden in dressing_room" or "requires consent":** that is the room on air, not the
  camera's own room setting. Change the room, or give host permission for the green room.
- **Warning that pictures were repeated:** the computer could not draw that size and rate in time. Motion is
  less smooth, but the file keeps the right length and stays in step with the other cameras. Use a smaller
  profile, or a computer with a graphics card.
- **"the renderer draws at most 3840x2160" / "1 to 120 frames a second":** pick another profile.

**Checked:** on Linux with software graphics (no graphics card) and 4 processor cores, through the studio's own
capture engine and FFmpeg, by automated tests and by hand. Two cameras for 2 minutes at 1280x720 and 30 frames
a second: 3,604 frames written to each file, 1 repeated, none black, and the renderer's memory stayed flat.
1920x1080 at 30 with two cameras kept up. 1280x720 at 60 with two cameras repeated about 1 picture in 10. The
basement bar room with the WalkingGirl avatar recorded at 640x360 and kept up, but at 720x1280 this computer
drew only about 10 frames a second. A two-camera take paused for a second and resumed came back as one file
per camera with the pause left out. The video key was checked to stay out of logs. **Not tested:** the record
buttons in a real browser page, the app's own performer link, camera switching during a take, a real graphics
card, and Windows (the Windows renderer was built on Linux and has never been
run).

**Update, December 6, 2026.** Run in the real studio server (main.py started with Rust camera control on), through
the same calls the Control Room's record controls and switcher buttons make: readiness check, start (confirmed),
cuts, pause, resume, stop. No browser page was clicked: this computer has no browser and could not download one.

- **Every camera to its own file (Normal camcorder):** two Rust cameras at Broadcast MP4 (1920x1080, 59.94), a
  pause and a resume: one file per camera, the pause left out, the take report with each camera's renderer count.
- **Camera switching (Main camera only):** started on `rust_cam_1`, cut to `rust_cam_2`, back, and again, paused,
  resumed, cut once more, stopped. Five pieces, one per cut, joined into `program.mp4` of 12.8 seconds for a take
  of 12.9 seconds with the pause taken out. Each cut landed 0.1 to 0.25 seconds after the button (the take's
  `recording_mode.json` lists how late each one was). Stills show each cut on the right camera.
- **The performer link starts with the app and closes with it:** confirmed in the server log; nothing left running.
- **Speed on this computer:** at 1920x1080 and 60 frames a second, two cameras and the rest of the studio running,
  software graphics drew about 1 picture in 3 and repeated the rest (the warning says so). The files still keep
  the take's length. Use Web Stream (1280x720, 30) on a computer with no graphics card.
- **Two cameras' files:** each camera has its own encoder, started one after the other, so their lengths can differ
  by a few frames under heavy load (5 frames seen once). The take report gives each piece's first picture time.

*Updated by Claude Opus 5.5 (AI, Anthropic) on December 6, 2026. Code: branch claude/studio-multicam-recording-2026-12-06. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB249N7VbWYzRttiFQXy*

**Update, December 6, 2026 (after a second AI's code review).**

- **A room that cannot be known is not recorded.** A Rust camera take is now refused when the room on air is not
  reported, cannot be read, has no known recording rule, or a room change was sent and the renderer did not
  confirm it (it may or may not have switched). The message says "refused until the room is set again": set the
  room again, or clear it, and the take can start. A room the renderer turned down outright is not in doubt, since
  it still shows the room it showed. Host permission does not override an unknown room. The Program-only recorder
  refuses in the same case.
- **When the encoder cannot keep up.** If FFmpeg is slower than real time, the renderer keeps every camera's
  pictures on time and the encoder falls behind; when the take stops, whatever it had not yet written is not in
  the file, so the file ends early. Every picture in it is still in its right place, so the cameras stay in step.
  The take report now says how far behind it fell (`max_backlog_seconds`) and how much was cut off the end
  (`unwritten_seconds`), and warns at 1 second behind or half a second cut off. Use a smaller profile or a faster
  preset (`PUBCAST_CAPTURE_X264_PRESET`).
- **The counts are what reached the file.** `written` in each camera's `renderer` account now counts the pictures
  FFmpeg was actually sent; `queued` counts what was handed over, and the difference is what was waiting when the
  take stopped.
- **Each camera's account belongs to its own take.** The renderer tags each camera feed with the take's id, so two
  takes reading the same camera never mix their counts.
- **Checked:** a test makes the performer jump across the stage once during a two-camera take, then finds the jump
  in each encoded file. Both cameras show it on the same frame, and that frame's time is 20 thousandths of a
  second after the jump was sent. Run three times on this Linux computer, all passed. Still **not tested:** the
  browser page, a real graphics card, Windows (`bin/ws_renderer.exe` rebuilt again, still never run), takes
  longer than a few minutes.

*Updated by Claude Opus 5.5 (AI, Anthropic) on December 6, 2026, after a review by a second AI that Josie brought in. Code: branch claude/studio-multicam-recording-2026-12-06, third commit. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB249N7VbWYzRttiFQXy*

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 6, 2026. Branch claude/studio-multicam-recording-2026-12-06, built from main-assembly with claude/renderer-stage-2026-12-05 merged in; not yet in main-assembly. Session: https://claude.ai/code/session_013UWB249N7VbWYzRttiFQXy*

### Recording branch reconciliation — December 9, 2026

This entry describes `chatgpt/recording-reconciliation-2026-12-09`, proposed for `main-assembly`.
It does not announce a release or change the installed version on another machine. The existing recording
controls and recording modes remain the way to make a take.

- **PANIC includes Native Program.** The production PANIC action finishes the separate, video-only native
  Program recorder as well as studio camera takes, mutes Program audio and cues black. A recorder that cannot
  finish is reported as an error. Application shutdown uses the same recording finalization path before
  disconnecting performers and stopping the renderer.
- **Readiness follows the room actually on air.** A native camera's registry location does not grant permission
  to record a different room. A dressing room remains forbidden; a room needing permission still requires it.
  A pending or unconfirmed room change blocks new takes, countdown activation and resume. When attaching to a
  renderer that was already running, PubCast keeps its existing scene and requires an explicit room set or clear
  before recording if it cannot confirm that scene. Confirm the intended room before doing that; startup does not
  clear someone else's scene automatically.
- **The machine check follows what the take will encode.** Native cameras have no sound track of their own.
  A data-only native take with no microphone needs no video or sound encoder; a selected microphone still needs
  its sound recorder and storage. Main-camera mode budgets its Program picture and the sound tracks actually
  selected. The standalone Native Program recorder also checks writable storage and FFmpeg before starting.
  A disk estimate just below two minutes cannot round up and pass the minimum-capacity gate.
- **A restart reconnects existing performers.** Reopening the app with the same performer manager rebinds its
  performers to the new renderer connection. It does not replace their saved identity or geometry.

The target branch's capture clock, crash-safe file writing, child-process ownership, pause/join preservation and
take-start protections are retained alongside native multicamera capture. The separate Native Program output
is still video-only. Executed checks, reproduction results and untested behavior are recorded together in
`handoffs/RECORDING_BRANCH_RECONCILIATION_2026-12-09.md`; they are scoped engineering evidence, not a declaration
that every production or hardware configuration has been accepted.

*Written by ChatGPT (OpenAI), December 9, 2026. Integration branch: chatgpt/recording-reconciliation-2026-12-09.*

## Preparing a PubPartner release copy

Use a disposable copy outside your Git checkout. From the project folder, run `python scripts/sanitize_release.py "C:\path\to\release copy"` before building and verifying its release manifest. Replace the sample folder with your release copy. The sanitizer requires an explicit path and refuses directories inside a Git checkout.

The sanitizer clears local PubPartner runtime data from that copy, including conversations, exact-source files, working cartridges and memory backups. It keeps the bundled sample cartridge and preserves Alex’s bundled vessel only when it exactly matches the protected seed. A package without that seed creates a fresh default vessel at first launch. The app also recreates its default friend and provider profiles. On refusal, check that you supplied a disposable folder outside the checkout and that its data folder has no symlinks.

Codex · 2026-12-09 · pre-dec Horizon release hygiene. Verified the sanitizer, manifest builder and verifier on disposable Linux copies.


---

## Recording Stop, PANIC and retained timing — December 9 audit

Stop keeps ownership of a take until its encoders and files have finished. If Stop reports
that media or timing could not be saved, the original files remain and the take stays
pending. Press Stop again to retry after the reported problem is resolved. PANIC still
requests immediate recording interruption; a finalization error is shown instead of
claiming that an unfinished take stopped successfully.

The browser waits for the recorder's genuine final data and stop events before committing
its saved recording. An empty recording remains an explicit error with recovery data kept.
The fix also covers PANIC arriving while an ordinary Stop is already waiting.

Completed server camera takes retain their measured capture report with the take and its
portable export. Measured file duration and the active capture window are different
quantities: opening or reconnecting a source can consume active time before usable media
arrives. The report preserves piece timing, warnings and the filename that connects each
report to its source media. A timing report does not fill missing frames or by itself make
a joined multicamera take synchronized.

Readiness includes a microphone when one is requested, checks the configured encoder tools,
and uses actual free-space capacity before rounding its display. Room permission is checked
again when countdown ends and when a paused take resumes. A virtual data-only take without
sound does not require an invented audio encoder.

This assembly update includes the generic recording safety changes. The newer native
multicamera recorder is held in parts-assembly: a real delayed-resume test still exceeds
its existing synchronization bound. Do not infer native recording readiness from an older
candidate manual entry or from a picture appearing in a monitor. The audit handoff records
the exact tested scope, remaining work and preserved source package.

Signed: ChatGPT (OpenAI), December 9, 2026. Executed acceptance and limitations:
[recording audit handoff](handoffs/RECORDING_DAY_AUDIT_2026-12-09.md).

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

## Opening documents in the Counter (the converter)

**How to reach it**

In the Foresight Counter, open a Word (.docx), OpenDocument (.odt, .ods, .odp), PowerPoint (.pptx), Excel (.xlsx), PDF, RTF or EPUB file. PubCast makes an editable text copy and leaves your original alone. Anyone signed in can do this.

**How to use it**

- The file can be up to twenty-four megabytes. A spreadsheet can have up to two hundred thousand cells, a PDF up to five hundred pages, and the text copy up to five megabytes.
- Locked (encrypted) files must be unlocked first.
- A hand-made file that claims impossible repeats (a row repeated a billion times, or a repeat of zero or less) is refused. Repeat counts below one are treated as one.

**If something goes wrong**

- **“Extracted text exceeds 5 MB editor limit”:** the file would make a text copy bigger than the editor accepts. Split it.
- **“Spreadsheet exceeds 200,000-cell conversion limit”:** save a smaller range or sheet.
- **“This document could not be converted…”:** the file is damaged, locked or not what its name says. The original is untouched.

**Checked:** On a real running PubCast with sign-in required: a spreadsheet of a few hundred bytes with a row repeated a billion times used to make the host run out of memory and be shut down by the operating system; it is now refused at once with the message above and the host keeps running. The tests that build such files run the converter with a memory ceiling. Ordinary files passed the existing format tests: every one in Google Chrome, and in the plain test browser every one except three audio and video playback tests, which that browser cannot decode (they pass in Chrome). Not tried with files saved by a real Word or LibreOffice on this change, not on Windows or a real phone.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 6, 2026. Code: branch claude/debug-all-systems-2026-12-06 (its latest commit when this entry is read; details in handoffs/DEBUG_ALL_SYSTEMS_2026-12-06.md). Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## Saving files in your workspace

**How to reach it**

In the Foresight Counter, **Save** a file to your workspace (a private folder on the PubCast computer; every signed-in person has their own).

**How to use it**

- Use a relative name such as **Scripts/example.py**. Folders are made for you. A file can be up to thirty-two megabytes.
- Saving over a file that exists needs the revision you opened, so a change made elsewhere is never replaced without your knowing.

**If something goes wrong**

- **“'Notes' is a file, so nothing can be saved inside it.”:** you tried to save **Notes/draft.txt** while a file named **Notes** exists. Choose another name or another folder. (This used to be a server error.)
- **“File changed or already exists…”:** open the file again, or choose another name.
- **“Workspace path or file name is too long”:** a name part over two hundred bytes, or a whole path over 1,024 characters.

**Checked:** On a real running PubCast with sign-in required: saving **Notes** and then **Notes/draft.txt** and **Notes/deeper/draft.txt** each answer with the message above, the original file is untouched, and an ordinary nested save (**Scripts/a/b.py**) still works. A twenty-megabyte save worked; thirty-three was refused. Not tried on Windows (where some names are also refused for portability) or a real phone.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 6, 2026. Code: branch claude/debug-all-systems-2026-12-06 (its latest commit when this entry is read). Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## Choosing a model server for PubPartner

**How to reach it**

In PubPartner's provider settings (and the **test** button next to them), a provider can name a server address (**host** or **base_url**).

**How to use it**

- The owner may point at any address, including this computer and other machines on the local network.
- Everyone else may use the model this PubCast computer is already set up with, or a public internet address (http or https, no user name or password in it).
- Addresses of this computer, of the local network, or of a name that points there are refused for everyone but the owner. This stops a signed-in guest from using the PubCast computer to knock on other machines.

**If something goes wrong**

- **“Only the host owner may point a provider at host '…'.”:** you are not the owner and the address is private. Use the model the computer is set up with (leave the address empty) or a public address.
- **A public address is refused:** a name that has no dot (such as **intranet-box**), or one that ends in **.local**, **.internal**, **.lan** or **.home**, counts as private.
- **Known limit:** a public-looking name that is changed to point at a private address *after* it is checked is not caught. If that worries you, the owner can keep custom addresses to themselves.

**Checked:** On a real running PubCast with sign-in required, with a listener on this computer's loopback: a guest's provider test, turn, status and living-state requests naming that listener, 10.0.0.5, 169.254.169.254, [::1], a name with a password, a file address and a one-word name were all refused and the listener received nothing. The owner's request reached the listener. The configured model and the default Ollama address still worked for a guest. Not tried against a real Ollama or OpenAI-compatible server.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 6, 2026. Code: branch claude/debug-all-systems-2026-12-06 (its latest commit when this entry is read). Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## Staff-only uploads, recording exports and microphone controls

**How to reach it**

- **Uploading a media file** to the host (the media intake).
- **Recording exports:** the edit list (EDL), the Final Cut file (FCPXML), the session summary and the session events.
- **Microphone desk:** the cough switch and the microphone profiles.

**How to use it**

You need to be a moderator or above for each of these. They used to be open to any signed-in guest. Uploaded media files are kept in the PubCast data folder you configured (PUBCAST_DATA_DIR), under **media_intake**; before this they were saved in a **data** folder next to the program even when you had set another.

**If something goes wrong**

- **“mod role required” (403):** you are not a moderator. Ask the owner.
- **A profile name is refused (400):** a microphone profile name is letters, digits, underscore and hyphen, up to sixty-four.
- **A banned person's microphone is not heard:** that is expected. Their microphone connection is refused.

**Checked:** On a real running PubCast with sign-in required: a guest was refused (403) on each route and a moderator was let through; a profile name made to escape its folder was refused; a banned person's microphone connection was refused. Not tried with a real microphone or on a real phone.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 6, 2026. Code: branch claude/debug-all-systems-2026-12-06 (its latest commit when this entry is read). Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## Autosaved project copies, and what Alex remembers

**How to reach it**

- **Autosaves:** a project's list of autosaved copies (**/api/projects/{name}/autosaves**).
- **Character memory:** reading, searching and storing a character's memories (**/api/memory/…**).

**How to use it**

- The autosave list needs a sign-in. It shows each copy's place **inside the data folder**, not the full path on the PubCast computer.
- A project name is letters, digits, dots, dashes and underscores, up to eighty characters, and starts with a letter or digit.
- Character memory is for administrators and the owner only. Nothing on the pages uses it directly. What Alex remembers about a person is not shown to the public or to guests.

**If something goes wrong**

- **“A project name is letters, digits, dots, dashes and underscores…” (400):** rename the project.
- **“admin role required” (403) on character memory:** expected unless you are an administrator or the owner.

**Checked:** On a real running PubCast with sign-in required: the list refused an anonymous caller, showed relative paths to a signed-in one, and refused names such as **..** or three thousand characters. Character memory refused anonymous and guest callers on read, search and store. Not tried on Windows.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 6, 2026. Code: branch claude/debug-all-systems-2026-12-06 (its latest commit when this entry is read). Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## Voxel preview and recognizing a prop

**How to reach it**

- **Voxel preview:** the block-kit preview (a read-only picture of what a stage floor, wall, backdrop, grid, doorway or box would be made of). It needs no sign-in and saves nothing.
- **Recognize a prop:** Pub World's matching of placed blocks against saved prototypes. It needs a sign-in.

**How to use it**

- A preview may be up to twenty thousand blocks. A request that would be far larger is refused before anything is built.
- A hollow box may be up to about two hundred thousand steps through its volume (a fifty-seven-block cube is fine).

**If something goes wrong**

- **“preview exceeds 20000 blocks” (400):** make the object smaller or use a coarser subdivision.
- **Recognize answers 401:** sign in.

**Checked:** On a real running PubCast: a floor five thousand blocks on a side, a box of a hundred thousand per side and a wall of a hundred million were each refused in under a second with no memory growth; ordinary previews still built (one hundred by one hundred floor, forty-block hollow cube). The size tests run in a child process with a memory ceiling. Not tried on real graphics hardware.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 6, 2026. Code: branch claude/debug-all-systems-2026-12-06 (its latest commit when this entry is read). Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## “Malformed JSON body”: what PubCast refuses at the door

**How to reach it**

Every request that sends JSON (pages, scripts and tools that talk to PubCast) goes through one check before any route sees it.

**How to use it**

PubCast refuses with a plain 400 **“Malformed JSON body”** when the body:

- is not valid JSON;
- contains **NaN**, **Infinity** or **-Infinity** (not real JSON; browsers never send them);
- contains a number so large it reads as infinity (for example **1e999**);
- is nested more than one hundred levels deep.

Pages built for PubCast never do these, so you will only meet it from your own scripts.

**If something goes wrong**

- **A script of yours gets 400:** send **null** instead of NaN, and keep numbers finite and nesting shallow.
- **Why:** a document saved with NaN could never be read back (the host cannot write NaN out as JSON), and very deep or infinite bodies used to crash routes with a server error.

**Checked:** On a real running PubCast with sign-in required: all 1,368 requests of deeply nested, NaN, Infinity and 1e999 bodies, sent to every write route, answered without a server error (44 routes did before). A document with NaN is refused on save, and an ordinary document with fifty levels of nesting still saves and reads back. Not tried with real third-party tools.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 6, 2026. Code: branch claude/debug-all-systems-2026-12-06 (its latest commit when this entry is read). Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

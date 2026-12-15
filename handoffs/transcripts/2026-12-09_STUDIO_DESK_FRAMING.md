# Conversation record, December 8 to 9, 2026 (Claude, Anthropic)

This continues the December 8 session recorded in `2026-12-08_MANUAL_GEMMA_BRIDGE.md`, which lives on the Claude bridge branches. Josie's messages are quoted exactly. Claude's replies are summarized.

## Josie, December 8, 9:04 PM

"Right. So what would probably happen next is, because we'd be doing this with people's private AIs that are probably powered by GPT, now we have to incorporate Pub Partner. So we get the Chat GPT into Pubcast, we get Claude into Pubcast, the subscription owned by 2 of our guests. Yeah, right? So then they take out their Pub cartridge and ... Or is this whole thing done through Pub Partner?"

## Claude

Answered that it is both, in layers: the bridge is the door into PubCast, PubPartner is who walks through it, and the guest's own subscription does the thinking.

It laid out three ways to connect them:

- **Two connections side by side.** The guest's AI app connects to their own PubPartner and to the PubCast bridge separately. This was the recommendation.
- **Everything through PubPartner.** One install, but anyone who wants a plain AI in the room must install PubPartner first.
- **Uploading the cartridge to the host.** Ruled out, because a guest's private memories would end up on someone else's server.

It noted that PubPartner's connector already exists in `pubpartner/connector.py`, with one read-only tool, `pp_brief`.

It listed the gaps:

- The bridge does not read cartridges.
- Nothing from a visit is saved back to the guest's memory card, and MemoryGate's promote step still has no destination.
- The room does not show which company's AI is listening.

It asked whether to build the first option. No answer yet.

## Josie, December 9, 12:02 AM

She pasted Codex's report "Live webcam performance in the 2.5D Studio" for branch `chatgpt/studio-live-performer-2026-12-08` (commit `fdbe6d19`).

## Claude

Claude reviewed the branch and ran it:

- Its test passes.
- All four Studio rigs bind all twelve limbs.
- The real tracker on a full-length picture drives every limb correctly.

It found one problem: when the camera is framed like a desk, MediaPipe's guesses for the hidden legs pass the confidence check, so a leg kicks out. The suggested fix was to drive a limb only when both ends are inside the picture.

It also flagged what was untested:

- A performer turned sideways.
- The pinned MediaPipe version on newer Python.
- Remote operators and only one performer at a time.
- The report's own stated gaps.

## Josie, December 9, 12:10 AM

"Tell Claude:

"Fix desk framing on a branch based on Codex's fdbe6d1. Only drive a limb when both of its endpoints are inside the webcam image and meet the existing confidence threshold. Use the tracker's 2D image landmarks for that check. When an endpoint leaves the frame, stop applying that limb's tracked pose so the avatar's normal animation takes over. Keep tracking the face and any limbs still in view.

"Test it in the real Studio by going from full body to desk framing and back during one take. The legs should stop following the tracker when cropped and resume when visible again. Then turn sideways and raise one arm at a time. If the wrong arm moves or twists, report that separately. Keep the desk-framing fix in its own commit.""

## Claude

Built and tested the fix on `claude/studio-desk-framing-2026-12-09`. Details, evidence and the separate sideways report are in `handoffs/STUDIO_DESK_FRAMING_2026-12-09.md`.

# Meaning before action • December 20, 2026 • Codex

## Owner's words from the conversation

> If he really has to ask that, that's a question for the pub manager.

> Just make sure that whatever system I'm speaking to knows that there's the option if it wants to check my meaning, it can look up the words in our offline dictionary and thesaurus. It's always available

## Implementation and limits

The source remains the user's message. The existing private guidance store keeps optional phrase and category notes under the speaker's account. It reads matching entries only into private PubPartner message turns with source text included. A longer phrase suppresses shorter matches only at the same span. No shared personal dictionary, automatic learning, substitution or permission change. One active entry per phrase can describe multiple possibilities. New senses still require user input.

General chat, Pub Partner role chat, PubPartner dispatch, room bot speech and Studio Ollama can consult 2i WordNet 3.1. Direct cues and quoted words can supply samples. For eligible message text up to 4,000 characters a speaker can also return a single lookup request for an English word in that turn. One follow-up generation per attempt, no free-form model instructions copied into the system role. A missing shard or filtered word contributes no definition. Profiles, fallbacks and existing generation costs still apply. Other clients and non-speaking planners have no blanket access to personal notes.

Jeremy checks possible noun links on idle blueprint review when a direct route is absent. A shared sense is weak evidence. Pub Manager's deterministic review can hold a marked illustration, use a separately stated goal or allow comparison only. The decision and original are recorded alongside the private finding. No work order is issued. A synonym cannot verify a handoff. The English cues can miss unmarked examples and cannot establish intended meaning by themselves.

Private examples are supplied outside the program. Remaining work includes evaluating actual model behavior, especially implicit references to people without titles, and observing speaker corrections over time. No audio, prosody or spontaneous reasoning is inferred from these text records. See VERIFICATION.md at the package root for checks.

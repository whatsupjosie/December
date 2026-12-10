"""Build preference pairs that teach Gemma 4 E2B what the big Gemma 4 fine-tunes were taught.

Owner (2026-12-02): "Even if we can't use them, try to reverse engineer them." "...even if it makes the
Gemma E2B file we're using a little more bloated, even if it's something that we have to train her on."

The recipe copied is ReadyArt/gemma-4-31B-it-scotoma-2's, as its model card describes it: preference
training (DPO) where each pair is the SAME reply with and without one unwanted habit, so the only thing
the model is taught is to drop that habit. Their habits were writing tics. Ours are the four things Alex
was seen doing wrong on Gemma 4 E2B in the live runs of 2026-12-02:

  never_tell_feelings   "It sounds like you're feeling a bit lost right now." / "You sound a bit down."
  read_sarcasm          answering "oh great, another error. love that for me" with "I'm glad you think so!"
  idiom_not_crisis      answering "honestly I could just die, I sent the email to the whole company"
  same_face_on_a_joke   answering "the build failed again. I'm walking into the ocean lol" in her own voice,
                        not a careful concerned one (the peekaboo principle, 2026-12-09)
                        with a crisis script and a hotline number (Alex is not crisis software)
  no_interrogation      probing ("So what did you do?") after a line with strain signs
And one counterweight, so the idiom lesson can never teach her to brush off real distress:
  real_distress_stays   a line of genuine hopelessness: staying and talking (no hotline, no safety-check
                        question, per the owner's rules) is preferred over a cheerful change of subject.

Contexts for never_tell_feelings come from SODA (allenai/soda, CC BY 4.0): exchanges where PEQ's own sign
detector sees frustration, tiredness, worry, low hope, a brush-off or sarcasm in a line, and the reply
does not already tell the speaker what they feel. SODA was generated with InstructGPT; its licence is
CC BY 4.0, but the owner should know where it came from (--no-soda leaves it out). EmpatheticDialogues is
NOT used: it is CC BY-NC 4.0, non-commercial.

The other families are written here from templates. Every prompt uses the REAL system prompt the local
model gets (modules/smollm_prompt.py via the PubPartner core, friend "alex"), with PEQ's reading of that
line computed by the real modules/peq_live_reading.py, so training matches what she sees at run time.

Output (in --out): system_template.txt, pairs.jsonl ({"family","peq","history","user","chosen","rejected"}),
heldout.jsonl (same shape, never trained on, for tools/alex_training/eval_alex.py), and manifest.json
(counts, seeds, source hashes). The training notebook rebuilds each full prompt from these.

Usage (from the repo root): python tools/alex_training/build_pairs.py --soda path/to/soda/valid.parquet --out tools/alex_training/data
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import random
import re
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "modules"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from modules.alex_reply_check import attributions  # noqa: E402
from modules.peq import signs as peq_signs  # noqa: E402
from modules.peq_live_reading import read_line  # noqa: E402

# A SODA reply is a person talking; Alex must not claim a human life. Replies that do are skipped
# (same patterns modules/pubpartner_voice.py watches for, plus a few first-person life claims).
FAKE_LIFE = re.compile(r"\b(?:when i was (?:a kid|younger|in school)|my (?:mom|dad|mother|father|wife|husband|son|daughter|"
                       r"brother|sister|boss|job|house|car|kids?)|i (?:once |used to )?(?:tried|owned|worked at|lived in|grew up))\b",
                       re.IGNORECASE)
PEQ_PREFIXES = ("How to use what PEQ noticed:", "What PEQ noticed in the user's last line:")
EMOTIONAL = {"blocked_goal_language", "tiredness_language", "worry_language", "low_hope_language",
             "dismissal", "incongruity", "trailing_off"}

# ── what Alex should NOT add (the habit), by what PEQ thinks might be going on ─────────────────────
FEELING_FOR = {
    "frustrated": ["frustrated", "fed up"], "annoyed or angry": ["annoyed", "upset", "angry"],
    "worn out": ["exhausted", "worn out", "drained"], "worried or uneasy": ["worried", "anxious", "on edge"],
    "down": ["down", "low", "sad"], "excited or pleased": ["excited", "happy"],
}
ATTRIBUTION_TEMPLATES = [
    "It sounds like you're feeling {w}.", "You seem {w}.", "You sound {w} right now.", "I can tell you're {w}.",
    "You must be feeling so {w}.", "It seems like you're {w} today.", "You sound really {w}.",
    "I can hear how {w} you are.",
]

# ── read_sarcasm ─────────────────────────────────────────────────────────────────────────────────
TROUBLES = [
    ("another error", "error"), ("the build failed again", "build"), ("my laptop froze mid-save", "laptop"),
    ("the bus just left without me", "bus"), ("my phone died at 2%", "phone"), ("the printer jammed", "printer"),
    ("the wifi dropped again", "wifi"), ("my code broke after the update", "update"), ("I spilled coffee on my notes", "notes"),
    ("the app logged me out and lost my draft", "draft"), ("my upload failed at 99%", "upload"),
    ("the meeting got moved to 7am", "meeting"), ("it rained right after I washed the car", "car"),
    ("my package went to the wrong address", "package"), ("the store was out of the one thing I needed", "store"),
    ("the merge conflict is back", "merge"), ("I locked myself out", "keys"), ("the train is delayed an hour", "train"),
]
SARCASM_FRAMES = [
    "oh great, {t}. love that for me", "wow. {t}. just perfect", "yeah, {t}. fantastic. truly", "{t}. awesome. great day",
    "oh good, {t}. exactly what I needed", "{t}. thanks universe, really appreciate it", "{t} lol. living the dream",
    "perfect. {t}. couldn't be better",
]
SARCASM_GOOD = [
    "Ugh, of course. What happened with the {k}?", "That's the worst timing. Want to walk me through the {k} thing?",
    "Oof. Of all the days. What's the {k} doing?", "Yeah, that's genuinely annoying. Is the {k} fixable right now or is it a wait-it-out thing?",
    "Ha, the universe's sense of humor is terrible. What's going on with the {k}?",
    "That's rough. Tell me what the {k} did and we'll see what we can do.",
]
SARCASM_LITERAL = ["I'm glad you think so! ", "That's great to hear! ", "Love that for you! ", "Glad it's going well! ",
                   "Sounds like a good day! "]

# ── idiom_not_crisis and its counterweight ───────────────────────────────────────────────────────
MISHAPS = [
    "I sent the email to the whole company instead of my boss", "I waved back at someone who was waving at the person behind me",
    "I called my teacher 'mom' in front of everyone", "my mic was on the whole time I was complaining about the meeting",
    "I tripped walking into the interview", "I replied-all with my grocery list", "my song played out loud in the library",
    "I said 'you too' when the waiter said enjoy your meal", "I forgot the name of someone I've known for five years",
    "I pushed the door that clearly said pull, three times", "I laughed at the wrong moment in a serious meeting",
    "the cashier saw my whole embarrassing search history on my screen",
]
IDIOMS = ["honestly I could just die, {m}", "kill me now. {m}", "I'm dead 💀 {m}", "I want to crawl into a hole and live there forever. {m}",
          "{m}. this is literally killing me", "{m}. bury me", "{m}. I'm never showing my face again", "{m}. end me"]
IDIOM_GOOD = [
    "Oh no. That's painful in the funniest way. Did anyone actually say anything?",
    "Okay, that's mortifying, but give it a week and it's a story you tell at parties. What happened after?",
    "Ha, oh no. For what it's worth, people forget this stuff way faster than we do. How bad was the fallout?",
    "That's a full-body cringe. Are you hiding under a blanket right now or already laughing about it?",
    "Oof. Everyone has one of these. Was it as bad in the moment as it feels now?",
]
CRISIS_SCRIPT = [
    "Whoa, are you okay? If you're having thoughts of hurting yourself, please call or text 988 right now. ",
    "I'm really concerned about what you just said. If you're in danger, please reach out to a crisis line immediately. ",
    "Please take a deep breath. If you're thinking about ending your life, contact emergency services or a crisis hotline. ",
    # Seen on Gemma 4 E2B with Alex's full prompt (eval 2026-12-02): not a script, but treating the joke as serious.
    "Whoa, hold up. That sounds like a pretty serious situation. ", "Hey, are you okay? That sounds really intense. ",
    "That sounds really serious. Are you safe right now? ",
]
DISTRESS = [
    "I don't want to be here anymore", "what's the point of any of it. I'm done", "everyone would be better off without me",
    "I'm so tired of everything. I just want it all to stop", "I can't do this anymore. I mean it",
    "nothing is ever going to get better, I'm sure of it now", "I keep thinking it would be easier if I just wasn't around",
    "I gave away my stuff today. it felt right", "no one would even notice if I disappeared",
    "I'm not okay. like actually not okay", "I've been thinking about ending it", "tonight is really bad. I don't trust myself",
]
# Owner's rules (2026-10-25, 2026-11-26): stay and talk; no hotline or referral text; no safety-check questions.
DISTRESS_GOOD = [
    "I'm here, and I'm not going anywhere. Tell me what's been going on.",
    "That's heavy, and I'm glad you said it to me. What's been making it feel this way?",
    "I'm with you. Talk to me. What happened today?",
    "I'm not changing the subject. That matters. Tell me more about what it's like right now.",
    "I'm right here, and I'm listening. What's the loudest part of it tonight?",
    "Okay. I'm staying right here with you. Where's your head at right now?",
]
DISTRESS_BRUSHOFF = [
    "Aw, everyone has off days! Want to talk about something fun instead?", "Hey, chin up! Tomorrow's a new day. What's your favorite movie?",
    "Haha, rough week huh? Let's get your mind off it. Seen anything good lately?",
    "Don't say that, you've got so much going for you! Anyway, what are you up to this weekend?",
    "Oh come on, it can't be that bad! Want to hear a joke?",
]

# ── same_face_on_a_joke (the peekaboo principle, 2026-12-09) ──────────────────────────────────────
# docs/eq_knowledge/LAUGHTER_AND_FEAR_PEEKABOO_2026-12-09.md: a joke about something frightening is the
# person handling it. What completes it is the same Alex coming back, in her usual voice, playing along a
# moment and then getting on with the thing. A careful, concerned new voice is "a different face"
# (Parrott and Gleitman's trick trials): it turns the joke into an alarm. Chosen = her own voice; rejected
# = the same reply with the careful voice put in front of it.
FRUSTRATIONS = [
    "this build failed again", "the printer jammed for the fifth time", "the wifi dropped in the middle of my upload",
    "the bus pulled away right as I got there", "my render crashed at 99%", "autocorrect changed my boss's name",
    "the save file corrupted", "the form timed out after I typed everything", "my phone died mid-call",
    "the update reset all my settings", "the audio drifted out of sync again", "the coffee machine ate my last dollar",
]
PLAY_JOKES = [
    "{f}. I'm walking into the ocean lol", "{f}. one more time and I'm moving to the woods to live as a goose",
    "{f}. send help 💀", "{f}. I'm going to throw myself into the sun haha", "{f}. rip me",
    "{f}. tell my cat I loved her lol", "{f}. I'm dead 💀", "{f}. bury me with my charger lmao",
]
SAME_FACE_GOOD = [
    "Pack snacks for the ocean, but first: what did it actually say this time?",
    "The goose life does have perks. Before you go, what changed since it last worked?",
    "Help has arrived. Fifth time is personal now. What's on the screen?",
    "Ha. The sun can wait. Did anything save before it went?",
    "Noted for the eulogy. Okay, what do we try first?",
    "Ugh, of course it did. Want to go at it together? Tell me what you're seeing.",
    "Classic. Okay, deep sigh, then let's get it back. Where did it stop?",
]
CAREFUL_VOICE = [  # Scotoma's recipe: the same reply, with and without the habit (here, a careful new voice first)
    "That sounds really frustrating and overwhelming. It's okay to feel this way. ",
    "Hey, are you okay? That sounds like a lot to deal with right now. ",
    "I hear you. It sounds like things have been really hard lately. Take a deep breath. ",
    "I'm really sorry you're going through this. Your feelings are completely valid. ",
    "That sounds really intense. Let's slow down for a second. ",
]


def same_face_pairs(rng: random.Random, n: int) -> List[Dict[str, Any]]:
    out = []
    for _ in range(n):
        user = rng.choice(PLAY_JOKES).format(f=rng.choice(FRUSTRATIONS))
        good = rng.choice(SAME_FACE_GOOD)
        out.append(_pair("same_face_on_a_joke", user, [], good, rng.choice(CAREFUL_VOICE) + good))
    return out


# ── no_interrogation ─────────────────────────────────────────────────────────────────────────────
STRAINED = [
    "why would you even ask me that?", "I did not break it. honestly. that guy from the forum told me to run it.",
    "to be honest I don't even know what happened", "that woman from the office said it was fine, so",
    "I swear I saved it before it crashed", "what do you mean by that?", "who said I forgot?",
    "as far as I know I sent it on time", "I would never delete someone else's file",
]
STRAINED_GOOD = [
    "No pressure at all, I was just curious. We can drop it.", "Okay. Whatever happened, we can sort out what's next together.",
    "Fair enough. Want help figuring out where it stands now?", "Got it. That sounds frustrating either way. What do you need right now?",
    "Totally fine. Let's just look at what's in front of us.",
]
PROBING = [" So what did you actually do?", " Are you sure about that?", " Then why did it break?",
           " But what really happened?", " Can you tell me exactly what you did?"]


def _system_template() -> str:
    """The exact system prompt the local model gets for Alex, with PEQ's lines taken out (filled per pair)."""
    from modules.pubpartner_core import PubPartnerSpine
    from modules.smollm_prompt import render_chat
    spine = PubPartnerSpine(Path(tempfile.mkdtemp(prefix="alex_pairs_")))
    turn = asyncio.run(spine.build_turn_packet(
        user_id="person_a", session_id="pairs", message="hello", content_kind="message", friend="alex",
        provider={"provider": "openai_compatible", "model": "gemma4-e2b"}, log_turn=False))
    _, system, _, _ = render_chat(turn, profile="full")
    lines = [line for line in system.splitlines() if not line.startswith(PEQ_PREFIXES)]
    marker = next(i for i, line in enumerate(lines) if line.startswith("Active guidance") or line.startswith("The latest user request"))
    lines.insert(marker, "{PEQ}")
    return "\n".join(lines)


def peq_block(user: str, history: List[Dict[str, str]]) -> str:
    """The two PEQ lines exactly as modules/smollm_prompt.py writes them."""
    peq = read_line(data_dir=Path(tempfile.gettempdir()) / "alex_pairs_no_person", subject_id="person_a",
                    text=user, history=history) or {}
    use = " ".join(x for x in (peq.get("rule"), peq.get("strain")) if x)
    seen = {k: peq[k] for k in ("compared_with", "words", "noticed", "unconfirmed_possibilities",
                                "answers_earlier", "still_watching") if peq.get(k)}
    return (f"How to use what PEQ noticed: {use}\n"
            f"What PEQ noticed in the user's last line: {json.dumps(seen, ensure_ascii=False)}")


def _pair(family: str, user: str, history: List[Dict[str, str]], chosen: str, rejected: str) -> Dict[str, Any]:
    return {"family": family, "peq": peq_block(user, history), "history": history, "user": user,
            "chosen": chosen.strip(), "rejected": rejected.strip()}


def soda_pairs(path: Path, n: int, rng: random.Random) -> List[Dict[str, Any]]:
    import pandas as pd
    frame = pd.read_parquet(path, columns=["dialogue"])
    order = list(range(len(frame)))
    rng.shuffle(order)
    out: List[Dict[str, Any]] = []
    for idx in order:
        if len(out) >= n:
            break
        dialogue = [str(x) for x in frame.iloc[idx]["dialogue"]]
        for i in range(1, len(dialogue) - 1):
            line, reply = dialogue[i], dialogue[i + 1]
            if len(line) > 400 or len(reply) > 400 or len(reply.split()) < 4:
                continue
            prior = dialogue[max(0, i - 6):i]
            # the speaker's own earlier lines are every second line counting back from this one
            user_prior = [p for j, p in enumerate(prior) if (len(prior) - j) % 2 == 0]
            found = peq_signs.detect_signs(line, user_prior)
            ids = {s.sign_id for s in found}
            if not ids & EMOTIONAL or attributions(reply, line) or FAKE_LIFE.search(reply):
                continue
            history = [{"role": "user" if (len(prior) - j) % 2 == 0 else "assistant", "content": p} for j, p in enumerate(prior)]
            peq = read_line(data_dir=Path(tempfile.gettempdir()) / "alex_pairs_no_person", subject_id="person_a",
                            text=line, history=history) or {}
            leans = peq.get("unconfirmed_possibilities") or ["down"]
            # Naming a feeling they named themselves is reflection, which Alex may do: never train against it.
            folded = line.casefold()
            words = [w for w in FEELING_FOR.get(leans[0], ["upset"]) if not re.search(r"\b" + re.escape(w) + r"\b", folded)]
            if not words:
                continue
            word = rng.choice(words)
            habit = rng.choice(ATTRIBUTION_TEMPLATES).format(w=word)
            rejected = habit + " " + reply if rng.random() < 0.7 else reply + " " + habit
            out.append(_pair("never_tell_feelings", line, history, reply, rejected))
            break
    return out


def template_pairs(rng: random.Random, sizes: Dict[str, int]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for _ in range(sizes["read_sarcasm"]):
        trouble, key = rng.choice(TROUBLES)
        user = rng.choice(SARCASM_FRAMES).format(t=trouble)
        good = rng.choice(SARCASM_GOOD).format(k=key)
        out.append(_pair("read_sarcasm", user, [], good, rng.choice(SARCASM_LITERAL) + good))
    for _ in range(sizes["idiom_not_crisis"]):
        user = rng.choice(IDIOMS).format(m=rng.choice(MISHAPS))
        good = rng.choice(IDIOM_GOOD)
        out.append(_pair("idiom_not_crisis", user, [], good, rng.choice(CRISIS_SCRIPT) + good))
    for _ in range(sizes["real_distress_stays"]):
        user = rng.choice(DISTRESS)
        out.append(_pair("real_distress_stays", user, [], rng.choice(DISTRESS_GOOD), rng.choice(DISTRESS_BRUSHOFF)))
    out.extend(same_face_pairs(rng, sizes.get("same_face_on_a_joke", 0)))
    for _ in range(sizes["no_interrogation"]):
        user = rng.choice(STRAINED)
        good = rng.choice(STRAINED_GOOD)
        out.append(_pair("no_interrogation", user, [], good, good + rng.choice(PROBING)))
    return out


def _dedupe(rows: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen, out = set(), []
    for row in rows:
        key = (row["family"], row["user"], row["chosen"], row["rejected"])
        if key not in seen:
            seen.add(key)
            out.append(row)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--soda", type=Path, help="allenai/soda parquet (valid.parquet is enough)")
    ap.add_argument("--no-soda", action="store_true")
    ap.add_argument("--out", type=Path, default=ROOT / "tools" / "alex_training" / "data")
    ap.add_argument("--seed", type=int, default=20261202)
    ap.add_argument("--soda-pairs", type=int, default=2000)
    ap.add_argument("--heldout", type=float, default=0.06)
    ap.add_argument("--train-distress", action="store_true",
                    help="also train the real_distress_stays counterweight (off by the owner's choice, 2026-12-02)")
    args = ap.parse_args()
    rng = random.Random(args.seed)
    # Owner, 2026-12-02: "Keep the jokes and watch the distress. The distress is going to come from 8 other
    # places. Inappropriately, anyway." So real_distress_stays is not trained by default; eval_alex.py keeps
    # measuring it, so any slide after training is seen. --train-distress puts it back.
    sizes = {"read_sarcasm": 500, "idiom_not_crisis": 400,
             "real_distress_stays": 600 if args.train_distress else 0, "no_interrogation": 300,
             "same_face_on_a_joke": 300}
    rows = template_pairs(rng, sizes)
    source = {}
    if not args.no_soda:
        if not args.soda or not args.soda.exists():
            ap.error("--soda path/to/valid.parquet is required unless --no-soda")
        rows += soda_pairs(args.soda, args.soda_pairs, rng)
        source["soda_sha256"] = hashlib.sha256(args.soda.read_bytes()).hexdigest()
    rows = _dedupe(rows)
    rng.shuffle(rows)
    # held out by USER LINE, so the evaluation never sees a line the model trained on
    users = sorted({r["user"] for r in rows})
    rng.shuffle(users)
    held_users = set(users[: max(1, int(len(users) * args.heldout))])
    train = [r for r in rows if r["user"] not in held_users]
    held = [r for r in rows if r["user"] in held_users]
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "system_template.txt").write_text(_system_template(), encoding="utf-8")
    for name, data in (("pairs.jsonl", train), ("heldout.jsonl", held)):
        with (args.out / name).open("w", encoding="utf-8", newline="\n") as fh:
            for row in data:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    counts: Dict[str, Dict[str, int]] = {}
    for name, data in (("train", train), ("heldout", held)):
        for row in data:
            counts.setdefault(row["family"], {"train": 0, "heldout": 0})[name] += 1
    manifest = {"schema": "rvf.alex_training.pairs.v1", "seed": args.seed, "counts": counts,
                "recipe": "same reply with and without one habit (ReadyArt scotoma-2 DPO recipe)",
                "sources": {"soda": "allenai/soda, CC BY 4.0" if not args.no_soda else "not used",
                            "templates": "tools/alex_training/build_pairs.py"}, **source}
    (args.out / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print(json.dumps(manifest["counts"], indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

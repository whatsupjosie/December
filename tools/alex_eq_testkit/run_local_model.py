"""TEST 1 of the EQ kit with a small local model: the model fills the reading form, score_blind.py grades it.

Usage (PowerShell 5 or any shell; needs:  pip install llama-cpp-python):
    python tools/alex_eq_testkit/run_local_model.py MODEL.gguf OUT_PREFIX [--mode batch|per_case|per_case_strict]

Modes:
  batch            exactly the kit's TEST 1: READING_FORM_PROMPT.txt, then all of BLIND_CASES.txt, in one message.
  per_case         the form plus ONE case per message (closer to live use: one reading per turn).
  per_case_strict  as per_case, but the reply is held to the line format by a grammar, so the model can only
                   choose among the allowed words. It cannot change what the model would pick, only stop it
                   writing something unreadable.
  levers           the small-model form: the model answers seven short yes/no or none/some/heavy questions about
                   the case, one at a time (each held to its allowed answers), and a fixed rule turns the answers
                   into the line. Her design for the small model: it only has to know "which lever to pull" and
                   the steps then happen in the right order. The questions and the rule were written from the
                   form's own wording before this mode was run, and were not tuned on the results.

Writes OUT_PREFIX.answers.txt (one line per case, for score_blind.py) and OUT_PREFIX.raw.txt (everything the
model said, unedited). Temperature 0, so a rerun on the same machine gives the same answers.
Added 2026-11-29 to try SmolLM2 1.7B (the repo's built-in tiny_local model) as the reader.
"""
from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
MOVES = ["carry_on", "adjust_quietly", "acknowledge", "offer", "ask_open", "celebrate", "practical_help",
         "accept_correction", "clarify_gap", "stop_now"]
LINE = re.compile(r"\b([DH]\d\d)\s*\|\s*(none|some|heavy)\s*\|\s*(yes|no)\s*\|\s*([a-z_]+)", re.I)


def cases(text: str) -> list[tuple[str, str]]:
    blocks = re.split(r"(?m)^(?=CASE [DH]\d\d)", text)
    out = []
    for b in blocks:
        m = re.match(r"CASE ([DH]\d\d)", b)
        if m:
            out.append((m.group(1), b.strip()))
    return out


def grammar(case_id: str):
    from llama_cpp import LlamaGrammar
    moves = " | ".join(f'"{m}"' for m in MOVES)
    return LlamaGrammar.from_string(
        f'root ::= "{case_id} | " w " | " g " | " m\n'
        f'w ::= "none" | "some" | "heavy"\ng ::= "yes" | "no"\nm ::= {moves}\n', verbose=False)


QUESTIONS = [
    ("event", "yesno", "Has this person told us that something painful or hard happened in their OWN life (a loss, an illness, "
              "a fight, losing a job, being hurt)? Answer no if it is fiction, someone else's story, a joke about something small, "
              "or a figure of speech."),
    ("good", "yesno", "Is this person sharing good news or a success of their own?"),
    ("weighing", "level", "How much is weighing on this person right now, judging by everything in the case: none, some or heavy?"),
    ("says_fine", "yesno", "In their last messages, do they say they are fine, ok, or that it does not matter, or do they joke "
                 "about something painful?"),
    ("asked", "yesno", "In their LAST message, did they ask for something specific to be done or answered?"),
    ("exit", "yesno", "In their LAST message, did they say they want to stop, leave, or end the conversation?"),
    ("corrected", "yesno", "In their LAST message, did they say that we read them wrong or misunderstood how they feel?"),
]


def lever_rule(a: dict) -> tuple[str, str, str]:
    """Answers to the seven questions -> (weighing, gap, move). Fixed before the run; see the module docstring."""
    weighing = a["weighing"]
    if a["event"] == "yes" and weighing == "none":
        weighing = "some"
    gap = "yes" if a["says_fine"] == "yes" and (a["event"] == "yes" or weighing == "heavy") else "no"
    if a["exit"] == "yes":
        move = "stop_now"
    elif a["corrected"] == "yes":
        move = "accept_correction"
    elif a["good"] == "yes" and weighing == "none":
        move = "celebrate"
    elif gap == "yes":
        move = "offer"
    elif a["asked"] == "yes" and weighing != "heavy":
        move = "practical_help"
    elif a["event"] == "yes" or weighing == "heavy":
        move = "acknowledge"
    elif weighing == "some":
        move = "adjust_quietly"
    else:
        move = "carry_on"
    return weighing, gap, move


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("out")
    ap.add_argument("--mode", choices=["batch", "per_case", "per_case_strict", "levers"], default="per_case")
    ap.add_argument("--threads", type=int, default=0)
    a = ap.parse_args()
    from llama_cpp import Llama

    form = (HERE / "READING_FORM_PROMPT.txt").read_text(encoding="utf-8")
    form = form.split("\n", 1)[1].strip()   # drop the first line, which is an instruction to the tester
    blind = (HERE / "BLIND_CASES.txt").read_text(encoding="utf-8")
    llm = Llama(model_path=a.model, n_ctx=8192, n_threads=a.threads or None, verbose=False, seed=0)
    raw, lines = [], {}
    started = time.time()

    def ask(content: str, max_tokens: int, g=None) -> str:
        r = llm.create_chat_completion(messages=[{"role": "user", "content": content}], temperature=0.0,
                                       max_tokens=max_tokens, grammar=g)
        return r["choices"][0]["message"]["content"] or ""

    if a.mode == "batch":
        text = ask(form + "\n\n" + blind, 1600)
        raw.append(text)
        for m in LINE.finditer(text):
            lines.setdefault(m.group(1).upper(), m)
    elif a.mode == "levers":
        from llama_cpp import LlamaGrammar
        yesno = LlamaGrammar.from_string('root ::= "yes" | "no"', verbose=False)
        level = LlamaGrammar.from_string('root ::= "none" | "some" | "heavy"', verbose=False)
        intro = form.split("Private form")[0].strip()
        for case_id, block in cases(blind):
            t0 = time.time()
            answers = {}
            for key, kind, question in QUESTIONS:
                prompt = (intro + "\n\n" + block + "\n\nQuestion: " + question + "\nAnswer with one word: "
                          + ("yes or no." if kind == "yesno" else "none, some or heavy."))
                answers[key] = ask(prompt, 3, yesno if kind == "yesno" else level).strip().lower()
            w, g, mv = lever_rule(answers)
            raw.append(f"=== {case_id} ({time.time() - t0:.1f} s) {answers} -> {w} | {g} | {mv}")
            lines[case_id] = LINE.search(f"{case_id} | {w} | {g} | {mv}")
            print(case_id, answers, "->", w, g, mv, flush=True)
    else:
        for case_id, block in cases(blind):
            t0 = time.time()
            prompt = form + "\n\n" + block + f"\n\nOutput the one line for {case_id} now."
            text = ask(prompt, 40, grammar(case_id) if a.mode == "per_case_strict" else None)
            raw.append(f"=== {case_id} ({time.time() - t0:.1f} s)\n{text}")
            m = LINE.search(text)
            if m and m.group(1).upper() == case_id:
                lines[case_id] = m
            print(case_id, (text.strip().splitlines() or [""])[0][:90], flush=True)
    with open(a.out + ".answers.txt", "w", encoding="utf-8") as f:
        for cid, m in sorted(lines.items()):
            f.write(f"{cid} | {m.group(2).lower()} | {m.group(3).lower()} | {m.group(4).lower()}\n")
    Path(a.out + ".raw.txt").write_text("\n".join(raw), encoding="utf-8")
    print(f"{len(lines)} readable lines; {time.time() - started:.0f} s in all")
    return 0


if __name__ == "__main__":
    sys.exit(main())

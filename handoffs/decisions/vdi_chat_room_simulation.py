"""DECISION-2026-12-01-VDI-CHAT: how the chat input behaves in five simulated rooms.

Runs the real chat engine and the installed VDI on a fake clock (minutes pass
instantly), so it needs no host, no data folder and writes nothing. From the
repository folder in PowerShell 5:   python handoffs\\decisions\\vdi_chat_room_simulation.py
Re-run it after any change to the weights or to what feeds bond strength.
"""
import sys, time, itertools
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
clock = [1_000_000.0]
time.time = lambda: clock[0]          # simulated clock so minutes pass instantly

from modules import vdi_chat_input as vci
from modules.evo.vdi_engine import VDIEngine, VDISignals

CALM    = ["I think that was an interesting point about the structure of the argument",
           "could you explain the second part again because I did not follow it",
           "that makes sense given what you said earlier about the budget",
           "I wonder how this compares with the earlier version of the plan"]
EXCITED = ["omg love this", "yes!!", "amazing 🔥", "lol that was great", "so good", "wow love it", "best ever", "haha yes"]
HEATED  = ["this is garbage", "wrong again", "fake", "enough already", "boring and bad", "terrible", "liar", "quit"]

def run(name, people, per_min, pool, minutes=3, weight=0.20):
    clock[0] = 1_000_000.0
    chat = vci.ChatVDIInput()
    installed = VDIEngine(chat_weight=weight)
    users = [f"p{i}" for i in range(people)]
    cyc = itertools.cycle(pool); ucyc = itertools.cycle(users)
    chat_scores, blended, modes_c, modes_b = [], [], [], []
    owed = 0.0
    for step in range(minutes * 12):                  # a score every 5 simulated seconds
        owed += per_min * 5 / 60.0
        while owed >= 1.0:
            chat.observe(next(ucyc), next(cyc), timestamp=clock[0]); owed -= 1.0
        clock[0] += 5.0
        s = chat.score()
        if s is None: continue
        chat_scores.append(s)
        rep = installed.update(VDISignals(chat_score=s, timestamp=clock[0]))
        blended.append(rep.vdi_score); modes_b.append(rep.voice_mode.value)
        modes_c.append(chat.snapshot()["last_voice_mode"])
    last = lambda xs: xs[-12:] if xs else []
    avg = lambda xs: (sum(xs)/len(xs)) if xs else float("nan")
    print(f"{name:34s} chatVDI last-min avg {avg(last(chat_scores)):.3f} (min {min(chat_scores):.3f} max {max(chat_scores):.3f}) mode {modes_c[-1]:14s} | installed VDI {avg(last(blended)):.3f} mode {modes_b[-1]}")

print("Installed VDI with NO chat at all (no cameras, no mics):", round(VDIEngine().update(VDISignals()).vdi_score,4), VDIEngine().update(VDISignals()).voice_mode.value)
print()
run("quiet room, 3 people, calm, 2/min",   3,   2, CALM)
run("thoughtful, 3 people, long, 1/min",   3,   1, CALM)
run("lively, 4 people, excited, 20/min",   4,  20, EXCITED)
run("heated, 6 people, negative, 40/min",  6,  40, HEATED)
run("packed, 50 people, excited, 150/min", 50, 150, EXCITED)
print()
print("Same rooms, chat weight raised to 1.0 (chat alone decides):")
run("lively, 4 people, excited, 20/min",   4,  20, EXCITED, weight=1.0)
run("packed, 50 people, excited, 150/min", 50, 150, EXCITED, weight=1.0)

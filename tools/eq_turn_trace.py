"""Show, and prove, what happened on each saved PubPartner turn. Plan step 0 (docs/EQ_BUILD_PLAN_2026-12-02.md).

Owner's rule (2026-12-02): call something done only after verifying it through the real path she uses: the
real page, the real model, and the prompt the model actually receives.

Every PubPartner turn is already saved in data/pubpartner/sessions/<user>/<session>_turns.jsonl: PEQ's reading,
System Alex's verdict, the tone chosen, the model's own words, what the reply check changed, the reply, and the
SHA-256 of the exact messages sent to a local model (provider_result.usage.effective_messages_sha256). The
person's own words are kept only in the verbatim vault.

  trace   For each turn: restore the person's words from the vault (SHA-256 checked), rebuild the exact
          messages the local model received with the same code that sent them (modules/smollm_prompt.py), and
          check that their SHA-256 matches the one saved at send time. A match proves the saved turn shows what
          the model really got. Writes a readable report and a JSON file, and lists anything missing.
  replay  Send one saved turn's exact messages to a model server again, and show the saved reply beside the
          new one. Used to check a change against real turns.

Read-only: it never writes to the data folder.

Usage (PowerShell 5, from the repo folder):
  python tools\\eq_turn_trace.py trace --data <data folder> --user <user id> --session <session id> --out trace.json
  python tools\\eq_turn_trace.py replay --data <data folder> --user <user id> --session <session id> --turn <turn_id>
         --url http://127.0.0.1:8081/v1 --key <key>
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
import urllib.request
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "modules"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from modules.pubpartner_core import VerbatimVault  # noqa: E402
from modules.pubpartner_names import id_stem  # noqa: E402
from modules.smollm_prompt import render_chat  # noqa: E402

REQUIRED = {
    "peq_reading": lambda r: (r.get("alex_bridge") or {}).get("peq_reading"),
    "system_alex_verdict": lambda r: ((r.get("alex_bridge") or {}).get("emotional_coordination") or {}).get("dimensions"),
    "tone_chosen": lambda r: (r.get("alex_bridge") or {}).get("tone_guidance"),
    "model_words": lambda r: (r.get("provider_result") or {}).get("raw_response"),
    "reply_check": lambda r: r.get("voice_restoration"),
    "reply": lambda r: r.get("friend_response"),
    "prompt_fingerprint": lambda r: ((r.get("provider_result") or {}).get("usage") or {}).get("effective_messages_sha256"),
}


def turns(data: Path, user: str, session: str) -> Iterator[Dict[str, Any]]:
    path = data / "pubpartner" / "sessions" / id_stem(user or "anon") / f"{id_stem(session or 'default', 'default')}_turns.jsonl"
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                yield json.loads(line)


def person_words(vault: VerbatimVault, user: str, session: str, row: Dict[str, Any]) -> Tuple[Optional[str], str]:
    ref = (((row.get("fcp1") or {}).get("msg") or {}).get("ref") or {})
    try:
        rec = vault.load(user_id=user, session_id=session, source_id=str(ref.get("id")))
    except Exception as exc:
        return None, f"vault: {type(exc).__name__}: {exc}"[:200]
    expected = str(ref.get("sha256") or "")
    actual = hashlib.sha256(rec.text.encode("utf-8")).hexdigest()
    if expected and actual != expected and rec.sha256 != expected:
        return None, "vault text does not match the turn's SHA-256"
    return rec.text, "ok"


def rebuilt_messages(row: Dict[str, Any], text: str) -> Tuple[List[Dict[str, str]], Dict[str, Any]]:
    turn = copy.deepcopy(row)
    turn["fcp1"]["msg"]["text"] = text
    usage = (turn.get("provider_result") or {}).get("usage") or {}
    source, system, history, evidence = render_chat(turn, profile=usage.get("prompt_profile") or "full")
    return [{"role": "system", "content": system}, *history, {"role": "user", "content": source}], evidence


def fingerprint(messages: List[Dict[str, str]]) -> str:
    return hashlib.sha256(json.dumps(messages, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()


def _round(value: Any) -> Any:
    return round(float(value), 2) if isinstance(value, (int, float)) else value


def trace_row(vault: VerbatimVault, user: str, session: str, row: Dict[str, Any]) -> Dict[str, Any]:
    bridge = row.get("alex_bridge") or {}
    coord = bridge.get("emotional_coordination") or {}
    peq = bridge.get("peq_reading") or {}
    voice = row.get("voice_restoration") or {}
    provider = row.get("provider_result") or {}
    usage = provider.get("usage") or {}
    said, said_status = person_words(vault, user, session, row)
    out: Dict[str, Any] = {
        "turn_id": row.get("turn_id"),
        "said": said,
        "peq": {k: peq.get(k) for k in ("words", "noticed", "unconfirmed_possibilities", "answers_earlier",
                                         "still_watching", "compared_with") if peq.get(k)},
        "strain_rule_sent": bool(peq.get("strain")),
        "system_alex": {
            "valence": _round((coord.get("dimensions") or {}).get("valence")),
            "arousal": _round((coord.get("dimensions") or {}).get("arousal")),
            "chosen_from": (coord.get("selected_source") or {}).get("valence"),
            "confidence": _round((coord.get("confidence") or {}).get("valence")),
        },
        "alex_showed_up_as": {k: bridge.get(k) for k in ("alex_state", "tone_guidance", "user_battery", "pace_guidance")},
        "model": provider.get("model"),
        "seconds": round((provider.get("latency_ms") or 0) / 1000.0, 1),
        "model_words": provider.get("raw_response"),
        "reply_check": {"applied": [a for a in voice.get("applied") or [] if not a.startswith("provider:")],
                        "warnings": voice.get("warnings") or [], "writing_tics": voice.get("writing_tics") or {}},
        "reply": row.get("friend_response"),
        "missing": [name for name, get in REQUIRED.items() if not get(row)],
    }
    saved = usage.get("effective_messages_sha256")
    if said is None:
        out["prompt_check"] = {"verified": False, "why": said_status}
    elif not saved:
        out["prompt_check"] = {"verified": False, "why": "no fingerprint saved (not a local-model turn)"}
    else:
        try:
            messages, _ = rebuilt_messages(row, said)
            ok = fingerprint(messages) == saved
            out["prompt_check"] = {"verified": ok, "bytes": len(json.dumps(messages, ensure_ascii=False).encode()),
                                   "why": "rebuilt messages match what was sent" if ok else "rebuilt messages differ from what was sent"}
        except Exception as exc:
            out["prompt_check"] = {"verified": False, "why": f"{type(exc).__name__}: {exc}"[:200]}
    return out


def readable(rows: List[Dict[str, Any]]) -> str:
    lines: List[str] = []
    for i, r in enumerate(rows, 1):
        sa, show = r["system_alex"], r["alex_showed_up_as"]
        lines.append(f"{i}. said: {r['said']!r}")
        if r["peq"]:
            lines.append(f"   PEQ: feel {(r['peq'].get('words') or {}).get('feel')}, noticed {r['peq'].get('noticed') or []}"
                         + (f", might be {r['peq']['unconfirmed_possibilities']}" if r['peq'].get('unconfirmed_possibilities') else "")
                         + (" [strain rule sent]" if r["strain_rule_sent"] else ""))
        lines.append(f"   System Alex: valence {sa['valence']}, arousal {sa['arousal']} (from {sa['chosen_from']}); "
                     f"showed up as {show['alex_state']}/{show['tone_guidance']}, battery {show['user_battery']}")
        lines.append(f"   prompt: {'VERIFIED' if r['prompt_check']['verified'] else 'NOT VERIFIED'} ({r['prompt_check']['why']})")
        lines.append(f"   model wrote ({r['seconds']}s): {r['model_words']!r}")
        if r["reply_check"]["applied"] or r["reply_check"]["warnings"]:
            lines.append(f"   reply check: {r['reply_check']['applied'] + r['reply_check']['warnings']}")
        if r["reply"] != r["model_words"]:
            lines.append(f"   Alex said: {r['reply']!r}")
        if r["missing"]:
            lines.append(f"   MISSING: {r['missing']}")
    verified = sum(r["prompt_check"]["verified"] for r in rows)
    lines.append(f"\n{len(rows)} turns; prompt verified on {verified}; turns with something missing: "
                 f"{sum(bool(r['missing']) for r in rows)}")
    return "\n".join(lines)


def replay(args: argparse.Namespace) -> int:
    vault = VerbatimVault(args.data)
    row = next((r for r in turns(args.data, args.user, args.session) if r.get("turn_id") == args.turn), None)
    if row is None:
        raise SystemExit(f"turn {args.turn} not found")
    said, status = person_words(vault, args.user, args.session, row)
    if said is None:
        raise SystemExit(status)
    messages, _ = rebuilt_messages(row, said)
    saved = ((row.get("provider_result") or {}).get("usage") or {}).get("effective_messages_sha256")
    if saved and fingerprint(messages) != saved:
        raise SystemExit("the rebuilt messages do not match what was sent; refusing to call it a replay")
    from modules.model_registry import launcher_model
    spec = launcher_model()
    body = json.dumps({"model": args.model, "messages": messages, "max_tokens": spec.reply_tokens if spec else 512,
                       "temperature": spec.temperature if spec else 0.3}).encode()
    req = urllib.request.Request(args.url.rstrip("/") + "/chat/completions", data=body,
                                 headers={"Authorization": "Bearer " + args.key, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as resp:
        new = json.load(resp)["choices"][0]["message"]["content"].strip()
    print(json.dumps({"said": said, "saved_model_words": (row.get("provider_result") or {}).get("raw_response"),
                      "replayed_model_words": new}, indent=1, ensure_ascii=False))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Show and prove what happened on each saved PubPartner turn.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("trace", "replay"):
        s = sub.add_parser(name)
        s.add_argument("--data", type=Path, required=True)
        s.add_argument("--user", required=True)
        s.add_argument("--session", required=True)
    t = sub.choices["trace"]
    t.add_argument("--out", type=Path)
    r = sub.choices["replay"]
    r.add_argument("--turn", required=True)
    r.add_argument("--url", required=True)
    r.add_argument("--key", default="")
    r.add_argument("--model", default="gemma4-e2b")
    args = ap.parse_args()
    if args.cmd == "replay":
        return replay(args)
    vault = VerbatimVault(args.data)
    rows = [trace_row(vault, args.user, args.session, row) for row in turns(args.data, args.user, args.session)]
    report = readable(rows)
    print(report)
    if args.out:
        args.out.write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
        args.out.with_suffix(".txt").write_text(report + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
